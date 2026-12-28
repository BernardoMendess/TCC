"""Carga idempotente dos Named Graphs no Apache Jena Fuseki (TDB2) + reinício do reasoner.

Funcionalidades:
- Aguarda saúde do Fuseki (GET /$/ping -> HTTP 200).
- Remove o grafo temporário http://tcc.br/graph/teste do Bloco 1 (evita colisão no UnionGraph).
- Carrega cada Named Graph via Graph Store Protocol PUT (idempotente).
- Reinicia o container 'fuseki' via docker compose para recomputar o InfModel (OWLMicroFBRuleReasoner).
- Invalida opcionalmente chaves 'ativo:*' no Redis (gancho pronto para a Fase 4).
- Executa auditoria pós-carga: contagem por Named Graph e contraste inferência (/financas) x raw.

Uso:
    # Carga completa dos 11 Named Graphs
    python -m etl.load_fuseki

    # Carga parcial (ex.: Fatia 1 - WEG 3T25)
    python -m etl.load_fuseki --graphs ontologia empresas itr-2025-Q3
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import requests

from etl.config import (
    FUSEKI_DATASET_INF,
    FUSEKI_DATASET_RAW,
    FUSEKI_PUBLIC_URL,
    GRAPH_NS,
    REDIS_URL,
    ROOT_DIR,
    get_named_graphs,
    get_optional_named_graphs,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("etl.load_fuseki")


def wait_fuseki(base_url: str = FUSEKI_PUBLIC_URL, timeout_s: int = 90) -> float:
    """Aguarda o Fuseki responder HTTP 200 em /$/ping e retorna o tempo de espera em segundos."""
    t0 = time.perf_counter()
    deadline = t0 + timeout_s
    ping_url = f"{base_url}/$/ping"
    while time.perf_counter() < deadline:
        try:
            resp = requests.get(ping_url, timeout=5)
            if resp.status_code == 200:
                elapsed = time.perf_counter() - t0
                logger.info("Fuseki saudável em %s (%.2fs)", ping_url, elapsed)
                return elapsed
        except requests.RequestException:
            pass
        time.sleep(1.5)
    raise TimeoutError(f"Fuseki não respondeu HTTP 200 em {ping_url} dentro de {timeout_s}s.")


def delete_graph(
    graph_uri: str,
    base_url: str = FUSEKI_PUBLIC_URL,
    raw_dataset: str = FUSEKI_DATASET_RAW,
) -> int:
    """Remove um Named Graph via GSP DELETE (ignora 404 se já inexistente)."""
    url = f"{base_url}/{raw_dataset}/data"
    resp = requests.delete(url, params={"graph": graph_uri}, timeout=30)
    if resp.status_code in (200, 204):
        logger.info("Grafo removido via DELETE: %s (HTTP %d)", graph_uri, resp.status_code)
    elif resp.status_code == 404:
        logger.info("Grafo já ausente (ignorado): %s (HTTP 404)", graph_uri)
    else:
        resp.raise_for_status()
    return resp.status_code


def put_graph(
    graph_uri: str,
    ttl_path: Path,
    base_url: str = FUSEKI_PUBLIC_URL,
    raw_dataset: str = FUSEKI_DATASET_RAW,
) -> int:
    """Carrega um arquivo Turtle em um Named Graph via GSP PUT (idempotente)."""
    if not ttl_path.is_file():
        raise FileNotFoundError(f"Arquivo Turtle ausente para carga: {ttl_path}")

    url = f"{base_url}/{raw_dataset}/data"
    payload = ttl_path.read_bytes()
    resp = requests.put(
        url,
        params={"graph": graph_uri},
        data=payload,
        headers={"Content-Type": "text/turtle; charset=utf-8"},
        timeout=120,
    )
    if resp.status_code not in (200, 201, 204):
        raise RuntimeError(
            f"Falha no PUT do grafo {graph_uri}: HTTP {resp.status_code} - {resp.text[:300]}"
        )
    logger.info(
        "PUT %s <- %s (%d bytes) -> HTTP %d",
        graph_uri,
        ttl_path.name,
        len(payload),
        resp.status_code,
    )
    return resp.status_code


def sparql_select(endpoint_url: str, query: str) -> List[Dict[str, Dict[str, str]]]:
    """Executa uma consulta SPARQL SELECT e retorna a lista de bindings JSON."""
    resp = requests.post(
        endpoint_url,
        data={"query": query},
        headers={"Accept": "application/sparql-results+json"},
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["results"]["bindings"]


def restart_fuseki_container() -> float:
    """Reinicia o serviço fuseki via docker compose e mede o tempo até voltar saudável."""
    logger.info("Reiniciando container 'fuseki' para recomputar InfModel OWL...")
    t0 = time.perf_counter()
    res = subprocess.run(
        ["docker", "compose", "restart", "fuseki"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Falha ao reiniciar fuseki: {res.stderr.strip()}")
    time.sleep(2.0)
    wait_fuseki()
    elapsed = time.perf_counter() - t0
    logger.info("Fuseki reiniciado e pronto com InfModel atualizado em %.2fs", elapsed)
    return elapsed


def invalidate_redis_cache(redis_url: str = REDIS_URL, pattern: str = "ativo:*") -> int:
    """Remove chaves `ativo:*` no Redis após nova carga ETL (client direto + fallback docker)."""
    try:
        import redis as redis_lib  # type: ignore[import-untyped]

        client = redis_lib.Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_connect_timeout=2.0,
            socket_timeout=2.0,
        )
        try:
            keys = list(client.scan_iter(match=pattern))
            if not keys:
                logger.info("Redis (%s): nenhuma chave '%s' para invalidar.", redis_url, pattern)
                return 0
            deleted = int(client.delete(*keys))
            logger.info("Redis (%s): %d chave(s) '%s' invalidada(s).", redis_url, deleted, pattern)
            return deleted
        finally:
            client.close()
    except Exception as exc:
        logger.debug("Invalidação direta via redis-py indisponível (%s); tentando docker compose.", exc)

    cmd_keys = ["docker", "compose", "exec", "-T", "redis", "redis-cli", "KEYS", pattern]
    res = subprocess.run(cmd_keys, cwd=str(ROOT_DIR), capture_output=True, text=True, check=False)
    if res.returncode != 0:
        logger.warning("Redis indisponível para invalidação (ignorado): %s", res.stderr.strip())
        return 0
    keys = [k.strip() for k in res.stdout.splitlines() if k.strip()]
    if not keys:
        logger.info("Redis: nenhuma chave '%s' para invalidar.", pattern)
        return 0
    del_res = subprocess.run(
        ["docker", "compose", "exec", "-T", "redis", "redis-cli", "DEL", *keys],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    if del_res.returncode == 0:
        logger.info("Redis: %d chave(s) '%s' invalidada(s).", len(keys), pattern)
        return len(keys)
    return 0


def audit_fuseki(
    base_url: str = FUSEKI_PUBLIC_URL,
    raw_dataset: str = FUSEKI_DATASET_RAW,
    inf_dataset: str = FUSEKI_DATASET_INF,
) -> Dict[str, object]:
    """Coleta contagem de triplas por Named Graph e contraste inferido x bruto."""
    raw_ep = f"{base_url}/{raw_dataset}/sparql"
    inf_ep = f"{base_url}/{inf_dataset}/sparql"

    q_counts = """
    SELECT ?g (COUNT(*) AS ?triplas)
    WHERE { GRAPH ?g { ?s ?p ?o } }
    GROUP BY ?g
    ORDER BY ?g
    """
    counts_bindings = sparql_select(raw_ep, q_counts)
    graph_counts = {b["g"]["value"]: int(b["triplas"]["value"]) for b in counts_bindings}

    q_debt = """
    PREFIX fibo-fbc-fi-fi: <https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/>
    SELECT (COUNT(DISTINCT ?x) AS ?qtd)
    WHERE { ?x a fibo-fbc-fi-fi:DebtInstrument . }
    """
    q_debt_raw_g = """
    PREFIX fibo-fbc-fi-fi: <https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/>
    SELECT (COUNT(DISTINCT ?x) AS ?qtd)
    WHERE { GRAPH ?g { ?x a fibo-fbc-fi-fi:DebtInstrument . } }
    """
    q_income = """
    PREFIX fibo-fnd-oac-own: <https://spec.edmcouncil.org/fibo/ontology/FND/OwnershipAndControl/Ownership/>
    SELECT (COUNT(DISTINCT ?x) AS ?qtd)
    WHERE { ?x a fibo-fnd-oac-own:Income . }
    """
    q_income_raw_g = """
    PREFIX fibo-fnd-oac-own: <https://spec.edmcouncil.org/fibo/ontology/FND/OwnershipAndControl/Ownership/>
    SELECT (COUNT(DISTINCT ?x) AS ?qtd)
    WHERE { GRAPH ?g { ?x a fibo-fnd-oac-own:Income . } }
    """
    q_debt_by_emp = """
    PREFIX fibo-fbc-fi-fi: <https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/>
    PREFIX tcc: <http://tcc.br/onto#>
    SELECT ?emp (COUNT(DISTINCT ?x) AS ?qtd)
    WHERE {
      ?x a fibo-fbc-fi-fi:DebtInstrument ;
         tcc:daEmpresa ?emp .
    }
    GROUP BY ?emp
    ORDER BY ?emp
    """

    debt_inf = int(sparql_select(inf_ep, q_debt)[0]["qtd"]["value"])
    debt_raw = int(sparql_select(raw_ep, q_debt_raw_g)[0]["qtd"]["value"])
    inc_inf = int(sparql_select(inf_ep, q_income)[0]["qtd"]["value"])
    inc_raw = int(sparql_select(raw_ep, q_income_raw_g)[0]["qtd"]["value"])
    debt_emp_rows = sparql_select(inf_ep, q_debt_by_emp)
    debt_by_emp = {b["emp"]["value"]: int(b["qtd"]["value"]) for b in debt_emp_rows}

    total_triples = sum(graph_counts.values())
    logger.info("=== AUDITORIA FUSEKI ===")
    logger.info("Named Graphs carregados: %d (total = %d triplas)", len(graph_counts), total_triples)
    for g_uri, cnt in graph_counts.items():
        logger.info("  %-42s : %6d triplas", g_uri, cnt)
    logger.info("Inferência DebtInstrument -> /%s: %d | /%s: %d", inf_dataset, debt_inf, raw_dataset, debt_raw)
    logger.info("Inferência Income         -> /%s: %d | /%s: %d", inf_dataset, inc_inf, raw_dataset, inc_raw)
    logger.info("DebtInstrument por empresa (/%s): %s", inf_dataset, debt_by_emp)

    return {
        "named_graphs": graph_counts,
        "total_named_graphs": len(graph_counts),
        "total_triples_raw": total_triples,
        "inference_contrast": {
            "debt_instrument_inf": debt_inf,
            "debt_instrument_raw": debt_raw,
            "income_inf": inc_inf,
            "income_raw": inc_raw,
            "debt_instrument_by_company": debt_by_emp,
        },
    }


def select_graphs(graph_names: Optional[Sequence[str]] = None) -> List[Tuple[str, Path]]:
    """Seleciona os 11 Named Graphs padrão ou um subconjunto explícito (inclui opcionais D8)."""
    default_graphs = get_named_graphs()
    if not graph_names:
        return default_graphs

    wanted = {name.strip() for name in graph_names}
    all_graphs = default_graphs + get_optional_named_graphs()
    available_map = {uri.rsplit("/", 1)[-1]: (uri, path) for uri, path in all_graphs}
    unknown = wanted - set(available_map.keys())
    if unknown:
        raise ValueError(
            f"Grafo(s) desconhecido(s): {sorted(unknown)}. Opções: {sorted(available_map.keys())}"
        )
    return [available_map[name] for name in available_map if name in wanted]


def run(
    graph_names: Optional[Sequence[str]] = None,
    delete_graph_names: Optional[Sequence[str]] = None,
    keep_teste: bool = False,
    no_restart: bool = False,
    flush_redis: bool = True,
    report_json: Optional[Path] = None,
) -> Dict[str, object]:
    """Executa carga/remoção idempotente de Named Graphs, reinício do Fuseki e auditoria."""
    wait_fuseki()

    if not keep_teste:
        delete_graph(str(GRAPH_NS.teste))

    deleted_status: Dict[str, int] = {}
    if delete_graph_names:
        for name in delete_graph_names:
            g_uri = str(GRAPH_NS[name.strip()])
            deleted_status[g_uri] = delete_graph(g_uri)

    put_results: Dict[str, int] = {}
    if not delete_graph_names or graph_names:
        selected = select_graphs(graph_names)
        for g_uri, ttl_path in selected:
            put_results[g_uri] = put_graph(g_uri, ttl_path)

    restart_seconds: Optional[float] = None
    if not no_restart:
        restart_seconds = restart_fuseki_container()

    redis_flushed = 0
    if flush_redis:
        redis_flushed = invalidate_redis_cache()

    audit = audit_fuseki()
    result = {
        "deleted_status": deleted_status,
        "put_status": put_results,
        "restart_seconds": restart_seconds,
        "redis_keys_invalidated": redis_flushed,
        "audit": audit,
    }

    if report_json is not None:
        report_json.parent.mkdir(parents=True, exist_ok=True)
        report_json.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("Relatório de carga salvo em %s", report_json)

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Carrega Named Graphs no Fuseki via PUT idempotente.")
    parser.add_argument(
        "--graphs",
        nargs="+",
        help="Nomes curtos dos grafos a carregar (ex.: ontologia empresas itr-2025-Q3 wikidata-snapshot).",
    )
    parser.add_argument(
        "--delete-graphs",
        nargs="+",
        help="Nomes curtos de grafos a remover via DELETE (ex.: wikidata-snapshot).",
    )
    parser.add_argument(
        "--keep-teste",
        action="store_true",
        help="Não remover o grafo temporário http://tcc.br/graph/teste do Bloco 1.",
    )
    parser.add_argument(
        "--no-restart",
        action="store_true",
        help="Não reiniciar o container Fuseki após os PUTs.",
    )
    parser.add_argument(
        "--no-flush-redis",
        action="store_true",
        help="Não tentar invalidar chaves 'ativo:*' no Redis.",
    )
    parser.add_argument(
        "--report-json",
        type=Path,
        help="Caminho opcional para salvar relatório JSON da carga e auditoria.",
    )
    args = parser.parse_args()
    run(
        graph_names=args.graphs,
        delete_graph_names=args.delete_graphs,
        keep_teste=args.keep_teste,
        no_restart=args.no_restart,
        flush_redis=not args.no_flush_redis,
        report_json=args.report_json,
    )


if __name__ == "__main__":
    main()
