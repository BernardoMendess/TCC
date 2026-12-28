"""Testes unitários e de contrato da API FastAPI (100% offline, sem Docker).

Cobertura:
- `/health` (saudável, Redis degradado, Fuseki 503) e `/context.jsonld`.
- Contrato JSON-LD 1.1 + validação RDF real via `rdflib.Graph().parse(format="json-ld")`.
- Ciclo de cache Redis: MISS -> HIT -> `?no_cache=true` (MISS) -> invalidação -> MISS.
- Chaves determinísticas `ativo:*` e TTLs (300s local / 3600s federado).
- Degradação graciosa da Q4 (falha WDQS devolve 200 com aviso e NÃO grava no cache).
- Cool URIs (`303 See Other` + `Location` + `Vary: Accept`) com negociação RFC 9110.
- Representações `/data/empresa/{ticker}.ttl` (Turtle válido) e `.jsonld`.
- Validação de entrada, bloqueio de injeção SPARQL (404/422), Fuseki 503 e CORS (`X-Cache`).
"""

from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient
from rdflib import Graph, Namespace, RDF, URIRef

from api.cache import (
    key_data_rdf,
    key_enriquecimento,
    key_hierarquia,
    key_noticias,
    key_resumo,
    key_serie_trimestral,
)
from api.main import create_app
from api.settings import Settings
from api.tests.conftest import FakeFusekiClient, FakeRedisCache

FIBO_CB = Namespace("https://spec.edmcouncil.org/fibo/ontology/BE/LegalEntities/CorporateBodies/")
SCHEMA = Namespace("https://schema.org/")
TCC = Namespace("http://tcc.br/onto#")


def _make_client(
    settings: Settings,
    *,
    fuseki: FakeFusekiClient | None = None,
    cache: FakeRedisCache | None = None,
) -> tuple[TestClient, FakeFusekiClient, FakeRedisCache]:
    f = fuseki or FakeFusekiClient()
    c = cache or FakeRedisCache()
    app = create_app(settings=settings, fuseki_client=f, cache_client=c)
    return TestClient(app), f, c


def _assert_valid_jsonld(raw_text: str, *, min_triples: int = 3) -> Graph:
    g = Graph()
    g.parse(data=raw_text, format="json-ld")
    assert len(g) >= min_triples, f"JSON-LD gerou apenas {len(g)} triplas."
    return g


# ------------------------------------------------------------------------------
# 1. Infraestrutura, /health e /context.jsonld
# ------------------------------------------------------------------------------
def test_health_saudavel_degradado_e_indisponivel(test_settings: Settings) -> None:
    client, _, _ = _make_client(test_settings)
    with client:
        resp = client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["dependencies"]["fuseki"]["status"] == "ok"
        assert body["dependencies"]["redis"]["status"] == "ok"

    client_deg, _, _ = _make_client(test_settings, cache=FakeRedisCache(healthy=False))
    with client_deg:
        resp = client_deg.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "degraded"
        assert resp.json()["dependencies"]["redis"]["status"] == "down"

    client_down, _, _ = _make_client(test_settings, fuseki=FakeFusekiClient(healthy=False))
    with client_down:
        resp = client_down.get("/health")
        assert resp.status_code == 503
        assert resp.json()["status"] == "unavailable"


def test_context_jsonld_e_catalogo_ativos(test_settings: Settings) -> None:
    client, _, _ = _make_client(test_settings)
    with client:
        ctx_resp = client.get("/context.jsonld")
        assert ctx_resp.status_code == 200
        assert "application/ld+json" in ctx_resp.headers["content-type"]
        ctx = ctx_resp.json()["@context"]
        assert ctx["tcc"] == "http://tcc.br/onto#"
        assert ctx["schema"] == "https://schema.org/"
        assert ctx["wd"] == "http://www.wikidata.org/entity/"

        ativos_resp = client.get("/api/ativos")
        assert ativos_resp.status_code == 200
        assert "application/ld+json" in ativos_resp.headers["content-type"]
        body = ativos_resp.json()
        assert len(body["empresas"]) == 5
        g = _assert_valid_jsonld(ativos_resp.text, min_triples=20)
        assert (URIRef("http://tcc.br/id/empresa/PETR4"), RDF.type, FIBO_CB.StockCorporation) in g


# ------------------------------------------------------------------------------
# 2. Rotas REST/JSON-LD + Ciclo de Cache (MISS -> HIT -> no_cache -> invalidação)
# ------------------------------------------------------------------------------
def test_resumo_industrial_banco_e_ciclo_cache_completo(test_settings: Settings) -> None:
    client, fuseki, cache = _make_client(test_settings)
    with client:
        # 1ª chamada -> MISS (executa Q1 + Q2 no Fuseki e grava com TTL 300s)
        r1 = client.get("/api/ativo/wege3/resumo?periodo=2025-Q3")
        assert r1.status_code == 200
        assert "application/ld+json" in r1.headers["content-type"]
        assert r1.headers["X-Cache"] == "MISS"
        assert "X-Query-Time-Ms" in r1.headers
        assert len(fuseki.calls) == 2

        data = r1.json()
        assert data["ticker"] == "WEGE3"
        assert data["indicadores"]["dividaBruta"] == 3850855000.0
        assert data["indicadores"]["dividaBrutaAplicavel"] is True
        assert data["resumoSentimento"]["Positivo"] == 2
        assert "Divida" in data["noticiasPorConceito"]
        g = _assert_valid_jsonld(r1.text, min_triples=15)
        assert (URIRef("http://tcc.br/id/empresa/WEGE3"), RDF.type, FIBO_CB.StockCorporation) in g

        # Confirma chave determinística e TTL 300s
        expected_key = key_resumo("WEGE3", "2025-Q3")
        assert expected_key == "ativo:WEGE3:resumo:2025-Q3"
        assert cache.store[expected_key][1] == 300

        # 2ª chamada -> HIT (0 novas chamadas ao Fuseki)
        r2 = client.get("/api/ativo/WEGE3/resumo?periodo=2025-Q3")
        assert r2.status_code == 200
        assert r2.headers["X-Cache"] == "HIT"
        assert len(fuseki.calls) == 2
        assert r2.json() == data

        # 3ª chamada com ?no_cache=true -> força MISS sem sobrescrever cache
        r3 = client.get("/api/ativo/WEGE3/resumo?periodo=2025-Q3&no_cache=true")
        assert r3.status_code == 200
        assert r3.headers["X-Cache"] == "MISS"
        assert len(fuseki.calls) == 4

        # Invalidação pós-ETL (`ativo:*`) faz próxima chamada voltar a MISS
        removed = asyncio.run(cache.invalidate_prefix("ativo:*"))
        assert removed == 1
        r4 = client.get("/api/ativo/WEGE3/resumo?periodo=2025-Q3")
        assert r4.status_code == 200
        assert r4.headers["X-Cache"] == "MISS"
        assert len(fuseki.calls) == 6

        # Banco (ITUB4): dívida bruta explicitamente null / N/A
        rb = client.get("/api/ativo/ITUB4/resumo")
        assert rb.status_code == 200
        bdata = rb.json()
        assert bdata["indicadores"]["dividaBruta"] is None
        assert bdata["indicadores"]["dividaBrutaAplicavel"] is False
        assert "instituição financeira" in bdata["indicadores"]["observacaoDivida"]
        _assert_valid_jsonld(rb.text, min_triples=12)


def test_serie_trimestral_noticias_e_hierarquia_jsonld_e_cache(test_settings: Settings) -> None:
    client, fuseki, cache = _make_client(test_settings)
    with client:
        # Série trimestral (Q1 × 8 trimestres)
        rs1 = client.get("/api/ativo/PETR4/serie-trimestral")
        assert rs1.status_code == 200
        assert rs1.headers["X-Cache"] == "MISS"
        assert rs1.json()["totalPeriodos"] == 8
        _assert_valid_jsonld(rs1.text, min_triples=20)
        assert key_serie_trimestral("PETR4") in cache.store

        rs2 = client.get("/api/ativo/PETR4/serie-trimestral")
        assert rs2.headers["X-Cache"] == "HIT"

        # Notícias (Q2 com filtro de conceito e período)
        rn1 = client.get("/api/ativo/WEGE3/noticias?conceito=Divida&periodo=2025-Q3")
        assert rn1.status_code == 200
        assert rn1.headers["X-Cache"] == "MISS"
        ndata = rn1.json()
        assert ndata["totalRegistros"] == 1
        assert ndata["noticias"][0]["conceitoCodigo"] == "Divida"
        assert ndata["periodoAncora"] == "2025-Q3"
        _assert_valid_jsonld(rn1.text, min_triples=8)
        assert key_noticias("WEGE3", "Divida", "2025-Q3") in cache.store

        rn2 = client.get("/api/ativo/WEGE3/noticias?conceito=Divida&periodo=2025-Q3")
        assert rn2.headers["X-Cache"] == "HIT"

        # Hierarquia (Q3)
        rh1 = client.get("/api/ativo/WEGE3/hierarquia?periodo=2025-Q3&codigo_raiz=2.01.04")
        assert rh1.status_code == 200
        assert rh1.headers["X-Cache"] == "MISS"
        hdata = rh1.json()
        assert hdata["totalSubcontas"] == 2
        assert [c["profundidade"] for c in hdata["contas"]] == [1, 2]
        _assert_valid_jsonld(rh1.text, min_triples=12)
        assert key_hierarquia("WEGE3", "2025-Q3", "2.01.04") in cache.store

        rh2 = client.get("/api/ativo/WEGE3/hierarquia?periodo=2025-Q3&codigo_raiz=2.01.04")
        assert rh2.headers["X-Cache"] == "HIT"
        assert len(fuseki.calls) == 3


def test_enriquecimento_q4_ttl_3600_e_degradacao_graciosa_sem_cachear_erro(test_settings: Settings) -> None:
    # Caso 1: sucesso -> grava no cache com TTL 3600s
    client_ok, _, cache_ok = _make_client(test_settings)
    with client_ok:
        r1 = client_ok.get("/api/ativo/PETR4/enriquecimento")
        assert r1.status_code == 200
        assert r1.headers["X-Cache"] == "MISS"
        body = r1.json()
        assert body["enriquecimentoDisponivel"] is True
        assert body["sedes"] == ["Rio de Janeiro"]
        assert body["ceos"] == []
        _assert_valid_jsonld(r1.text, min_triples=5)
        assert cache_ok.store[key_enriquecimento("PETR4")][1] == 3600

        r2 = client_ok.get("/api/ativo/PETR4/enriquecimento")
        assert r2.headers["X-Cache"] == "HIT"

    # Caso 2: WDQS retorna 429/timeout -> 200 degradado, aviso claro e NÃO grava no cache!
    client_err, _, cache_err = _make_client(
        test_settings,
        fuseki=FakeFusekiClient(fail_federated=True),
    )
    with client_err:
        rd = client_err.get("/api/ativo/PETR4/enriquecimento")
        assert rd.status_code == 200
        assert rd.headers["X-Cache"] == "MISS"
        dbody = rd.json()
        assert dbody["enriquecimentoDisponivel"] is False
        assert dbody["sedes"] == []
        assert "429" in (dbody["aviso"] or "")
        assert dbody["sameAs"] == "http://www.wikidata.org/entity/Q210047"
        assert key_enriquecimento("PETR4") not in cache_err.store


# ------------------------------------------------------------------------------
# 3. Cool URIs (HTTP 303 + Vary: Accept + CONSTRUCT Turtle / JSON-LD)
# ------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "accept_header,expected_location",
    [
        ("text/turtle", "/data/empresa/PETR4.ttl"),
        ("application/x-turtle", "/data/empresa/PETR4.ttl"),
        ("application/ld+json", "/data/empresa/PETR4.jsonld"),
        ("application/json", "/data/empresa/PETR4.jsonld"),
        ("text/html", "http://localhost:3000/ativo/PETR4"),
        (
            "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "http://localhost:3000/ativo/PETR4",
        ),
        ("text/turtle;q=0.4, application/ld+json;q=0.9", "/data/empresa/PETR4.jsonld"),
        ("text/turtle;q=0, application/ld+json;q=0.7", "/data/empresa/PETR4.jsonld"),
        ("*/*", "http://localhost:3000/ativo/PETR4"),
        (None, "http://localhost:3000/ativo/PETR4"),
    ],
)
def test_cool_uri_303_negociacao_conteudo(
    test_settings: Settings,
    accept_header: str | None,
    expected_location: str,
) -> None:
    client, _, _ = _make_client(test_settings)
    headers = {"Accept": accept_header} if accept_header is not None else {}
    with client:
        resp = client.get("/id/empresa/petr4", headers=headers, follow_redirects=False)
        assert resp.status_code == 303
        assert resp.headers["location"] == expected_location
        vary_tokens = {v.strip() for v in resp.headers["vary"].split(",")}
        assert "Accept" in vary_tokens


def test_cool_uri_follow_redirect_turtle_e_jsonld_validos(test_settings: Settings) -> None:
    client, _, cache = _make_client(test_settings)
    with client:
        # Redirect seguido para Turtle
        resp_ttl = client.get(
            "/id/empresa/PETR4",
            headers={"Accept": "text/turtle"},
            follow_redirects=True,
        )
        assert resp_ttl.status_code == 200
        assert "text/turtle" in resp_ttl.headers["content-type"]
        assert resp_ttl.headers["X-Cache"] == "MISS"
        assert "Accept" in {v.strip() for v in resp_ttl.headers["vary"].split(",")}

        g = Graph()
        g.parse(data=resp_ttl.text, format="turtle")
        assert (URIRef("http://tcc.br/id/empresa/PETR4"), RDF.type, FIBO_CB.StockCorporation) in g
        assert key_data_rdf("PETR4", "ttl") in cache.store

        # 2ª requisição ao .ttl -> HIT
        resp_ttl_2 = client.get("/data/empresa/PETR4.ttl")
        assert resp_ttl_2.headers["X-Cache"] == "HIT"

        # Redirect seguido para JSON-LD
        resp_jld = client.get(
            "/id/empresa/PETR4",
            headers={"Accept": "application/ld+json"},
            follow_redirects=True,
        )
        assert resp_jld.status_code == 200
        assert "application/ld+json" in resp_jld.headers["content-type"]
        assert "Accept" in {v.strip() for v in resp_jld.headers["vary"].split(",")}
        _assert_valid_jsonld(resp_jld.text, min_triples=12)
        assert key_data_rdf("PETR4", "jsonld") in cache.store


# ------------------------------------------------------------------------------
# 4. Tratamento de erros, segurança (anti-injeção) e CORS (`X-Cache` exposto)
# ------------------------------------------------------------------------------
def test_erros_404_422_injecao_sparql_e_fuseki_503(test_settings: Settings) -> None:
    client, fuseki, _ = _make_client(test_settings)
    with client:
        # Ticker inexistente e tentativa de injeção no path -> 404 (nunca chega ao Fuseki)
        assert client.get("/api/ativo/XXXX9/resumo").status_code == 404
        assert client.get("/id/empresa/XXXX9", follow_redirects=False).status_code == 404
        assert client.get("/api/ativo/PETR4} UNION {?s ?p ?o/resumo").status_code == 404
        assert len(fuseki.calls) == 0

        # Parâmetros inválidos / tentativas de injeção -> 422
        assert client.get('/api/ativo/PETR4/resumo?periodo=2025-Q3" ; DROP ALL').status_code == 422
        assert client.get("/api/ativo/PETR4/noticias?conceito=Divida } #").status_code == 422
        assert client.get('/api/ativo/PETR4/hierarquia?codigo_raiz=2.01" } UNION {').status_code == 422
        assert len(fuseki.calls) == 0

    # Fuseki indisponível -> 503 claro
    client_503, _, _ = _make_client(test_settings, fuseki=FakeFusekiClient(fail_local=True))
    with client_503:
        r503 = client_503.get("/api/ativo/PETR4/resumo")
        assert r503.status_code == 503
        assert "Fuseki" in r503.json()["detail"]
        assert client_503.get("/data/empresa/PETR4.ttl").status_code == 503


def test_cors_expoe_x_cache_para_frontend_bloco_5(test_settings: Settings) -> None:
    client, _, _ = _make_client(test_settings)
    with client:
        resp = client.get(
            "/api/ativo/PETR4/resumo",
            headers={"Origin": "http://localhost:3000"},
        )
        assert resp.status_code == 200
        assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"
        exposed = resp.headers.get("access-control-expose-headers", "")
        assert "X-Cache" in exposed
        assert "X-Query-Time-Ms" in exposed


def test_construct_empresa_rq_sintaxe_prefixos_e_execucao_dados_reais() -> None:
    """Valida `api/queries/construct_empresa.rq` contra o grafo real em `out/` (offline)."""
    import re
    from rdflib.plugins.sparql import prepareQuery
    from api.sparql import resolve_template_path
    from etl.config import ONTO_DIR, OUT_DIR, bind_prefixes
    from queries.templates import render_query_template

    qpath = resolve_template_path("construct_empresa")
    raw_text = qpath.read_text(encoding="utf-8")
    assert prepareQuery(raw_text) is not None
    assert "http://schema.org/" not in raw_text
    assert "https://www.wikidata.org/entity/" not in raw_text
    assert "FND/Accounting/AccountingEquity/" not in raw_text
    assert not re.search(r"\bGRAPH\b", raw_text, flags=re.IGNORECASE)

    rendered, applied = render_query_template(raw_text, empresas=["WEGE3"])
    assert applied == {"empresas": ["WEGE3"]}
    assert "VALUES ?empresa { emp:WEGE3 }" in rendered

    g = Graph()
    bind_prefixes(g)
    g.parse(str(ONTO_DIR / "ontologia-tcc.ttl"), format="turtle")
    g.parse(str(OUT_DIR / "empresas.ttl"), format="turtle")
    g.parse(str(OUT_DIR / "itr-2025-Q4.ttl"), format="turtle")
    g.parse(str(OUT_DIR / "noticias.ttl"), format="turtle")

    qres = g.query(rendered)
    ttl = qres.serialize(format="turtle")
    ttl_str = ttl.decode("utf-8") if isinstance(ttl, bytes) else str(ttl)

    out_g = Graph()
    out_g.parse(data=ttl_str, format="turtle")
    assert len(out_g) >= 30
    assert (URIRef("http://tcc.br/id/empresa/WEGE3"), RDF.type, FIBO_CB.StockCorporation) in out_g
