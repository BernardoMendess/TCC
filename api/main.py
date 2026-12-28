"""Aplicação FastAPI — Módulo 2 (API REST/JSON-LD, Cache Redis e Cool URIs 303).

Critério de Aceite CA3:
- Rotas REST/JSON-LD com `@context` válido e parâmetros validados por lista branca (D9).
- Cache-aside no Redis com chaves determinísticas `ativo:*`, TTLs 300s (local) / 3600s
  (federado Q4), cabeçalho auditável `X-Cache: HIT|MISS` e bypass `?no_cache=true`.
- Cool URIs: `GET /id/empresa/{ticker}` -> `303 See Other` + `Location` + `Vary: Accept`
  para `/data/empresa/{ticker}.ttl` (`CONSTRUCT`), `.jsonld` ou página web `/ativo/{ticker}`.
- CORS configurado expondo `X-Cache` para instrumentação da Tela 1 (Bloco 5).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.cache import (
    RedisCache,
    key_data_rdf,
    key_enriquecimento,
    key_hierarquia,
    key_noticias,
    key_resumo,
    key_serie_trimestral,
)
from api.cool_uris import resolve_cool_uri_location
from api.jsonld import (
    build_ativos_jsonld,
    build_context_document,
    build_empresa_data_jsonld,
    build_enriquecimento_jsonld,
    build_hierarquia_jsonld,
    build_noticias_jsonld,
    build_resumo_jsonld,
    build_serie_trimestral_jsonld,
)
from api.schemas import DependencyHealth, HealthResponse
from api.settings import Settings, get_settings
from api.sparql import FederatedUpstreamError, FusekiClient, FusekiUnavailableError
from etl.config import COMPANIES_BY_TICKER, CompanyConfig, PERIODS
from queries.templates import validate_codigo_conta, validate_conceitos, validate_periodos

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("api.main")

JSONLD_MEDIA_TYPE = "application/ld+json; charset=utf-8"
TURTLE_MEDIA_TYPE = "text/turtle; charset=utf-8"


def _jsonld_response(
    payload: Dict[str, Any],
    *,
    cache_status: Optional[str] = None,
    query_time_ms: Optional[float] = None,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Response:
    headers: Dict[str, str] = {}
    if cache_status is not None:
        headers["X-Cache"] = cache_status
    if query_time_ms is not None:
        headers["X-Query-Time-Ms"] = f"{query_time_ms:.2f}"
    if extra_headers:
        headers.update(extra_headers)
    body = json.dumps(payload, ensure_ascii=False)
    return Response(content=body, media_type=JSONLD_MEDIA_TYPE, headers=headers)


def _require_company(ticker: str) -> CompanyConfig:
    canonical = ticker.strip().upper()
    company = COMPANIES_BY_TICKER.get(canonical)
    if company is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Ativo '{ticker}' não encontrado no recorte do TCC. "
                f"Tickers disponíveis: {', '.join(sorted(COMPANIES_BY_TICKER.keys()))}."
            ),
        )
    return company


def _validate_optional_periodo(periodo: Optional[str]) -> Optional[str]:
    if periodo is None or not periodo.strip():
        return None
    try:
        return validate_periodos([periodo])[0]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _validate_optional_conceito(conceito: Optional[str]) -> Optional[str]:
    if conceito is None or not conceito.strip():
        return None
    try:
        return validate_conceitos([conceito])[0]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _validate_codigo_raiz(codigo_raiz: str) -> str:
    try:
        return validate_codigo_conta(codigo_raiz)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def create_app(
    *,
    settings: Optional[Settings] = None,
    fuseki_client: Optional[FusekiClient] = None,
    cache_client: Optional[RedisCache] = None,
) -> FastAPI:
    """Fábrica da aplicação FastAPI (facilita injeção de dependências em testes)."""
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        fuseki = fuseki_client or FusekiClient(cfg)
        cache = cache_client or RedisCache(cfg)
        application.state.settings = cfg
        application.state.fuseki = fuseki
        application.state.cache = cache

        if fuseki_client is None:
            await fuseki.start()
        if cache_client is None:
            await cache.start()
        try:
            yield
        finally:
            if fuseki_client is None:
                await fuseki.close()
            if cache_client is None:
                await cache.close()

    application = FastAPI(
        title=cfg.app_title,
        version=cfg.app_version,
        description=(
            "API REST/JSON-LD sobre Apache Jena Fuseki (TDB2 + OWLMicroFBRuleReasoner), "
            "com cache-aside Redis (`X-Cache: HIT/MISS`) e Cool URIs (`303 See Other`)."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["Accept", "Content-Type"],
        expose_headers=["X-Cache", "X-Query-Time-Ms", "Vary", "Location"],
    )

    def get_fuseki(request: Request) -> FusekiClient:
        return request.app.state.fuseki

    def get_cache(request: Request) -> RedisCache:
        return request.app.state.cache

    def get_app_settings(request: Request) -> Settings:
        return request.app.state.settings

    # --------------------------------------------------------------------------
    # Infraestrutura e metadados semânticos
    # --------------------------------------------------------------------------
    @application.get("/health", response_model=HealthResponse, tags=["Infraestrutura"])
    async def health(
        fuseki: FusekiClient = Depends(get_fuseki),
        cache: RedisCache = Depends(get_cache),
        app_cfg: Settings = Depends(get_app_settings),
    ) -> JSONResponse:
        fuseki_ok, redis_ok = await asyncio.gather(fuseki.ping(), cache.ping())
        overall = "ok" if (fuseki_ok and redis_ok) else ("degraded" if fuseki_ok else "unavailable")
        body = HealthResponse(
            status=overall,
            service="tcc-api",
            version=app_cfg.app_version,
            dependencies={
                "fuseki": DependencyHealth(
                    status="ok" if fuseki_ok else "down",
                    url=app_cfg.fuseki_inf_sparql_url,
                ),
                "redis": DependencyHealth(status="ok" if redis_ok else "down"),
            },
        )
        return JSONResponse(
            content=body.model_dump(),
            status_code=200 if fuseki_ok else 503,
        )

    @application.get("/context.jsonld", tags=["Linked Data"])
    async def get_jsonld_context() -> Response:
        return _jsonld_response(build_context_document())

    # --------------------------------------------------------------------------
    # Rotas REST / JSON-LD (Modo A — Dashboard + Benchmark)
    # --------------------------------------------------------------------------
    @application.get("/api/ativos", tags=["Ativos (Modo A)"])
    async def listar_ativos(app_cfg: Settings = Depends(get_app_settings)) -> Response:
        return _jsonld_response(build_ativos_jsonld(iri_base=app_cfg.normalized_iri_base))

    @application.get("/api/ativo/{ticker}/resumo", tags=["Ativos (Modo A)"])
    async def ativo_resumo(
        ticker: str,
        periodo: Optional[str] = Query(
            default=None,
            description="Trimestre fiscal (ex.: 2025-Q4). Padrão: trimestre mais recente (2025-Q4).",
        ),
        no_cache: bool = Query(default=False, description="Ignora o cache Redis e força execução no Fuseki."),
        fuseki: FusekiClient = Depends(get_fuseki),
        cache: RedisCache = Depends(get_cache),
        app_cfg: Settings = Depends(get_app_settings),
    ) -> Response:
        company = _require_company(ticker)
        effective_periodo = _validate_optional_periodo(periodo) or PERIODS[-1]
        cache_key = key_resumo(company.ticker, effective_periodo)

        t0 = time.perf_counter()
        if not no_cache:
            cached = await cache.get_json(cache_key)
            if cached is not None:
                return _jsonld_response(
                    cached,
                    cache_status="HIT",
                    query_time_ms=(time.perf_counter() - t0) * 1000.0,
                )

        try:
            q1_res, q2_res = await asyncio.gather(
                fuseki.select_template(
                    "q1_divida_bruta_inferida",
                    empresas=[company.ticker],
                    periodos=[effective_periodo],
                ),
                fuseki.select_template(
                    "q2_balanco_noticias",
                    empresas=[company.ticker],
                    periodos=[effective_periodo],
                ),
            )
        except FusekiUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        payload = build_resumo_jsonld(
            company,
            q1_res.rows,
            q2_res.rows,
            periodo=effective_periodo,
            iri_base=app_cfg.normalized_iri_base,
        )
        if not no_cache:
            await cache.set_json(cache_key, payload, app_cfg.cache_ttl_local_s)

        return _jsonld_response(
            payload,
            cache_status="MISS",
            query_time_ms=(time.perf_counter() - t0) * 1000.0,
        )

    @application.get("/api/ativo/{ticker}/serie-trimestral", tags=["Ativos (Modo A)"])
    async def ativo_serie_trimestral(
        ticker: str,
        no_cache: bool = Query(default=False, description="Ignora o cache Redis e força execução no Fuseki."),
        fuseki: FusekiClient = Depends(get_fuseki),
        cache: RedisCache = Depends(get_cache),
        app_cfg: Settings = Depends(get_app_settings),
    ) -> Response:
        company = _require_company(ticker)
        cache_key = key_serie_trimestral(company.ticker)

        t0 = time.perf_counter()
        if not no_cache:
            cached = await cache.get_json(cache_key)
            if cached is not None:
                return _jsonld_response(
                    cached,
                    cache_status="HIT",
                    query_time_ms=(time.perf_counter() - t0) * 1000.0,
                )

        try:
            q1_res = await fuseki.select_template(
                "q1_divida_bruta_inferida",
                empresas=[company.ticker],
            )
        except FusekiUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        payload = build_serie_trimestral_jsonld(
            company,
            q1_res.rows,
            iri_base=app_cfg.normalized_iri_base,
        )
        if not no_cache:
            await cache.set_json(cache_key, payload, app_cfg.cache_ttl_local_s)

        return _jsonld_response(
            payload,
            cache_status="MISS",
            query_time_ms=(time.perf_counter() - t0) * 1000.0,
        )

    @application.get("/api/ativo/{ticker}/noticias", tags=["Ativos (Modo A)"])
    async def ativo_noticias(
        ticker: str,
        conceito: Optional[str] = Query(
            default=None,
            description="Filtro opcional de conceito financeiro (Divida, Lucro, Receita, Patrimonio).",
        ),
        periodo: Optional[str] = Query(
            default=None,
            description="Sobrescrita opcional do período-âncora (padrão dinâmico: 2025-Q4).",
        ),
        no_cache: bool = Query(default=False, description="Ignora o cache Redis e força execução no Fuseki."),
        fuseki: FusekiClient = Depends(get_fuseki),
        cache: RedisCache = Depends(get_cache),
        app_cfg: Settings = Depends(get_app_settings),
    ) -> Response:
        company = _require_company(ticker)
        canonical_conceito = _validate_optional_conceito(conceito)
        canonical_periodo = _validate_optional_periodo(periodo)
        cache_key = key_noticias(company.ticker, canonical_conceito, canonical_periodo)

        t0 = time.perf_counter()
        if not no_cache:
            cached = await cache.get_json(cache_key)
            if cached is not None:
                return _jsonld_response(
                    cached,
                    cache_status="HIT",
                    query_time_ms=(time.perf_counter() - t0) * 1000.0,
                )

        try:
            q2_res = await fuseki.select_template(
                "q2_balanco_noticias",
                empresas=[company.ticker],
                conceitos=[canonical_conceito] if canonical_conceito else None,
                periodos=[canonical_periodo] if canonical_periodo else None,
            )
        except FusekiUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        payload = build_noticias_jsonld(
            company,
            q2_res.rows,
            conceito=canonical_conceito,
            periodo=canonical_periodo,
            iri_base=app_cfg.normalized_iri_base,
        )
        if not no_cache:
            await cache.set_json(cache_key, payload, app_cfg.cache_ttl_local_s)

        return _jsonld_response(
            payload,
            cache_status="MISS",
            query_time_ms=(time.perf_counter() - t0) * 1000.0,
        )

    @application.get("/api/ativo/{ticker}/hierarquia", tags=["Ativos (Modo A)"])
    async def ativo_hierarquia(
        ticker: str,
        periodo: str = Query(default="2025-Q3", description="Trimestre fiscal (ex.: 2025-Q3)."),
        codigo_raiz: str = Query(default="2.01.04", description="Código hierárquico CVM da conta raiz."),
        no_cache: bool = Query(default=False, description="Ignora o cache Redis e força execução no Fuseki."),
        fuseki: FusekiClient = Depends(get_fuseki),
        cache: RedisCache = Depends(get_cache),
        app_cfg: Settings = Depends(get_app_settings),
    ) -> Response:
        company = _require_company(ticker)
        canonical_periodo = _validate_optional_periodo(periodo) or "2025-Q3"
        canonical_codigo = _validate_codigo_raiz(codigo_raiz)
        cache_key = key_hierarquia(company.ticker, canonical_periodo, canonical_codigo)

        t0 = time.perf_counter()
        if not no_cache:
            cached = await cache.get_json(cache_key)
            if cached is not None:
                return _jsonld_response(
                    cached,
                    cache_status="HIT",
                    query_time_ms=(time.perf_counter() - t0) * 1000.0,
                )

        try:
            q3_res = await fuseki.select_template(
                "q3_hierarquia_paths",
                empresas=[company.ticker],
                periodos=[canonical_periodo],
                codigo_raiz=canonical_codigo,
            )
        except FusekiUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        payload = build_hierarquia_jsonld(
            company,
            q3_res.rows,
            periodo=canonical_periodo,
            codigo_raiz=canonical_codigo,
            iri_base=app_cfg.normalized_iri_base,
        )
        if not no_cache:
            await cache.set_json(cache_key, payload, app_cfg.cache_ttl_local_s)

        return _jsonld_response(
            payload,
            cache_status="MISS",
            query_time_ms=(time.perf_counter() - t0) * 1000.0,
        )

    @application.get("/api/ativo/{ticker}/enriquecimento", tags=["Ativos (Modo A)"])
    async def ativo_enriquecimento(
        ticker: str,
        no_cache: bool = Query(default=False, description="Ignora o cache Redis e consulta WDQS via Fuseki."),
        fuseki: FusekiClient = Depends(get_fuseki),
        cache: RedisCache = Depends(get_cache),
        app_cfg: Settings = Depends(get_app_settings),
    ) -> Response:
        company = _require_company(ticker)
        cache_key = key_enriquecimento(company.ticker)

        t0 = time.perf_counter()
        if not no_cache:
            cached = await cache.get_json(cache_key)
            if cached is not None:
                return _jsonld_response(
                    cached,
                    cache_status="HIT",
                    query_time_ms=(time.perf_counter() - t0) * 1000.0,
                )

        try:
            q4_res = await fuseki.select_template(
                "q4_federada_wikidata",
                empresas=[company.ticker],
                federated=True,
            )
            payload = build_enriquecimento_jsonld(
                company,
                q4_res.rows,
                disponivel=True,
                aviso=None,
                iri_base=app_cfg.normalized_iri_base,
            )
            if not no_cache:
                await cache.set_json(cache_key, payload, app_cfg.cache_ttl_federated_s)
        except FederatedUpstreamError as exc:
            # Resiliência (Fase 4 §4.8 / Ameaça A5): WDQS lento ou em 429 não derruba a API
            # e o payload degradado NÃO é gravado em cache para evitar servir falha por 3600s.
            logger.warning("Federação Wikidata degradada para %s: %s", company.ticker, exc)
            payload = build_enriquecimento_jsonld(
                company,
                [],
                disponivel=False,
                aviso=f"Enriquecimento externo (Wikidata) temporariamente indisponível: {exc}",
                iri_base=app_cfg.normalized_iri_base,
            )

        return _jsonld_response(
            payload,
            cache_status="MISS",
            query_time_ms=(time.perf_counter() - t0) * 1000.0,
        )

    # --------------------------------------------------------------------------
    # Cool URIs (W3C HTTP 303 See Other + Content Negotiation + CONSTRUCT)
    # --------------------------------------------------------------------------
    @application.get(
        "/id/empresa/{ticker}",
        status_code=303,
        tags=["Linked Data"],
        summary="Cool URI do recurso não-informação (HTTP 303 + Vary: Accept)",
    )
    async def cool_uri_empresa(
        ticker: str,
        request: Request,
        app_cfg: Settings = Depends(get_app_settings),
    ) -> Response:
        company = _require_company(ticker)
        location, _ = resolve_cool_uri_location(
            company.ticker,
            request.headers.get("accept"),
            frontend_public_url=app_cfg.frontend_public_url,
        )
        return Response(
            status_code=303,
            headers={
                "Location": location,
                "Vary": "Accept",
            },
        )

    @application.get("/data/empresa/{ticker}.ttl", tags=["Linked Data"])
    async def data_empresa_turtle(
        ticker: str,
        no_cache: bool = Query(default=False, description="Ignora o cache Redis e executa CONSTRUCT no Fuseki."),
        fuseki: FusekiClient = Depends(get_fuseki),
        cache: RedisCache = Depends(get_cache),
        app_cfg: Settings = Depends(get_app_settings),
    ) -> Response:
        company = _require_company(ticker)
        cache_key = key_data_rdf(company.ticker, "ttl")

        t0 = time.perf_counter()
        if not no_cache:
            cached_ttl = await cache.get_text(cache_key)
            if cached_ttl is not None:
                return Response(
                    content=cached_ttl,
                    media_type=TURTLE_MEDIA_TYPE,
                    headers={
                        "X-Cache": "HIT",
                        "X-Query-Time-Ms": f"{(time.perf_counter() - t0) * 1000.0:.2f}",
                        "Vary": "Accept",
                    },
                )

        try:
            ttl_text, _ = await fuseki.construct_company_turtle(company.ticker)
        except FusekiUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        if not no_cache:
            await cache.set_text(cache_key, ttl_text, app_cfg.cache_ttl_local_s)

        return Response(
            content=ttl_text,
            media_type=TURTLE_MEDIA_TYPE,
            headers={
                "X-Cache": "MISS",
                "X-Query-Time-Ms": f"{(time.perf_counter() - t0) * 1000.0:.2f}",
                "Vary": "Accept",
            },
        )

    @application.get("/data/empresa/{ticker}.jsonld", tags=["Linked Data"])
    async def data_empresa_jsonld(
        ticker: str,
        no_cache: bool = Query(default=False, description="Ignora o cache Redis e força execução no Fuseki."),
        fuseki: FusekiClient = Depends(get_fuseki),
        cache: RedisCache = Depends(get_cache),
        app_cfg: Settings = Depends(get_app_settings),
    ) -> Response:
        company = _require_company(ticker)
        latest_periodo = PERIODS[-1]
        cache_key = key_data_rdf(company.ticker, "jsonld")

        t0 = time.perf_counter()
        if not no_cache:
            cached = await cache.get_json(cache_key)
            if cached is not None:
                return _jsonld_response(
                    cached,
                    cache_status="HIT",
                    query_time_ms=(time.perf_counter() - t0) * 1000.0,
                    extra_headers={"Vary": "Accept"},
                )

        try:
            q1_res, q2_res = await asyncio.gather(
                fuseki.select_template(
                    "q1_divida_bruta_inferida",
                    empresas=[company.ticker],
                    periodos=[latest_periodo],
                ),
                fuseki.select_template(
                    "q2_balanco_noticias",
                    empresas=[company.ticker],
                    periodos=[latest_periodo],
                ),
            )
        except FusekiUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        payload = build_empresa_data_jsonld(
            company,
            q1_res.rows,
            q2_res.rows,
            periodo=latest_periodo,
            iri_base=app_cfg.normalized_iri_base,
        )
        if not no_cache:
            await cache.set_json(cache_key, payload, app_cfg.cache_ttl_local_s)

        return _jsonld_response(
            payload,
            cache_status="MISS",
            query_time_ms=(time.perf_counter() - t0) * 1000.0,
            extra_headers={"Vary": "Accept"},
        )

    return application


app = create_app()
