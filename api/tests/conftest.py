"""Fixtures compartilhadas para os testes da API FastAPI (Bloco 4)."""

from __future__ import annotations

import fnmatch
import json
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

import httpx
import pytest

from api.settings import Settings
from api.sparql import FederatedUpstreamError, FusekiUnavailableError, SparqlSelectResult
from etl.config import COMPANIES_BY_TICKER, PERIODS
from queries.templates import (
    validate_codigo_conta,
    validate_conceitos,
    validate_periodos,
    validate_tickers,
)

API_PUBLIC_URL = os.getenv("API_PUBLIC_URL", "http://localhost:8000").rstrip("/")


def api_stack_is_available(timeout_s: float = 3.0) -> bool:
    """Verifica se a API containerizada está respondendo HTTP 200 em `/health`."""
    try:
        resp = httpx.get(f"{API_PUBLIC_URL}/health", timeout=timeout_s)
        return resp.status_code == 200
    except httpx.HTTPError:
        return False


class FakeRedisCache:
    """Stub assíncrono em memória compatível com `api.cache.RedisCache`."""

    def __init__(self, *, healthy: bool = True) -> None:
        self.healthy = healthy
        self.store: Dict[str, Tuple[str, int]] = {}
        self.get_calls: List[str] = []
        self.set_calls: List[Tuple[str, int]] = []

    async def start(self) -> None:
        return None

    async def close(self) -> None:
        return None

    async def ping(self) -> bool:
        return self.healthy

    async def get_text(self, key: str) -> Optional[str]:
        self.get_calls.append(key)
        if not self.healthy:
            return None
        entry = self.store.get(key)
        return entry[0] if entry is not None else None

    async def set_text(self, key: str, value: str, ttl_s: int) -> bool:
        if not self.healthy:
            return False
        self.store[key] = (value, ttl_s)
        self.set_calls.append((key, ttl_s))
        return True

    async def get_json(self, key: str) -> Optional[Any]:
        raw = await self.get_text(key)
        return json.loads(raw) if raw is not None else None

    async def set_json(self, key: str, payload: Any, ttl_s: int) -> bool:
        return await self.set_text(key, json.dumps(payload, ensure_ascii=False), ttl_s)

    async def invalidate_prefix(self, pattern: str = "ativo:*") -> int:
        matched = [k for k in list(self.store.keys()) if fnmatch.fnmatch(k, pattern)]
        for k in matched:
            del self.store[k]
        return len(matched)


class FakeFusekiClient:
    """Stub assíncrono em memória compatível com `api.sparql.FusekiClient`."""

    def __init__(
        self,
        *,
        healthy: bool = True,
        fail_local: bool = False,
        fail_federated: bool = False,
    ) -> None:
        self.healthy = healthy
        self.fail_local = fail_local
        self.fail_federated = fail_federated
        self.calls: List[Dict[str, Any]] = []

    async def start(self) -> None:
        return None

    async def close(self) -> None:
        return None

    async def ping(self) -> bool:
        return self.healthy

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
        # Executa as mesmas validações de lista branca da produção
        tickers = validate_tickers(empresas) if empresas is not None else ["WEGE3"]
        pers = validate_periodos(periodos) if periodos is not None else list(PERIODS)
        concs = validate_conceitos(conceitos) if conceitos is not None else None
        code = validate_codigo_conta(codigo_raiz) if codigo_raiz is not None else None

        self.calls.append(
            {
                "stem": stem,
                "endpoint": endpoint,
                "empresas": tickers,
                "periodos": pers,
                "conceitos": concs,
                "codigo_raiz": code,
                "federated": federated,
            }
        )

        if federated and self.fail_federated:
            raise FederatedUpstreamError("HTTP 429 Too Many Requests no WDQS (simulado)")
        if not federated and self.fail_local:
            raise FusekiUnavailableError("Fuseki indisponível (simulado)")

        ticker = tickers[0]
        comp = COMPANIES_BY_TICKER[ticker]
        emp_uri = f"http://tcc.br/id/empresa/{ticker}"

        if stem == "q1_divida_bruta_inferida":
            rows = []
            for p in pers:
                if comp.setor == "banco":
                    rows.append(
                        {
                            "empresa": emp_uri,
                            "periodo": p,
                            "qtdInstrumentosDivida": "0",
                            "dividaBruta": None,
                            "patrimonioLiquido": "224707000000.00",
                            "receita": "95000000000.00",
                            "lucroLiquido": "11600000000.00",
                        }
                    )
                else:
                    rows.append(
                        {
                            "empresa": emp_uri,
                            "periodo": p,
                            "qtdInstrumentosDivida": "2",
                            "dividaBruta": "3850855000.00",
                            "patrimonioLiquido": "23416569000.00",
                            "receita": "10271522000.00",
                            "lucroLiquido": "1744754000.00",
                        }
                    )
            return SparqlSelectResult(
                variables=[
                    "empresa",
                    "periodo",
                    "qtdInstrumentosDivida",
                    "dividaBruta",
                    "patrimonioLiquido",
                    "receita",
                    "lucroLiquido",
                ],
                rows=rows,
                elapsed_ms=4.2,
                endpoint="http://fake-fuseki/financas/sparql",
            )

        if stem == "q2_balanco_noticias":
            ancora = pers[0] if periodos is not None else "2025-Q4"
            all_rows = [
                {
                    "empresa": emp_uri,
                    "conceito": "http://tcc.br/id/conceito/Divida",
                    "rotuloConceito": "Dívida",
                    "periodoAncora": ancora,
                    "valorIndicador": None if comp.setor == "banco" else "3850855000.00",
                    "noticia": f"http://tcc.br/id/noticia/{ticker.lower()}0001",
                    "titulo": f"{comp.nome_curto} reduz endividamento no trimestre",
                    "sentimento": "Positivo",
                    "dataPublicacao": "2026-12-27",
                    "url": "https://news.google.com/rss/articles/exemplo-1",
                },
                {
                    "empresa": emp_uri,
                    "conceito": "http://tcc.br/id/conceito/Lucro",
                    "rotuloConceito": "Lucro",
                    "periodoAncora": ancora,
                    "valorIndicador": "1744754000.00",
                    "noticia": f"http://tcc.br/id/noticia/{ticker.lower()}0002",
                    "titulo": f"{comp.nome_curto} registra avanço do lucro líquido",
                    "sentimento": "Positivo",
                    "dataPublicacao": "2026-12-26",
                    "url": "https://news.google.com/rss/articles/exemplo-2",
                },
            ]
            if concs is not None:
                allowed = {f"http://tcc.br/id/conceito/{c}" for c in concs}
                all_rows = [r for r in all_rows if r["conceito"] in allowed]
            return SparqlSelectResult(
                variables=list(all_rows[0].keys()) if all_rows else [],
                rows=all_rows,
                elapsed_ms=3.1,
                endpoint="http://fake-fuseki/financas/sparql",
            )

        if stem == "q3_hierarquia_paths":
            rows = [
                {
                    "empresa": emp_uri,
                    "periodo": pers[0],
                    "codigoRaiz": code or "2.01.04",
                    "codigoConta": "2.01.04.01",
                    "descricao": "Empréstimos e Financiamentos",
                    "valor": "2824616000.00",
                    "profundidade": "1",
                },
                {
                    "empresa": emp_uri,
                    "periodo": pers[0],
                    "codigoRaiz": code or "2.01.04",
                    "codigoConta": "2.01.04.01.01",
                    "descricao": "Em Moeda Nacional",
                    "valor": "502344000.00",
                    "profundidade": "2",
                },
            ]
            return SparqlSelectResult(
                variables=list(rows[0].keys()),
                rows=rows,
                elapsed_ms=2.5,
                endpoint="http://fake-fuseki/financas/sparql",
            )

        if stem == "q4_federada_wikidata":
            rows = [
                {
                    "empresa": emp_uri,
                    "nomeLocal": comp.nome,
                    "codigoCVM": comp.cd_cvm,
                    "wd": f"http://www.wikidata.org/entity/{comp.wikidata_qid}",
                    "sedes": "Rio de Janeiro" if ticker == "PETR4" else "Jaraguá do Sul",
                    "setores": "indústria do petróleo" if ticker == "PETR4" else "engenharia elétrica",
                    "ceos": "",
                    "subsidiarias": "",
                }
            ]
            return SparqlSelectResult(
                variables=list(rows[0].keys()),
                rows=rows,
                elapsed_ms=210.0,
                endpoint="http://fake-fuseki/financas/sparql",
            )

        raise AssertionError(f"Template inesperado no stub: {stem}")

    async def construct_company_turtle(self, ticker: str) -> Tuple[str, float]:
        if self.fail_local:
            raise FusekiUnavailableError("Fuseki indisponível no CONSTRUCT (simulado)")
        comp = COMPANIES_BY_TICKER[ticker]
        ttl = (
            "@prefix emp: <http://tcc.br/id/empresa/> .\n"
            "@prefix fibo-be-le-cb: <https://spec.edmcouncil.org/fibo/ontology/BE/LegalEntities/CorporateBodies/> .\n"
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
            "@prefix schema: <https://schema.org/> .\n"
            "@prefix tcc: <http://tcc.br/onto#> .\n"
            "@prefix wd: <http://www.wikidata.org/entity/> .\n\n"
            f'emp:{comp.ticker} a fibo-be-le-cb:StockCorporation ;\n'
            f'    tcc:codigoCVM "{comp.cd_cvm}" ;\n'
            f'    owl:sameAs wd:{comp.wikidata_qid} ;\n'
            f'    schema:name "{comp.nome}" .\n'
        )
        return ttl, 3.8


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        FUSEKI_URL="http://fake-fuseki:3030",
        REDIS_URL="redis://fake-redis:6379/0",
        FRONTEND_PUBLIC_URL="http://localhost:3000",
        CORS_ORIGINS="http://localhost:3000,http://127.0.0.1:3000",
        CACHE_TTL_LOCAL_S=300,
        CACHE_TTL_FEDERATED_S=3600,
    )
