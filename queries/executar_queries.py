"""Executor e validador padronizado das consultas SPARQL versionadas (Bloco 3).

Funcionalidades:
- Lê metadados diretamente do cabeçalho padronizado de cada arquivo `.rq`
  (Pergunta, Conceito, Endpoint, Parâmetros, Saída, Esperado, Armadilhas, Referências).
- Injeta parâmetros no bloco `# >>> PARAMS ... # <<< PARAMS` exclusivamente a partir
  de listas brancas (`TICKERS`, `PERIODS`, `CONCEITOS` e regex estrita para código CVM),
  eliminando risco de injeção SPARQL (Decisão D9 — reutilizável na API da Fase 4).
- Executa consultas `SELECT`, `ASK` e `CONSTRUCT` contra:
  - Apache Jena Fuseki (`/financas/sparql` inferido ou `/financas-raw/sparql` bruto),
  - Wikidata Query Service (`https://query.wikidata.org/sparql`) com `User-Agent`
    identificável e respeito a `HTTP 429` / `Retry-After` (Ameaça A5),
  - Modo offline em memória via `rdflib` sobre `ontologia/` + `out/*.ttl` (sem Docker).
- Exporta resultados em CSV, JSON (ou Turtle para `CONSTRUCT`) e mede tempos
  aproximados (aquecimento + repetições) em `queries/resultados/`.

Uso:
    python -m queries.executar_queries --listar
    python -m queries.executar_queries --query q1_divida_bruta_inferida --salvar
    python -m queries.executar_queries --query q1_divida_bruta_inferida --empresa WEGE3 --periodo 2025-Q3
    python -m queries.executar_queries --query q1_divida_bruta_inferida --endpoint raw
    python -m queries.executar_queries --query q1_alt_property_path --modo rdflib
    python -m queries.executar_queries --principais --aquecimento 1 --repeticoes 5 --salvar --salvar-tempos
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import re
import statistics
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import requests
from rdflib import Dataset, Graph, URIRef

from etl.config import (
    COMPANIES_BY_TICKER,
    CONCEPT_URI_MAP,
    FUSEKI_DATASET_INF,
    FUSEKI_DATASET_RAW,
    FUSEKI_PUBLIC_URL,
    PERIODS,
    QUERIES_DIR,
    QUERIES_RESULTS_DIR,
    USER_AGENT,
    WIKIDATA_ENDPOINT,
    WIKIDATA_SNAPSHOT_PATH,
    bind_prefixes,
    get_named_graphs,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("queries.executar_queries")

# Campos obrigatórios no cabeçalho padronizado de cada arquivo `.rq`
REQUIRED_HEADER_FIELDS: Tuple[str, ...] = (
    "Pergunta",
    "Conceito",
    "Endpoint",
    "Parâmetros",
    "Saída",
    "Esperado",
    "Armadilhas",
    "Referências",
)

# Expressão regular estrita para código de conta CVM (ex.: "2", "2.01", "2.01.04", "3.11.01")
CVM_ACCOUNT_CODE_RE = re.compile(r"^[1-7](\.\d{2})*$")

# Consultas principais de validação do Bloco 3 (excluindo diagnósticos auxiliares)
MAIN_QUERY_STEMS: Tuple[str, ...] = (
    "q1_divida_bruta_inferida",
    "q1_alt_property_path",
    "q2_balanco_noticias",
    "q3_hierarquia_paths",
    "q3_niveis_arvore",
    "q4_federada_wikidata",
)

UNION_GRAPH_URI = "urn:x-arq:UnionGraph"


class RateLimitError(RuntimeError):
    """Erro explícito para respostas HTTP 429 (ex.: WDQS)."""

    def __init__(self, message: str, retry_after_s: Optional[float] = None) -> None:
        super().__init__(message)
        self.retry_after_s = retry_after_s


@dataclass(frozen=True)
class QueryMetadata:
    """Metadados extraídos do cabeçalho padronizado e corpo de um arquivo `.rq`."""

    path: Path
    stem: str
    title: str
    query_id: str
    fields: Dict[str, str]
    endpoint_raw: str
    endpoint_kind: str  # "inf" | "raw" | "wdqs" | "custom"
    query_form: str  # "SELECT" | "CONSTRUCT" | "ASK" | "DESCRIBE"
    uses_service: bool
    has_params_block: bool


@dataclass
class QueryExecutionResult:
    """Resultado completo de uma execução SPARQL (dados + telemetria básica)."""

    query_stem: str
    query_id: str
    query_form: str
    endpoint: str
    mode: str  # "http" | "rdflib"
    variables: List[str] = field(default_factory=list)
    rows: List[Dict[str, Optional[str]]] = field(default_factory=list)
    raw_turtle: Optional[str] = None
    ask_result: Optional[bool] = None
    elapsed_ms: float = 0.0
    payload_bytes: int = 0
    executed_at_utc: str = ""
    params_applied: Dict[str, Any] = field(default_factory=dict)


# ------------------------------------------------------------------------------
# Leitura de metadados do cabeçalho `.rq`
# ------------------------------------------------------------------------------
def strip_sparql_comments(query_text: str) -> str:
    """Remove comentários `# ...` fora de literais/IRIs para inspeção estrutural simples."""
    cleaned_lines: List[str] = []
    for line in query_text.splitlines():
        in_iri = False
        in_quote: Optional[str] = None
        escaped = False
        out_chars: List[str] = []
        for ch in line:
            if escaped:
                out_chars.append(ch)
                escaped = False
                continue
            if ch == "\\" and in_quote is not None:
                out_chars.append(ch)
                escaped = True
                continue
            if in_quote is None and not in_iri and ch == "<":
                in_iri = True
            elif in_iri and ch == ">":
                in_iri = False
            elif not in_iri and ch in ('"', "'"):
                if in_quote is None:
                    in_quote = ch
                elif in_quote == ch:
                    in_quote = None
            elif not in_iri and in_quote is None and ch == "#":
                break
            out_chars.append(ch)
        cleaned_lines.append("".join(out_chars))
    return "\n".join(cleaned_lines)


def _detect_endpoint_kind(endpoint_field: str) -> str:
    low = endpoint_field.lower()
    if "query.wikidata.org" in low and not low.startswith("/financas"):
        return "wdqs"
    if f"/{FUSEKI_DATASET_RAW}/" in low or "/financas-raw/" in low:
        return "raw"
    if f"/{FUSEKI_DATASET_INF}/" in low or "/financas/" in low:
        return "inf"
    return "custom"


def _detect_query_form(query_text: str) -> str:
    body = strip_sparql_comments(query_text)
    m = re.search(r"\b(SELECT|CONSTRUCT|ASK|DESCRIBE)\b", body, flags=re.IGNORECASE)
    if not m:
        raise ValueError("Forma de consulta SPARQL não reconhecida (esperado SELECT/CONSTRUCT/ASK/DESCRIBE).")
    return m.group(1).upper()


def parse_query_metadata(path: Path) -> QueryMetadata:
    """Analisa cabeçalho padronizado e propriedades estruturais de um arquivo `.rq`."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    header_lines: List[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            if header_lines:
                break
            continue
        if stripped.startswith("#"):
            header_lines.append(line)
        else:
            break

    title = ""
    fields: Dict[str, str] = {}
    current_key: Optional[str] = None
    field_re = re.compile(r"^#\s*([A-Za-zÀ-ÿ0-9_ ]+?):\s*(.*)$")

    for raw in header_lines:
        content = raw.lstrip()
        # Ignora linhas separadoras tipo `# =======`
        if re.match(r"^#\s*[=\-]{4,}\s*$", content):
            continue
        m = field_re.match(content)
        if m:
            key = m.group(1).strip()
            val = m.group(2).strip()
            fields[key] = val
            current_key = key
        elif not title:
            title = content.lstrip("#").strip()
            current_key = None
        elif current_key is not None:
            continuation = content.lstrip("#").strip()
            if continuation:
                fields[current_key] = f"{fields[current_key]} {continuation}".strip()

    query_id = title.split("—", 1)[0].split(" - ", 1)[0].strip() if title else path.stem.upper()
    endpoint_raw = fields.get("Endpoint", f"/{FUSEKI_DATASET_INF}/sparql")
    endpoint_kind = _detect_endpoint_kind(endpoint_raw)
    query_form = _detect_query_form(text)

    body_no_comments = strip_sparql_comments(text)
    uses_service = bool(re.search(r"\bSERVICE\s+(?:SILENT\s+)?<https?://", body_no_comments, flags=re.IGNORECASE))
    has_params_block = ("# >>> PARAMS" in text) and ("# <<< PARAMS" in text)

    return QueryMetadata(
        path=path,
        stem=path.stem,
        title=title,
        query_id=query_id,
        fields=fields,
        endpoint_raw=endpoint_raw,
        endpoint_kind=endpoint_kind,
        query_form=query_form,
        uses_service=uses_service,
        has_params_block=has_params_block,
    )


# ------------------------------------------------------------------------------
# Validação por lista branca e injeção segura no bloco PARAMS (Decisão D9)
# ------------------------------------------------------------------------------
def validate_tickers(tickers: Sequence[str]) -> List[str]:
    """Valida tickers contra o catálogo oficial das 5 companhias (lista branca)."""
    valid: List[str] = []
    for raw in tickers:
        ticker = raw.strip().upper()
        if ticker not in COMPANIES_BY_TICKER:
            raise ValueError(
                f"Ticker inválido '{raw}'. Permitidos: {sorted(COMPANIES_BY_TICKER.keys())}"
            )
        if ticker not in valid:
            valid.append(ticker)
    if not valid:
        raise ValueError("Lista de tickers vazia.")
    return valid


def validate_periodos(periodos: Sequence[str]) -> List[str]:
    """Valida períodos fiscais contra a janela congelada D2 (`2024-Q1`..`2025-Q4`)."""
    valid: List[str] = []
    allowed = set(PERIODS)
    for raw in periodos:
        p = raw.strip().upper()
        if p not in allowed:
            raise ValueError(f"Período inválido '{raw}'. Permitidos: {list(PERIODS)}")
        if p not in valid:
            valid.append(p)
    if not valid:
        raise ValueError("Lista de períodos vazia.")
    return valid


def validate_codigo_conta(codigo: str) -> str:
    """Valida código hierárquico CVM (ex.: '2', '2.01.04') contra regex estrita."""
    code = codigo.strip()
    if not CVM_ACCOUNT_CODE_RE.match(code):
        raise ValueError(
            f"Código de conta CVM inválido '{codigo}'. Formato esperado: dígitos separados por ponto (ex.: 2.01.04)."
        )
    return code


def validate_conceitos(conceitos: Sequence[str]) -> List[str]:
    """Valida conceitos financeiros contra os 4 indivíduos canônicos da ontologia."""
    lookup = {k.lower(): k for k in CONCEPT_URI_MAP}
    valid: List[str] = []
    for raw in conceitos:
        key = raw.strip().lower()
        if key not in lookup:
            raise ValueError(
                f"Conceito financeiro inválido '{raw}'. Permitidos: {list(CONCEPT_URI_MAP.keys())}"
            )
        canonical = lookup[key]
        if canonical not in valid:
            valid.append(canonical)
    if not valid:
        raise ValueError("Lista de conceitos vazia.")
    return valid


def render_query_template(
    query_text: str,
    *,
    empresas: Optional[Sequence[str]] = None,
    periodos: Optional[Sequence[str]] = None,
    codigo_raiz: Optional[str] = None,
    conceitos: Optional[Sequence[str]] = None,
) -> Tuple[str, Dict[str, Any]]:
    """Substitui declarações `VALUES` dentro de `# >>> PARAMS ... # <<< PARAMS` de forma segura."""
    applied: Dict[str, Any] = {}
    if not any(x is not None for x in (empresas, periodos, codigo_raiz, conceitos)):
        return query_text, applied

    block_re = re.compile(
        r"(^[ \t]*# >>> PARAMS[ \t]*\r?\n)(.*?)(^[ \t]*# <<< PARAMS[ \t]*$)",
        flags=re.MULTILINE | re.DOTALL,
    )
    match = block_re.search(query_text)
    if not match:
        raise ValueError("A consulta não possui bloco delimitado `# >>> PARAMS ... # <<< PARAMS`.")

    prefix_marker, block_body, suffix_marker = match.group(1), match.group(2), match.group(3)
    updated_body = block_body

    def _replace_values(var_names: Tuple[str, ...], new_values: str, label: str) -> None:
        nonlocal updated_body
        for var in var_names:
            pattern = re.compile(
                rf"^([ \t]*)VALUES[ \t]+\?{re.escape(var)}[ \t]+\{{[^\}}]*\}}",
                flags=re.MULTILINE,
            )
            if pattern.search(updated_body):
                updated_body = pattern.sub(
                    rf"\1VALUES ?{var} {{ {new_values} }}",
                    updated_body,
                    count=1,
                )
                return
        raise ValueError(
            f"Parâmetro '{label}' não é aceito por esta consulta (variável ausente no bloco PARAMS)."
        )

    if empresas is not None:
        tickers = validate_tickers(empresas)
        _replace_values(("empresa",), " ".join(f"emp:{t}" for t in tickers), "empresa")
        applied["empresas"] = tickers

    if periodos is not None:
        pers = validate_periodos(periodos)
        _replace_values(("periodo", "periodoParam"), " ".join(f'"{p}"^^xsd:string' for p in pers), "periodo")
        applied["periodos"] = pers

    if codigo_raiz is not None:
        code = validate_codigo_conta(codigo_raiz)
        _replace_values(("codigoRaiz",), f'"{code}"^^xsd:string', "codigo_raiz")
        applied["codigo_raiz"] = code

    if conceitos is not None:
        concs = validate_conceitos(conceitos)
        _replace_values(("conceito",), " ".join(f"conceito:{c}" for c in concs), "conceito")
        applied["conceitos"] = concs

    rendered = (
        query_text[: match.start()]
        + prefix_marker
        + updated_body
        + suffix_marker
        + query_text[match.end() :]
    )
    return rendered, applied


# ------------------------------------------------------------------------------
# Resolução de endpoints e execução HTTP / RDFLib
# ------------------------------------------------------------------------------
def resolve_endpoint_url(endpoint_spec: str) -> str:
    """Resolve atalho ('inf', 'raw', 'wdqs') ou caminho relativo para URL completa."""
    spec = endpoint_spec.strip()
    if spec == "inf":
        return f"{FUSEKI_PUBLIC_URL}/{FUSEKI_DATASET_INF}/sparql"
    if spec == "raw":
        return f"{FUSEKI_PUBLIC_URL}/{FUSEKI_DATASET_RAW}/sparql"
    if spec == "wdqs":
        return WIKIDATA_ENDPOINT
    if spec.startswith(("http://", "https://")):
        return spec
    if spec.startswith("/"):
        return f"{FUSEKI_PUBLIC_URL}{spec}"
    raise ValueError(f"Endpoint não reconhecido: '{endpoint_spec}'")


def execute_sparql_http(
    query_text: str,
    endpoint_url: str,
    *,
    query_stem: str = "inline",
    query_id: str = "INLINE",
    query_form: Optional[str] = None,
    timeout_s: float = 90.0,
    retry_on_429: bool = False,
    max_retries_429: int = 2,
    params_applied: Optional[Dict[str, Any]] = None,
) -> QueryExecutionResult:
    """Executa consulta SPARQL via HTTP POST com medição de latência e tamanho do payload."""
    form = query_form or _detect_query_form(query_text)
    accept = "text/turtle" if form == "CONSTRUCT" else "application/sparql-results+json"
    headers = {
        "Accept": accept,
        "User-Agent": USER_AGENT,
    }

    attempts = 0
    while True:
        attempts += 1
        t0 = time.perf_counter()
        resp = requests.post(
            endpoint_url,
            data={"query": query_text},
            headers=headers,
            timeout=timeout_s,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        executed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        if resp.status_code == 429:
            retry_header = resp.headers.get("Retry-After")
            retry_after: Optional[float] = None
            if retry_header:
                try:
                    retry_after = float(retry_header)
                except ValueError:
                    retry_after = None
            if retry_on_429 and attempts <= max_retries_429:
                wait_s = retry_after if retry_after is not None else 62.0
                logger.warning(
                    "HTTP 429 em %s (tentativa %d/%d). Aguardando %.1fs conforme Retry-After...",
                    endpoint_url,
                    attempts,
                    max_retries_429,
                    wait_s,
                )
                time.sleep(wait_s)
                continue
            raise RateLimitError(
                f"HTTP 429 Too Many Requests em {endpoint_url}: {resp.text[:300]}",
                retry_after_s=retry_after,
            )

        if resp.status_code >= 400:
            raise RuntimeError(
                f"Erro SPARQL HTTP {resp.status_code} em {endpoint_url}: {resp.text[:500]}"
            )

        payload_bytes = len(resp.content)
        result = QueryExecutionResult(
            query_stem=query_stem,
            query_id=query_id,
            query_form=form,
            endpoint=endpoint_url,
            mode="http",
            elapsed_ms=elapsed_ms,
            payload_bytes=payload_bytes,
            executed_at_utc=executed_at,
            params_applied=params_applied or {},
        )

        if form == "CONSTRUCT":
            result.raw_turtle = resp.text
            return result

        data = resp.json()
        if form == "ASK":
            result.ask_result = bool(data.get("boolean"))
            return result

        vars_list = list(data.get("head", {}).get("vars", []))
        rows: List[Dict[str, Optional[str]]] = []
        for binding in data.get("results", {}).get("bindings", []):
            row: Dict[str, Optional[str]] = {}
            for var in vars_list:
                row[var] = binding[var]["value"] if var in binding else None
            rows.append(row)

        result.variables = vars_list
        result.rows = rows
        return result


def build_offline_rdf_store(
    *,
    use_named_graphs: bool = False,
    union_named_graph: bool = False,
    include_wikidata_snapshot: bool = False,
) -> Graph | Dataset:
    """Carrega os 11 artefatos RDF locais (`ontologia/` + `out/`) para execução offline."""
    sources = list(get_named_graphs())
    if include_wikidata_snapshot and WIKIDATA_SNAPSHOT_PATH.is_file():
        sources.append(("http://tcc.br/graph/wikidata-snapshot", WIKIDATA_SNAPSHOT_PATH))

    if not use_named_graphs and not union_named_graph:
        g = Graph()
        bind_prefixes(g)
        for _, ttl_path in sources:
            g.parse(str(ttl_path), format="turtle")
        return g

    ds = Dataset(default_union=False)
    if union_named_graph:
        ug = ds.graph(URIRef(UNION_GRAPH_URI))
        for _, ttl_path in sources:
            ug.parse(str(ttl_path), format="turtle")
    else:
        for g_uri, ttl_path in sources:
            ds.graph(URIRef(g_uri)).parse(str(ttl_path), format="turtle")
    return ds


def execute_sparql_rdflib(
    query_text: str,
    *,
    query_stem: str = "inline",
    query_id: str = "INLINE",
    query_form: Optional[str] = None,
    store: Optional[Graph | Dataset] = None,
    include_wikidata_snapshot: bool = False,
    params_applied: Optional[Dict[str, Any]] = None,
) -> QueryExecutionResult:
    """Executa uma consulta SPARQL localmente via RDFLib (sem Docker e sem reasoner OWL)."""
    form = query_form or _detect_query_form(query_text)
    body = strip_sparql_comments(query_text)
    uses_union = UNION_GRAPH_URI in body
    uses_graph = bool(re.search(r"\bGRAPH\b", body, flags=re.IGNORECASE))

    target = store
    if target is None:
        target = build_offline_rdf_store(
            use_named_graphs=uses_graph and not uses_union,
            union_named_graph=uses_union,
            include_wikidata_snapshot=include_wikidata_snapshot,
        )

    t0 = time.perf_counter()
    qres = target.query(query_text)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    executed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    result = QueryExecutionResult(
        query_stem=query_stem,
        query_id=query_id,
        query_form=form,
        endpoint="rdflib://offline",
        mode="rdflib",
        elapsed_ms=elapsed_ms,
        executed_at_utc=executed_at,
        params_applied=params_applied or {},
    )

    if form == "CONSTRUCT":
        ttl = qres.serialize(format="turtle")
        ttl_str = ttl.decode("utf-8") if isinstance(ttl, bytes) else str(ttl)
        result.raw_turtle = ttl_str
        result.payload_bytes = len(ttl_str.encode("utf-8"))
        return result

    if form == "ASK":
        result.ask_result = bool(qres.askAnswer)
        return result

    vars_list = [str(v) for v in qres.vars]
    rows: List[Dict[str, Optional[str]]] = []
    for rec in qres:
        row: Dict[str, Optional[str]] = {}
        for idx, var in enumerate(vars_list):
            val = rec[idx]
            row[var] = str(val) if val is not None else None
        rows.append(row)

    result.variables = vars_list
    result.rows = rows
    result.payload_bytes = len(json.dumps(rows, ensure_ascii=False).encode("utf-8"))
    return result


# ------------------------------------------------------------------------------
# Descoberta, execução completa e exportação
# ------------------------------------------------------------------------------
def discover_query_files(queries_dir: Path = QUERIES_DIR) -> List[Path]:
    """Retorna todos os arquivos `.rq` ordenados na pasta `queries/`."""
    return sorted(queries_dir.glob("*.rq"))


def resolve_query_path(query_name: str, queries_dir: Path = QUERIES_DIR) -> Path:
    """Resolve nome curto (stem), nome de arquivo ou caminho completo para um `.rq`."""
    candidate = Path(query_name)
    if candidate.is_file():
        return candidate
    if not query_name.endswith(".rq"):
        candidate = queries_dir / f"{query_name}.rq"
    else:
        candidate = queries_dir / query_name
    if candidate.is_file():
        return candidate
    available = [p.stem for p in discover_query_files(queries_dir)]
    raise FileNotFoundError(
        f"Consulta '{query_name}' não encontrada em {queries_dir}. Disponíveis: {available}"
    )


def run_query_file(
    path: Path,
    *,
    endpoint_override: Optional[str] = None,
    mode: str = "http",
    empresas: Optional[Sequence[str]] = None,
    periodos: Optional[Sequence[str]] = None,
    codigo_raiz: Optional[str] = None,
    conceitos: Optional[Sequence[str]] = None,
    timeout_s: float = 90.0,
    retry_on_429: bool = False,
    include_wikidata_snapshot: bool = False,
    offline_store: Optional[Graph | Dataset] = None,
) -> Tuple[QueryMetadata, QueryExecutionResult]:
    """Lê, valida parâmetros e executa um arquivo `.rq`."""
    meta = parse_query_metadata(path)
    raw_query = path.read_text(encoding="utf-8")
    rendered, applied = render_query_template(
        raw_query,
        empresas=empresas,
        periodos=periodos,
        codigo_raiz=codigo_raiz,
        conceitos=conceitos,
    )

    if mode == "rdflib":
        res = execute_sparql_rdflib(
            rendered,
            query_stem=meta.stem,
            query_id=meta.query_id,
            query_form=meta.query_form,
            store=offline_store,
            include_wikidata_snapshot=include_wikidata_snapshot,
            params_applied=applied,
        )
        return meta, res

    endpoint_spec = endpoint_override or meta.endpoint_kind
    endpoint_url = resolve_endpoint_url(endpoint_spec)
    res = execute_sparql_http(
        rendered,
        endpoint_url,
        query_stem=meta.stem,
        query_id=meta.query_id,
        query_form=meta.query_form,
        timeout_s=timeout_s,
        retry_on_429=retry_on_429,
        params_applied=applied,
    )
    return meta, res


def save_execution_result(
    meta: QueryMetadata,
    result: QueryExecutionResult,
    out_dir: Path = QUERIES_RESULTS_DIR,
    suffix: str = "",
) -> List[Path]:
    """Salva saída estruturada em CSV/JSON (ou `.ttl` para `CONSTRUCT`)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    base_name = f"{meta.stem}{suffix}"
    saved: List[Path] = []

    if result.query_form == "CONSTRUCT" and result.raw_turtle is not None:
        ttl_path = out_dir / f"{base_name}.ttl"
        ttl_path.write_text(result.raw_turtle, encoding="utf-8")
        saved.append(ttl_path)
        return saved

    csv_path = out_dir / f"{base_name}.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=result.variables)
        writer.writeheader()
        for row in result.rows:
            writer.writerow({k: ("" if v is None else v) for k, v in row.items()})
    saved.append(csv_path)

    json_path = out_dir / f"{base_name}.json"
    payload = {
        "query_id": result.query_id,
        "query_stem": result.query_stem,
        "title": meta.title,
        "pergunta": meta.fields.get("Pergunta", ""),
        "conceito": meta.fields.get("Conceito", ""),
        "endpoint": result.endpoint,
        "mode": result.mode,
        "executed_at_utc": result.executed_at_utc,
        "elapsed_ms": round(result.elapsed_ms, 2),
        "payload_bytes": result.payload_bytes,
        "params_applied": result.params_applied,
        "row_count": len(result.rows),
        "variables": result.variables,
        "rows": result.rows,
    }
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    saved.append(json_path)
    return saved


def measure_query_timings(
    path: Path,
    *,
    warmup: int = 1,
    repetitions: int = 5,
    endpoint_override: Optional[str] = None,
    mode: str = "http",
    wdqs_spacing_s: float = 5.0,
    retry_on_429: bool = True,
    **param_kwargs: Any,
) -> Tuple[QueryMetadata, QueryExecutionResult, Dict[str, Any]]:
    """Executa aquecimento + repetições e calcula estatísticas aproximadas de latência."""
    meta = parse_query_metadata(path)
    is_remote = meta.uses_service or meta.endpoint_kind == "wdqs"

    for i in range(warmup):
        if is_remote and i > 0:
            time.sleep(wdqs_spacing_s)
        run_query_file(
            path,
            endpoint_override=endpoint_override,
            mode=mode,
            retry_on_429=retry_on_429,
            **param_kwargs,
        )

    times_ms: List[float] = []
    last_result: Optional[QueryExecutionResult] = None
    for i in range(repetitions):
        if is_remote and (warmup > 0 or i > 0):
            time.sleep(wdqs_spacing_s)
        _, res = run_query_file(
            path,
            endpoint_override=endpoint_override,
            mode=mode,
            retry_on_429=retry_on_429,
            **param_kwargs,
        )
        times_ms.append(res.elapsed_ms)
        last_result = res

    assert last_result is not None
    sorted_t = sorted(times_ms)
    p95_idx = min(len(sorted_t) - 1, max(0, int(round(0.95 * (len(sorted_t) - 1)))))
    summary = {
        "query_id": meta.query_id,
        "query_stem": meta.stem,
        "endpoint": last_result.endpoint,
        "mode": mode,
        "warmup": warmup,
        "repetitions": repetitions,
        "row_count": len(last_result.rows),
        "payload_bytes": last_result.payload_bytes,
        "min_ms": round(min(sorted_t), 2),
        "median_ms": round(statistics.median(sorted_t), 2),
        "mean_ms": round(statistics.mean(sorted_t), 2),
        "p95_ms": round(sorted_t[p95_idx], 2),
        "max_ms": round(max(sorted_t), 2),
        "samples_ms": [round(x, 2) for x in times_ms],
        "measured_at_utc": last_result.executed_at_utc,
    }
    return meta, last_result, summary


def format_result_table(result: QueryExecutionResult, max_rows: int = 20) -> str:
    """Formata os bindings em tabela compacta legível para terminal."""
    if result.query_form == "CONSTRUCT" and result.raw_turtle is not None:
        lines = result.raw_turtle.splitlines()
        preview = "\n".join(lines[:max_rows])
        return f"{preview}\n... ({len(lines)} linhas Turtle, {result.payload_bytes} bytes)"
    if result.query_form == "ASK":
        return f"ASK -> {result.ask_result}"
    if not result.rows:
        return "(0 linhas retornadas)"

    cols = result.variables
    shown = result.rows[:max_rows]

    def _short(val: Optional[str]) -> str:
        if val is None:
            return "N/A"
        s = str(val)
        for prefix_uri, short_p in (
            ("http://tcc.br/id/empresa/", "emp:"),
            ("http://tcc.br/id/lancamento/", "lanc:"),
            ("http://tcc.br/id/conceito/", "conceito:"),
            ("http://tcc.br/id/noticia/", "noticia:"),
            ("http://www.wikidata.org/entity/", "wd:"),
        ):
            if s.startswith(prefix_uri):
                s = short_p + s[len(prefix_uri) :]
                break
        return s if len(s) <= 44 else s[:41] + "..."

    widths = {c: max(len(c), max(len(_short(r.get(c))) for r in shown)) for c in cols}
    header = " | ".join(f"{c:<{widths[c]}}" for c in cols)
    sep = "-+-".join("-" * widths[c] for c in cols)
    body = [
        " | ".join(f"{_short(r.get(c)):<{widths[c]}}" for c in cols)
        for r in shown
    ]
    extra = f"\n... (+{len(result.rows) - len(shown)} linhas omitidas)" if len(result.rows) > len(shown) else ""
    return "\n".join([header, sep, *body]) + extra


def sha256_file(path: Path) -> str:
    """Calcula hash SHA-256 hexadecimal de um arquivo."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate_wikidata_snapshot(
    out_path: Path = WIKIDATA_SNAPSHOT_PATH,
    *,
    retry_on_429: bool = True,
) -> Dict[str, Any]:
    """Executa `q4_snapshot_construct.rq` no WDQS e grava `out/wikidata-snapshot.ttl` padronizado."""
    qpath = resolve_query_path("q4_snapshot_construct")
    meta, res = run_query_file(qpath, mode="http", retry_on_429=retry_on_429)
    if res.raw_turtle is None:
        raise RuntimeError("Consulta CONSTRUCT não retornou conteúdo Turtle.")

    g = Graph()
    g.parse(data=res.raw_turtle, format="turtle")
    g.bind("wd", "http://www.wikidata.org/entity/", override=True)
    g.bind("wdt", "http://www.wikidata.org/prop/direct/", override=True)
    g.bind("rdfs", "http://www.w3.org/2000/01/rdf-schema#", override=True)

    serialized = g.serialize(format="turtle")
    ttl_body = serialized.decode("utf-8") if isinstance(serialized, bytes) else str(serialized)
    header = (
        "# =============================================================================\n"
        "# Snapshot offline da Wikidata — Plano B de contingência (Decisão D8 / Ameaça A5)\n"
        f"# Capturado em (UTC): {res.executed_at_utc}\n"
        f"# Endpoint origem:    {res.endpoint}\n"
        f"# Consulta origem:    queries/{meta.path.name}\n"
        f"# Total de triplas:   {len(g)}\n"
        "# Carga sob demanda:  python -m etl.load_fuseki --graphs wikidata-snapshot\n"
        "# Remoção pós-teste:  python -m etl.load_fuseki --delete-graphs wikidata-snapshot\n"
        "# =============================================================================\n\n"
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(header + ttl_body, encoding="utf-8")
    digest = sha256_file(out_path)
    logger.info(
        "Snapshot Wikidata salvo em %s (%d triplas, %d bytes, SHA-256=%s)",
        out_path,
        len(g),
        out_path.stat().st_size,
        digest,
    )
    return {
        "path": str(out_path),
        "triples": len(g),
        "bytes": out_path.stat().st_size,
        "sha256": digest,
        "captured_at_utc": res.executed_at_utc,
        "elapsed_ms": round(res.elapsed_ms, 2),
        "endpoint": res.endpoint,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Executa, valida e mede consultas SPARQL versionadas do TCC (Bloco 3)."
    )
    parser.add_argument("--listar", action="store_true", help="Lista todas as consultas `.rq` e seus metadados.")
    parser.add_argument(
        "--gerar-snapshot-wikidata",
        action="store_true",
        help="Executa `q4_snapshot_construct.rq` no WDQS e grava `out/wikidata-snapshot.ttl` (D8).",
    )
    parser.add_argument("--query", nargs="+", help="Nome(s) curto(s) ou caminho(s) de arquivos `.rq`.")
    parser.add_argument("--principais", action="store_true", help="Executa o conjunto principal (Q1, Q1', Q2, Q3, Q4).")
    parser.add_argument("--todas", action="store_true", help="Executa todas as consultas SELECT em `queries/`.")
    parser.add_argument("--endpoint", help="Sobrescreve endpoint: 'inf', 'raw', 'wdqs' ou URL completa.")
    parser.add_argument("--modo", choices=("http", "rdflib"), default="http", help="Motor de execução.")
    parser.add_argument("--empresa", nargs="+", help="Filtra por ticker(s) da lista branca (ex.: WEGE3 PETR4).")
    parser.add_argument("--periodo", nargs="+", help="Filtra por período(s) D2 (ex.: 2025-Q3).")
    parser.add_argument("--codigo-raiz", help="Código de conta CVM raiz para Q3 (ex.: 2.01.04).")
    parser.add_argument("--conceito", nargs="+", help="Filtra por conceito(s) canônico(s) (ex.: Divida Lucro).")
    parser.add_argument("--salvar", action="store_true", help="Exporta resultados em `queries/resultados/`.")
    parser.add_argument("--sufixo", default="", help="Sufixo opcional nos arquivos salvos (ex.: _raw).")
    parser.add_argument("--aquecimento", type=int, default=0, help="Número de execuções de aquecimento.")
    parser.add_argument("--repeticoes", type=int, default=1, help="Número de execuções medidas.")
    parser.add_argument("--salvar-tempos", action="store_true", help="Salva `queries/resultados/tempos-aproximados.csv`.")
    parser.add_argument("--espacamento-wdqs", type=float, default=5.0, help="Intervalo (s) entre chamadas WDQS/SERVICE.")
    parser.add_argument("--retry-429", action="store_true", help="Aguarda Retry-After e tenta novamente em HTTP 429.")
    parser.add_argument("--max-linhas", type=int, default=20, help="Máximo de linhas exibidas no terminal.")
    args = parser.parse_args()

    if args.listar:
        files = discover_query_files()
        print(f"{'Arquivo':<32} | {'ID':<5} | {'Forma':<9} | {'Endpoint':<8} | {'Conceito'}")
        print("-" * 105)
        for p in files:
            m = parse_query_metadata(p)
            conceito = m.fields.get("Conceito", "")
            print(f"{p.stem:<32} | {m.query_id:<5} | {m.query_form:<9} | {m.endpoint_kind:<8} | {conceito[:52]}")
        return

    if args.gerar_snapshot_wikidata:
        info = generate_wikidata_snapshot(retry_on_429=True)
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return

    targets: List[Path] = []
    if args.query:
        targets = [resolve_query_path(q) for q in args.query]
    elif args.principais:
        targets = [resolve_query_path(stem) for stem in MAIN_QUERY_STEMS if (QUERIES_DIR / f"{stem}.rq").is_file()]
    elif args.todas:
        targets = [p for p in discover_query_files() if parse_query_metadata(p).query_form == "SELECT"]
    else:
        parser.error("Informe --listar, --query, --principais ou --todas.")

    timing_rows: List[Dict[str, Any]] = []
    for idx, qpath in enumerate(targets):
        meta_preview = parse_query_metadata(qpath)
        if idx > 0 and (meta_preview.uses_service or meta_preview.endpoint_kind == "wdqs"):
            time.sleep(args.espacamento_wdqs)

        if args.aquecimento > 0 or args.repeticoes > 1:
            meta, res, summary = measure_query_timings(
                qpath,
                warmup=args.aquecimento,
                repetitions=args.repeticoes,
                endpoint_override=args.endpoint,
                mode=args.modo,
                wdqs_spacing_s=args.espacamento_wdqs,
                retry_on_429=args.retry_429,
                empresas=args.empresa,
                periodos=args.periodo,
                codigo_raiz=args.codigo_raiz,
                conceitos=args.conceito,
            )
            timing_rows.append(summary)
            print(
                f"\n=== {meta.title} [{res.endpoint}] ===\n"
                f"Linhas: {len(res.rows)} | Payload: {res.payload_bytes} B | "
                f"Mediana: {summary['median_ms']:.2f} ms (mín {summary['min_ms']:.2f} / máx {summary['max_ms']:.2f}, n={args.repeticoes})"
            )
        else:
            meta, res = run_query_file(
                qpath,
                endpoint_override=args.endpoint,
                mode=args.modo,
                empresas=args.empresa,
                periodos=args.periodo,
                codigo_raiz=args.codigo_raiz,
                conceitos=args.conceito,
                retry_on_429=args.retry_429,
            )
            print(
                f"\n=== {meta.title} [{res.endpoint}] ===\n"
                f"Linhas: {len(res.rows)} | Payload: {res.payload_bytes} B | Tempo: {res.elapsed_ms:.2f} ms"
            )

        print(format_result_table(res, max_rows=args.max_linhas))

        if args.salvar:
            saved = save_execution_result(meta, res, suffix=args.sufixo)
            logger.info("Salvo(s): %s", ", ".join(str(p.relative_to(QUERIES_DIR.parent)) for p in saved))

    if args.salvar_tempos and timing_rows:
        QUERIES_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        t_csv = QUERIES_RESULTS_DIR / "tempos-aproximados.csv"
        fieldnames = [
            "query_id",
            "query_stem",
            "endpoint",
            "mode",
            "warmup",
            "repetitions",
            "row_count",
            "payload_bytes",
            "min_ms",
            "median_ms",
            "mean_ms",
            "p95_ms",
            "max_ms",
            "measured_at_utc",
        ]
        with t_csv.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            for r in timing_rows:
                writer.writerow({k: r[k] for k in fieldnames})
        t_json = QUERIES_RESULTS_DIR / "tempos-aproximados.json"
        t_json.write_text(json.dumps(timing_rows, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("Tempos aproximados salvos em %s e %s", t_csv, t_json)


if __name__ == "__main__":
    main()
