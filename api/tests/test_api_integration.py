"""Testes de integração ponta a ponta contra a stack Docker (Fuseki + Redis + API).

Ignorados automaticamente caso a API não esteja acessível em `API_PUBLIC_URL`
(subir com `docker compose up -d --build`).
"""

from __future__ import annotations

import httpx
import pytest
from rdflib import Graph, Namespace, RDF, URIRef

from api.tests.conftest import API_PUBLIC_URL, api_stack_is_available
from etl.load_fuseki import invalidate_redis_cache

pytestmark = pytest.mark.skipif(
    not api_stack_is_available(),
    reason="API FastAPI indisponível em API_PUBLIC_URL (subir com `docker compose up -d --build`).",
)

FIBO_CB = Namespace("https://spec.edmcouncil.org/fibo/ontology/BE/LegalEntities/CorporateBodies/")


def test_integracao_health_e_contexto() -> None:
    r = httpx.get(f"{API_PUBLIC_URL}/health", timeout=10.0)
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["dependencies"]["fuseki"]["status"] == "ok"
    assert body["dependencies"]["redis"]["status"] == "ok"

    rc = httpx.get(f"{API_PUBLIC_URL}/context.jsonld", timeout=10.0)
    assert rc.status_code == 200
    assert "application/ld+json" in rc.headers["content-type"]


def test_integracao_miss_hit_no_cache_e_invalidacao_etl() -> None:
    # Garante cache limpo antes de medir o ciclo completo
    invalidate_redis_cache()

    url = f"{API_PUBLIC_URL}/api/ativo/PETR4/resumo"
    r1 = httpx.get(url, timeout=15.0)
    assert r1.status_code == 200
    assert r1.headers.get("X-Cache") == "MISS"

    r2 = httpx.get(url, timeout=15.0)
    assert r2.status_code == 200
    assert r2.headers.get("X-Cache") == "HIT"
    assert r2.json() == r1.json()

    r3 = httpx.get(f"{url}?no_cache=true", timeout=15.0)
    assert r3.status_code == 200
    assert r3.headers.get("X-Cache") == "MISS"

    # Invalidação pós-ETL (`ativo:*`) força novo MISS
    removed = invalidate_redis_cache()
    assert removed >= 1

    r4 = httpx.get(url, timeout=15.0)
    assert r4.status_code == 200
    assert r4.headers.get("X-Cache") == "MISS"


def test_integracao_wege3_gabarito_contabil_e_bancos() -> None:
    r = httpx.get(f"{API_PUBLIC_URL}/api/ativo/WEGE3/serie-trimestral?no_cache=true", timeout=15.0)
    assert r.status_code == 200
    data = r.json()
    assert data["totalPeriodos"] == 8
    by_p = {item["periodoReferencia"]: item for item in data["serie"]}
    t3 = by_p["2025-Q3"]
    assert t3["dividaBruta"] == 3850855000.0
    assert t3["patrimonioLiquido"] == 23416569000.0
    assert t3["receita"] == 10271522000.0
    assert t3["lucroLiquido"] == 1744754000.0

    # Valida parsing RDF do JSON-LD retornado ao vivo
    g = Graph()
    g.parse(data=r.text, format="json-ld")
    assert len(g) >= 20

    # Valida hierarquia Q3 ao vivo (5 subcontas sob 2.01.04)
    rh = httpx.get(
        f"{API_PUBLIC_URL}/api/ativo/WEGE3/hierarquia?periodo=2025-Q3&codigo_raiz=2.01.04&no_cache=true",
        timeout=15.0,
    )
    assert rh.status_code == 200
    assert rh.json()["totalSubcontas"] == 5

    # Banco (ITUB4): dívida bruta N/A
    rb = httpx.get(f"{API_PUBLIC_URL}/api/ativo/ITUB4/resumo?no_cache=true", timeout=15.0)
    assert rb.status_code == 200
    assert rb.json()["indicadores"]["dividaBruta"] is None
    assert rb.json()["indicadores"]["dividaBrutaAplicavel"] is False


def test_integracao_cool_uris_303_e_turtle_valido() -> None:
    r303 = httpx.get(
        f"{API_PUBLIC_URL}/id/empresa/PETR4",
        headers={"Accept": "text/turtle"},
        follow_redirects=False,
        timeout=10.0,
    )
    assert r303.status_code == 303
    assert r303.headers["location"] == "/data/empresa/PETR4.ttl"
    assert "Accept" in {v.strip() for v in r303.headers["vary"].split(",")}

    r_ttl = httpx.get(
        f"{API_PUBLIC_URL}/id/empresa/PETR4",
        headers={"Accept": "text/turtle"},
        follow_redirects=True,
        timeout=15.0,
    )
    assert r_ttl.status_code == 200
    assert "text/turtle" in r_ttl.headers["content-type"]

    g = Graph()
    g.parse(data=r_ttl.text, format="turtle")
    assert len(g) >= 25
    assert (URIRef("http://tcc.br/id/empresa/PETR4"), RDF.type, FIBO_CB.StockCorporation) in g

    # JSON-LD via Cool URI
    r_jld = httpx.get(
        f"{API_PUBLIC_URL}/id/empresa/PETR4",
        headers={"Accept": "application/ld+json"},
        follow_redirects=True,
        timeout=15.0,
    )
    assert r_jld.status_code == 200
    assert "application/ld+json" in r_jld.headers["content-type"]
    g_jld = Graph()
    g_jld.parse(data=r_jld.text, format="json-ld")
    assert len(g_jld) >= 15
