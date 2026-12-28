"""Testes de integração contra o Apache Jena Fuseki (/financas e /financas-raw).

Ignorados automaticamente (skip) caso o Fuseki não esteja acessível em FUSEKI_PUBLIC_URL.
Testes marcados com `@pytest.mark.wikidata` só executam com `RUN_WIKIDATA_TESTS=1`
para respeitar o rate limit do Wikidata Query Service (Ameaça A5).
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from etl.config import PERIODS
from queries.executar_queries import (
    execute_sparql_http,
    render_query_template,
    resolve_endpoint_url,
    resolve_query_path,
    run_query_file,
)
from queries.tests.conftest import fuseki_is_available, wikidata_tests_enabled

pytestmark = pytest.mark.skipif(
    not fuseki_is_available(),
    reason="Apache Jena Fuseki indisponível em FUSEKI_PUBLIC_URL (subir com `docker compose up -d`).",
)


def _dec(val: str | None) -> Decimal | None:
    if val is None:
        return None
    return Decimal(val).quantize(Decimal("0.01"))


def _tk(uri: str | None) -> str:
    assert uri is not None
    return uri.rsplit("/", 1)[-1]


def _normalize_q1_rows(rows: list[dict[str, str | None]]) -> dict[tuple[str, str], tuple]:
    norm = {}
    for r in rows:
        key = (_tk(r["empresa"]), str(r["periodo"]))
        norm[key] = (
            int(r["qtdInstrumentosDivida"] or "0"),
            _dec(r["dividaBruta"]),
            _dec(r["patrimonioLiquido"]),
            _dec(r["receita"]),
            _dec(r["lucroLiquido"]),
        )
    return norm


def test_q1_inferida_fuseki_40_linhas_e_gabarito() -> None:
    _, res = run_query_file(resolve_query_path("q1_divida_bruta_inferida"))
    assert len(res.rows) == 40
    norm = _normalize_q1_rows(res.rows)

    # WEGE3 3T25 conferida à mão no CSV BPP_con + Release RI
    assert norm[("WEGE3", "2025-Q3")] == (
        2,
        Decimal("3850855000.00"),
        Decimal("23416569000.00"),
        Decimal("10271522000.00"),
        Decimal("1744754000.00"),
    )
    # PETR4 3T25
    assert norm[("PETR4", "2025-Q3")] == (
        2,
        Decimal("376083000000.00"),
        Decimal("424961000000.00"),
        Decimal("127906000000.00"),
        Decimal("32847000000.00"),
    )
    # Bancos sem dívida industrial (N/A)
    for banco in ("ITUB4", "BBAS3"):
        for periodo in PERIODS:
            qtd, div, pl, rec, luc = norm[(banco, periodo)]
            assert qtd == 0
            assert div is None
            assert pl is not None and rec is not None and luc is not None


def test_q1_contraste_inferido_vs_raw() -> None:
    # 1) Mesma query Q1 executada contra /financas-raw retorna 0 linhas
    _, res_raw = run_query_file(resolve_query_path("q1_divida_bruta_inferida"), endpoint_override="raw")
    assert len(res_raw.rows) == 0

    # 2) Mesmo lendo explicitamente os Named Graphs em /financas-raw, DebtInstrument e Income = 0
    q_contrast = """
    PREFIX tcc: <http://tcc.br/onto#>
    PREFIX fibo-fi: <https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/>
    PREFIX fibo-own: <https://spec.edmcouncil.org/fibo/ontology/FND/OwnershipAndControl/Ownership/>
    SELECT ?emp ?periodo ?receita ?divida ?lucro
    WHERE {
      GRAPH ?g {
        ?rec a tcc:Revenue ;
             tcc:daEmpresa ?emp ;
             tcc:periodoReferencia ?periodo ;
             tcc:valorMonetario ?receita .
        OPTIONAL {
          ?d a fibo-fi:DebtInstrument ;
             tcc:daEmpresa ?emp ;
             tcc:periodoReferencia ?periodo ;
             tcc:valorMonetario ?divida .
        }
        OPTIONAL {
          ?l a fibo-own:Income ;
             tcc:daEmpresa ?emp ;
             tcc:periodoReferencia ?periodo ;
             tcc:valorMonetario ?lucro .
        }
      }
    }
    """
    res_g = execute_sparql_http(q_contrast, resolve_endpoint_url("raw"), query_stem="contraste_raw")
    assert len(res_g.rows) == 40
    assert all(r["divida"] is None for r in res_g.rows)
    assert all(r["lucro"] is None for r in res_g.rows)


def test_q1_equivalencia_exata_com_q1_property_path() -> None:
    _, res_inf = run_query_file(resolve_query_path("q1_divida_bruta_inferida"))
    _, res_pp = run_query_file(resolve_query_path("q1_alt_property_path"))
    assert _normalize_q1_rows(res_inf.rows) == _normalize_q1_rows(res_pp.rows)


def test_q1_diag_dupla_contagem_zero_duplicacao_e_soma_ingenua_inflada() -> None:
    _, res = run_query_file(resolve_query_path("q1_diag_dupla_contagem"))
    assert len(res.rows) == 3
    by_tk = {_tk(r["empresa"]): r for r in res.rows}

    for tk in ("PETR4", "VALE3", "WEGE3"):
        row = by_tk[tk]
        assert int(row["qtdInstancias"]) == 2
        assert int(row["qtdInstanciasDistintas"]) == 2
        assert _dec(row["somaIngenuaInflada"]) > _dec(row["dividaBrutaCorreta"])
        assert Decimal(row["fatorInflacao"]) >= Decimal("2.0")

    assert _dec(by_tk["WEGE3"]["dividaBrutaCorreta"]) == Decimal("3850855000.00")
    assert _dec(by_tk["WEGE3"]["somaIngenuaInflada"]) == Decimal("11552565000.00")
    assert Decimal(by_tk["WEGE3"]["fatorInflacao"]) == Decimal("3.0")


def test_q2_balanco_noticias_fuseki_65_linhas_e_consistencia_q1() -> None:
    _, res_q2 = run_query_file(resolve_query_path("q2_balanco_noticias"))
    assert len(res_q2.rows) == 65
    assert {r["periodoAncora"] for r in res_q2.rows} == {"2025-Q4"}

    _, res_q1 = run_query_file(resolve_query_path("q1_divida_bruta_inferida"), periodos=["2025-Q4"])
    debt_4t25 = {_tk(r["empresa"]): _dec(r["dividaBruta"]) for r in res_q1.rows}

    for r in res_q2.rows:
        if (r["conceito"] or "").endswith("/Divida"):
            tk = _tk(r["empresa"])
            if tk in ("ITUB4", "BBAS3"):
                assert r["valorIndicador"] is None
            else:
                assert _dec(r["valorIndicador"]) == debt_4t25[tk]

    # Teste de override explícito do período-âncora
    _, res_3t = run_query_file(
        resolve_query_path("q2_balanco_noticias"),
        empresas=["WEGE3"],
        conceitos=["Divida"],
        periodos=["2025-Q3"],
    )
    assert len(res_3t.rows) == 2
    assert all(_dec(r["valorIndicador"]) == Decimal("3850855000.00") for r in res_3t.rows)


def test_q3_hierarquia_niveis_e_diag_join_fixo_fuseki() -> None:
    _, res_q3 = run_query_file(resolve_query_path("q3_hierarquia_paths"))
    assert len(res_q3.rows) == 5
    assert {(r["codigoConta"], int(r["profundidade"])) for r in res_q3.rows} == {
        ("2.01.04.01", 1),
        ("2.01.04.02", 1),
        ("2.01.04.03", 1),
        ("2.01.04.01.01", 2),
        ("2.01.04.01.02", 2),
    }

    _, res_star = run_query_file(resolve_query_path("q3_niveis_arvore"), codigo_raiz="2.01.04")
    assert {int(r["profundidade"]): int(r["qtdContas"]) for r in res_star.rows} == {0: 1, 1: 3, 2: 2}

    _, res_diag = run_query_file(resolve_query_path("q3_diag_join_fixo"))
    assert len(res_diag.rows) == 1
    assert int(res_diag.rows[0]["qtdPerdidasSemPath"]) > 0


@pytest.mark.wikidata
@pytest.mark.skipif(
    not wikidata_tests_enabled(),
    reason="Teste federado ao vivo desativado por padrão (exporte RUN_WIKIDATA_TESTS=1 para rodar).",
)
def test_q4_federada_fuseki_5_empresas() -> None:
    _, res = run_query_file(resolve_query_path("q4_federada_wikidata"), retry_on_429=True)
    assert len(res.rows) == 5
    by_tk = {_tk(r["empresa"]): r for r in res.rows}
    assert set(by_tk.keys()) == {"PETR4", "VALE3", "WEGE3", "ITUB4", "BBAS3"}
    for tk, row in by_tk.items():
        assert row["sedes"], f"Sede vazia na Q4 federada para {tk}"
        assert row["setores"], f"Setor vazio na Q4 federada para {tk}"
