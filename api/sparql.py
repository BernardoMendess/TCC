"""Cliente assíncrono para Apache Jena Fuseki e carregador seguro de templates SPARQL.

Reutiliza diretamente os arquivos `.rq` versionados em `queries/` e o motor de
validação por listas brancas em `queries/templates.py` (Decisão D9), evitando
duplicação de consultas e eliminando risco de injeção SPARQL.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import httpx
from rdflib import Graph

from api.settings import API_DIR, Settings
from etl.config import QUERIES_DIR, USER_AGENT, bind_prefixes
from queries.templates import render_query_template

logger = logging.getLogger("api.sparql")

API_QUERIES_DIR = API_DIR / "queries"


class FusekiUnavailableError(RuntimeError):
    """Erro levantado quando o Fuseki está indisponível, dá timeout ou retorna 5xx."""


class FederatedUpstreamError(RuntimeError):
    """Erro levantado quando a federação remota (Wikidata/WDQS via SERVICE) falha."""


@dataclass(frozen=True)
class SparqlSelectResult:
    """Resultado normalizado de uma consulta SPARQL SELECT."""

    variables: List[str]
    rows: List[Dict[str, Optional[str]]]
    elapsed_ms: float
    endpoint: str


@lru_cache(maxsize=32)
def _load_query_text(query_path_str: str) -> str:
    path = Path(query_path_str)
    if not path.is_file():
        raise FileNotFoundError(f"Template SPARQL não encontrado: {path}")
    return path.read_text(encoding="utf-8")


def resolve_template_path(stem: str) -> Path:
    """Resolve um template `.rq` em `queries/` (Bloco 3) ou `api/queries/` (CONSTRUCT)."""
    filename = stem if stem.endswith(".rq") else f"{stem}.rq"
    for base in (QUERIES_DIR, API_QUERIES_DIR):
        candidate = base / filename
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Template SPARQL '{filename}' ausente em {QUERIES_DIR} e {API_QUERIES_DIR}.")


class FusekiClient:
    """Cliente HTTP assíncrono compartilhado para o Apache Jena Fuseki."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Optional[httpx.AsyncClient] = None

    async def start(self) -> None:
        if self._client is None:
            self._client = httpx.AsyncClient(
                headers={"User-Agent": USER_AGENT},
                limits=httpx.Limits(max_connections=30, max_keepalive_connections=15),
            )

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError("FusekiClient não inicializado (use o ciclo de vida lifespan).")
        return self._client

    def _resolve_endpoint(self, endpoint: str) -> str:
        if endpoint == "inf":
            return self._settings.fuseki_inf_sparql_url
        if endpoint == "raw":
            return self._settings.fuseki_raw_sparql_url
        raise ValueError(f"Endpoint Fuseki inválido: '{endpoint}'")

    async def ping(self) -> bool:
        """Verifica se o Fuseki responde HTTP 200 em /$/ping."""
        try:
            resp = await self._get_client().get(self._settings.fuseki_ping_url, timeout=2.5)
            return resp.status_code == 200
        except httpx.HTTPError as exc:
            logger.warning("Fuseki ping falhou (%s): %s", self._settings.fuseki_ping_url, exc)
            return False

    async def select_template(
        self,
        stem: str,
        *,
        endpoint: str = "inf",
        empresas: Optional[Sequence[str]] = None,
        periodos: Optional[Sequence[str]] = None,
        conceitos: Optional[Sequence[str]] = None,
        codigo_raiz: Optional[str] = None,
        federated: bool = False,
        timeout_s: Optional[float] = None,
    ) -> SparqlSelectResult:
        """Carrega `.rq`, injeta parâmetros validados e executa SELECT assíncrono no Fuseki."""
        template_path = resolve_template_path(stem)
        raw_query = _load_query_text(str(template_path))
        rendered_query, _ = render_query_template(
            raw_query,
            empresas=empresas,
            periodos=periodos,
            conceitos=conceitos,
            codigo_raiz=codigo_raiz,
        )

        url = self._resolve_endpoint(endpoint)
        effective_timeout = (
            timeout_s
            if timeout_s is not None
            else (
                self._settings.fuseki_timeout_federated_s
                if federated
                else self._settings.fuseki_timeout_local_s
            )
        )

        t0 = time.perf_counter()
        try:
            resp = await self._get_client().post(
                url,
                data={"query": rendered_query},
                headers={"Accept": "application/sparql-results+json"},
                timeout=effective_timeout,
            )
        except httpx.TimeoutException as exc:
            msg = f"Timeout ({effective_timeout:.1f}s) ao executar '{stem}' em {url}."
            if federated:
                raise FederatedUpstreamError(msg) from exc
            raise FusekiUnavailableError(msg) from exc
        except httpx.HTTPError as exc:
            msg = f"Falha de conexão com o Fuseki em {url}: {exc}"
            if federated:
                raise FederatedUpstreamError(msg) from exc
            raise FusekiUnavailableError(msg) from exc

        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        if resp.status_code != 200:
            snippet = resp.text[:400].strip()
            msg = f"Fuseki retornou HTTP {resp.status_code} para '{stem}': {snippet}"
            if federated:
                raise FederatedUpstreamError(msg)
            raise FusekiUnavailableError(msg)

        try:
            payload = resp.json()
        except ValueError as exc:
            msg = f"Resposta JSON inválida do Fuseki para '{stem}': {exc}"
            if federated:
                raise FederatedUpstreamError(msg) from exc
            raise FusekiUnavailableError(msg) from exc

        vars_list = list(payload.get("head", {}).get("vars", []))
        rows: List[Dict[str, Optional[str]]] = []
        for binding in payload.get("results", {}).get("bindings", []):
            rows.append({var: binding[var]["value"] if var in binding else None for var in vars_list})

        return SparqlSelectResult(
            variables=vars_list,
            rows=rows,
            elapsed_ms=elapsed_ms,
            endpoint=url,
        )

    async def construct_company_turtle(self, ticker: str) -> Tuple[str, float]:
        """Executa `construct_empresa.rq` no endpoint inferido e devolve Turtle válido normalizado."""
        template_path = resolve_template_path("construct_empresa")
        raw_query = _load_query_text(str(template_path))
        rendered_query, _ = render_query_template(raw_query, empresas=[ticker])

        url = self._resolve_endpoint("inf")
        t0 = time.perf_counter()
        try:
            resp = await self._get_client().post(
                url,
                data={"query": rendered_query},
                headers={"Accept": "text/turtle"},
                timeout=self._settings.fuseki_timeout_local_s,
            )
        except httpx.HTTPError as exc:
            raise FusekiUnavailableError(f"Falha ao executar CONSTRUCT para {ticker}: {exc}") from exc

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if resp.status_code != 200:
            raise FusekiUnavailableError(
                f"Fuseki retornou HTTP {resp.status_code} no CONSTRUCT de {ticker}: {resp.text[:300]}"
            )

        # Valida e re-serializa com os prefixos oficiais do TCC para garantir Turtle canônico
        g = Graph()
        bind_prefixes(g)
        g.parse(data=resp.text, format="turtle")
        canonical_ttl = g.serialize(format="turtle")
        if isinstance(canonical_ttl, bytes):
            canonical_ttl = canonical_ttl.decode("utf-8")
        return canonical_ttl, elapsed_ms
