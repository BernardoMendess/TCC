"""Testes offline (sem Docker) das consultas SPARQL versionadas (Bloco 3).

Valida:
- Presença de todos os arquivos `.rq`, sintaxe SPARQL 1.1 (`rdflib.prepareQuery`) e
  completude dos cabeçalhos padronizados.
- Segurança da parametrização por listas brancas (bloqueio de injeção SPARQL — D9).
- Invariantes arquiteturais (nenhuma query de `/financas` usa `GRAPH`; prefixos oficiais).
- Execução offline via RDFLib sobre os artefatos reais de `ontologia/` + `out/`:
  - Q1' (`q1_alt_property_path.rq`) == 40 linhas e gabarito contábil conferido no CSV;
  - Q1 sem reasoner == 0 linhas (comprova dependência de inferência OWL);
  - Q2 (`q2_balanco_noticias.rq`) == 65 linhas, âncora dinâmica `2025-Q4`, override
    para `2025-Q3`, consistência com Q1' e preservação de bancos (N/A);
  - Q3 (`+` vs `*`, profundidades topológicas exatas e perda do JOIN fixo);
  - Q4 offline (`out/wikidata-snapshot.ttl`) == 5 empresas, sede/setor preenchidos, CEO vazio.
"""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import pytest
from rdflib import Dataset, Graph, URIRef
from rdflib.plugins.sparql import prepareQuery

from etl.config import (
    ONTO_DIR,
    OUT_DIR,
    PERIODS,
    QUERIES_DIR,
    WIKIDATA_SNAPSHOT_PATH,
    bind_prefixes,
)
from queries.executar_queries import (
    REQUIRED_HEADER_FIELDS,
    UNION_GRAPH_URI,
    build_offline_rdf_store,
    discover_query_files,
    execute_sparql_rdflib,
    parse_query_metadata,
    render_query_template,
    resolve_query_path,
    strip_sparql_comments,
)

EXPECTED_RQ_STEMS = {
    "q1_divida_bruta_inferida",
    "q1_alt_property_path",
    "q1_diag_dupla_contagem",
    "q2_balanco_noticias",
    "q3_hierarquia_paths",
    "q3_niveis_arvore",
    "q3_diag_join_fixo",
    "q3b_subsidiarias_wikidata",
    "q4_wdqs_direta",
    "q4_federada_wikidata",
    "q4_snapshot_construct",
    "q4_offline_snapshot",
}

PARAMETERIZED_RQ_STEMS = EXPECTED_RQ_STEMS - {"q4_wdqs_direta", "q4_snapshot_construct"}


def _dec(value: str | None) -> Decimal | None:
    if value is None:
        return None
    return Decimal(value).quantize(Decimal("0.01"))


def _ticker(emp_uri: str | None) -> str:
    assert emp_uri is not None
    return emp_uri.rsplit("/", 1)[-1]


def _concept(conc_uri: str | None) -> str:
    assert conc_uri is not None
    return conc_uri.rsplit("/", 1)[-1]


@pytest.fixture(scope="module")
def union_dataset_store() -> Dataset:
    """Dataset RDFLib com os 11 grafos oficiais em <urn:x-arq:UnionGraph> (espelha TDB2)."""
    return build_offline_rdf_store(union_named_graph=True)


@pytest.fixture(scope="module")
def flat_graph_store() -> Graph:
    """Grafo RDFLib contendo a união dos 11 artefatos oficiais (sem reasoner OWL)."""
    return build_offline_rdf_store(use_named_graphs=False, union_named_graph=False)


@pytest.fixture(scope="module")
def q3_wege3_2025q3_graph() -> Graph:
    """Subgrafo enxuto (ontologia + empresas + itr-2025-Q3) para testes rápidos da Q3."""
    g = Graph()
    bind_prefixes(g)
    g.parse(str(ONTO_DIR / "ontologia-tcc.ttl"), format="turtle")
    g.parse(str(OUT_DIR / "empresas.ttl"), format="turtle")
    g.parse(str(OUT_DIR / "itr-2025-Q3.ttl"), format="turtle")
    return g


@pytest.fixture(scope="module")
def q4_snapshot_graph() -> Graph:
    """Subgrafo empresas + wikidata-snapshot.ttl para validar contingência offline (D8)."""
    g = Graph()
    bind_prefixes(g)
    g.parse(str(OUT_DIR / "empresas.ttl"), format="turtle")
    g.parse(str(WIKIDATA_SNAPSHOT_PATH), format="turtle")
    return g


# ------------------------------------------------------------------------------
# 1. Estrutura, sintaxe SPARQL 1.1, cabeçalhos e invariantes arquiteturais
# ------------------------------------------------------------------------------
def test_todas_as_queries_existem_e_tem_sintaxe_sparql_valida() -> None:
    found = {p.stem for p in discover_query_files(QUERIES_DIR)}
    missing = EXPECTED_RQ_STEMS - found
    assert not missing, f"Consultas `.rq` ausentes: {sorted(missing)}"

    for qpath in discover_query_files(QUERIES_DIR):
        text = qpath.read_text(encoding="utf-8")
        # Valida sintaxe SPARQL 1.1 via parser do RDFLib
        prepared = prepareQuery(text)
        assert prepared is not None, f"Falha ao preparar {qpath.name}"


def test_cabecalhos_padronizados_completos() -> None:
    for qpath in discover_query_files(QUERIES_DIR):
        meta = parse_query_metadata(qpath)
        assert meta.title, f"Título ausente no cabeçalho de {qpath.name}"
        assert meta.query_id, f"ID ausente no cabeçalho de {qpath.name}"
        for field_name in REQUIRED_HEADER_FIELDS:
            assert field_name in meta.fields and meta.fields[field_name], (
                f"Campo obrigatório '{field_name}' ausente ou vazio em {qpath.name}"
            )


def test_invariantes_arquiteturais_e_prefixos() -> None:
    for qpath in discover_query_files(QUERIES_DIR):
        meta = parse_query_metadata(qpath)
        body = strip_sparql_comments(qpath.read_text(encoding="utf-8"))

        # Tema 08: queries contra /financas (InfModel) não devem usar GRAPH
        if meta.endpoint_kind == "inf":
            assert not re.search(r"\bGRAPH\b", body, flags=re.IGNORECASE), (
                f"{qpath.name} aponta para /financas mas usa GRAPH (incompatível com InfModel)."
            )

        # Prefixos oficiais congelados em docs/decisoes.md §3.2
        assert "http://schema.org/" not in body, f"Usar https://schema.org/ em {qpath.name}"
        assert "https://www.wikidata.org/entity/" not in body, (
            f"Usar http://www.wikidata.org/entity/ em {qpath.name}"
        )
        assert "FND/Accounting/AccountingEquity/" not in body, (
            f"Módulo FIBO depreciado detectado em {qpath.name}"
        )


def test_bloco_params_e_protecao_contra_injecao_sparql() -> None:
    for stem in PARAMETERIZED_RQ_STEMS:
        meta = parse_query_metadata(resolve_query_path(stem))
        assert meta.has_params_block, f"{stem}.rq deve conter bloco `# >>> PARAMS ... # <<< PARAMS`"

    q1_text = resolve_query_path("q1_divida_bruta_inferida").read_text(encoding="utf-8")
    rendered, applied = render_query_template(q1_text, empresas=["wege3"], periodos=["2025-Q3"])
    assert "VALUES ?empresa { emp:WEGE3 }" in rendered
    assert 'VALUES ?periodo { "2025-Q3"^^xsd:string }' in rendered
    assert applied == {"empresas": ["WEGE3"], "periodos": ["2025-Q3"]}
    assert prepareQuery(rendered) is not None

    # Tentativas de injeção SPARQL devem ser rejeitadas pela lista branca
    with pytest.raises(ValueError, match="Ticker inválido"):
        render_query_template(q1_text, empresas=["WEGE3 } UNION { ?s ?p ?o"])

    with pytest.raises(ValueError, match="Período inválido"):
        render_query_template(q1_text, periodos=['2025-Q3" ; DROP ALL'])

    with pytest.raises(ValueError, match="não é aceito"):
        render_query_template(q1_text, codigo_raiz="2.01.04")

    q3_text = resolve_query_path("q3_hierarquia_paths").read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="Código de conta CVM inválido"):
        render_query_template(q3_text, codigo_raiz='2.01" } UNION { ?s ?p ?o')

    q2_text = resolve_query_path("q2_balanco_noticias").read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="Conceito financeiro inválido"):
        render_query_template(q2_text, conceitos=["Divida } #"])


# ------------------------------------------------------------------------------
# 2. Execução offline via RDFLib sobre os dados reais (51.842 triplas)
# ------------------------------------------------------------------------------
def test_q1_alt_property_path_offline_40_linhas_e_gabarito(union_dataset_store: Dataset) -> None:
    qpath = resolve_query_path("q1_alt_property_path")
    res = execute_sparql_rdflib(
        qpath.read_text(encoding="utf-8"),
        query_stem=qpath.stem,
        store=union_dataset_store,
    )
    assert len(res.rows) == 40

    by_key = {(_ticker(r["empresa"]), r["periodo"]): r for r in res.rows}
    assert len(by_key) == 40

    # Conferência manual no CSV bruto BPP_con ITR 2025 (WEGE3 3T25):
    # 2.01.04 (2.861.803 mil) + 2.02.01 (989.052 mil) = 3.850.855.000,00
    weg_3t25 = by_key[("WEGE3", "2025-Q3")]
    assert weg_3t25["qtdInstrumentosDivida"] == "2"
    assert _dec(weg_3t25["dividaBruta"]) == Decimal("3850855000.00")
    assert _dec(weg_3t25["patrimonioLiquido"]) == Decimal("23416569000.00")
    assert _dec(weg_3t25["receita"]) == Decimal("10271522000.00")
    assert _dec(weg_3t25["lucroLiquido"]) == Decimal("1744754000.00")

    # PETR4 3T25 (Bloco 2 §4.1)
    petr_3t25 = by_key[("PETR4", "2025-Q3")]
    assert petr_3t25["qtdInstrumentosDivida"] == "2"
    assert _dec(petr_3t25["dividaBruta"]) == Decimal("376083000000.00")
    assert _dec(petr_3t25["patrimonioLiquido"]) == Decimal("424961000000.00")
    assert _dec(petr_3t25["receita"]) == Decimal("127906000000.00")
    assert _dec(petr_3t25["lucroLiquido"]) == Decimal("32847000000.00")

    # ITUB4 e BBAS3 (bancos): sem dívida industrial (N/A, qtd 0)
    itub_3t25 = by_key[("ITUB4", "2025-Q3")]
    assert itub_3t25["qtdInstrumentosDivida"] == "0"
    assert itub_3t25["dividaBruta"] is None
    assert _dec(itub_3t25["patrimonioLiquido"]) == Decimal("224707000000.00")
    assert _dec(itub_3t25["lucroLiquido"]) == Decimal("11600000000.00")

    for ticker in ("PETR4", "VALE3", "WEGE3"):
        for periodo in PERIODS:
            row = by_key[(ticker, periodo)]
            assert row["qtdInstrumentosDivida"] == "2"
            assert _dec(row["dividaBruta"]) > Decimal("0.00")

    for ticker in ("ITUB4", "BBAS3"):
        for periodo in PERIODS:
            row = by_key[(ticker, periodo)]
            assert row["qtdInstrumentosDivida"] == "0"
            assert row["dividaBruta"] is None
            assert _dec(row["patrimonioLiquido"]) > Decimal("0.00")


def test_q1_inferida_sem_reasoner_retorna_vazio_offline(flat_graph_store: Graph) -> None:
    """Prova offline: sem OWLMicroFBRuleReasoner, a Q1 (que usa classes FIBO inferidas) retorna 0 linhas."""
    qpath = resolve_query_path("q1_divida_bruta_inferida")
    res = execute_sparql_rdflib(
        qpath.read_text(encoding="utf-8"),
        query_stem=qpath.stem,
        store=flat_graph_store,
    )
    assert len(res.rows) == 0


def test_q2_balanco_noticias_offline_65_linhas_e_consistencia(
    flat_graph_store: Graph,
    union_dataset_store: Dataset,
) -> None:
    q2_path = resolve_query_path("q2_balanco_noticias")
    res_q2 = execute_sparql_rdflib(
        q2_path.read_text(encoding="utf-8"),
        query_stem=q2_path.stem,
        store=flat_graph_store,
    )
    assert len(res_q2.rows) == 65
    assert {r["periodoAncora"] for r in res_q2.rows} == {"2025-Q4"}

    # Conferência de contagens por conceito (Bloco 2 §6.2)
    counts: dict[str, int] = {}
    for r in res_q2.rows:
        c = _concept(r["conceito"])
        counts[c] = counts.get(c, 0) + 1
    assert counts == {"Divida": 15, "Lucro": 24, "Patrimonio": 23, "Receita": 3}

    # Consistência numérica Q2(Divida, 2025-Q4) == Q1'(dividaBruta, 2025-Q4)
    q1p_path = resolve_query_path("q1_alt_property_path")
    res_q1p = execute_sparql_rdflib(
        q1p_path.read_text(encoding="utf-8"),
        query_stem=q1p_path.stem,
        store=union_dataset_store,
    )
    q1_4t25 = {_ticker(r["empresa"]): _dec(r["dividaBruta"]) for r in res_q1p.rows if r["periodo"] == "2025-Q4"}

    bank_debt_rows = []
    for r in res_q2.rows:
        if _concept(r["conceito"]) == "Divida":
            tk = _ticker(r["empresa"])
            if tk in ("ITUB4", "BBAS3"):
                bank_debt_rows.append(r)
                assert r["valorIndicador"] is None
            else:
                assert _dec(r["valorIndicador"]) == q1_4t25[tk]
    assert len(bank_debt_rows) == 6

    # Override explícito do período-âncora para 2025-Q3 (WEGE3 + Divida)
    rendered_3t, _ = render_query_template(
        q2_path.read_text(encoding="utf-8"),
        empresas=["WEGE3"],
        conceitos=["Divida"],
        periodos=["2025-Q3"],
    )
    res_3t = execute_sparql_rdflib(rendered_3t, query_stem="q2_override", store=flat_graph_store)
    assert len(res_3t.rows) == 2
    for r in res_3t.rows:
        assert r["periodoAncora"] == "2025-Q3"
        assert _dec(r["valorIndicador"]) == Decimal("3850855000.00")


def test_q3_hierarquia_profundidade_e_contraste_join_fixo_offline(q3_wege3_2025q3_graph: Graph) -> None:
    # 1) Q3 (`+`) sob WEGE3 2025-Q3 raiz 2.01.04 -> exatamente 5 subcontas
    q3_path = resolve_query_path("q3_hierarquia_paths")
    res_q3 = execute_sparql_rdflib(
        q3_path.read_text(encoding="utf-8"),
        query_stem=q3_path.stem,
        store=q3_wege3_2025q3_graph,
    )
    assert len(res_q3.rows) == 5
    got = {(r["codigoConta"], int(r["profundidade"])) for r in res_q3.rows}
    assert got == {
        ("2.01.04.01", 1),
        ("2.01.04.02", 1),
        ("2.01.04.03", 1),
        ("2.01.04.01.01", 2),
        ("2.01.04.01.02", 2),
    }
    # Prova cruzada: profundidade topológica == diferença de segmentos no código CVM
    for r in res_q3.rows:
        expected_depth = r["codigoConta"].count(".") - r["codigoRaiz"].count(".")
        assert int(r["profundidade"]) == expected_depth

    # 2) Contraste `*` vs `+` na mesma raiz 2.01.04 -> 6 contas (inclui raiz no nível 0)
    q3n_path = resolve_query_path("q3_niveis_arvore")
    q3n_20104, _ = render_query_template(q3n_path.read_text(encoding="utf-8"), codigo_raiz="2.01.04")
    res_star = execute_sparql_rdflib(q3n_20104, query_stem="q3_star", store=q3_wege3_2025q3_graph)
    levels_20104 = {int(r["profundidade"]): int(r["qtdContas"]) for r in res_star.rows}
    assert levels_20104 == {0: 1, 1: 3, 2: 2}
    assert sum(levels_20104.values()) == 6  # 1 raiz + 5 descendentes

    # 3) Árvore completa sob raiz "2" (Passivo Total) vs JOIN fixo de até 2 saltos
    res_full = execute_sparql_rdflib(
        q3n_path.read_text(encoding="utf-8"),
        query_stem=q3n_path.stem,
        store=q3_wege3_2025q3_graph,
    )
    levels_full = {int(r["profundidade"]): int(r["qtdContas"]) for r in res_full.rows}
    assert levels_full[0] == 1
    assert max(levels_full.keys()) >= 4

    q3d_path = resolve_query_path("q3_diag_join_fixo")
    res_diag = execute_sparql_rdflib(
        q3d_path.read_text(encoding="utf-8"),
        query_stem=q3d_path.stem,
        store=q3_wege3_2025q3_graph,
    )
    assert len(res_diag.rows) == 1
    d = res_diag.rows[0]
    total_plus = sum(v for k, v in levels_full.items() if k >= 1)
    assert int(d["qtdTotalPathMais"]) == total_plus
    assert int(d["qtdJoin1Salto"]) == levels_full[1]
    assert int(d["qtdJoinAte2Saltos"]) == levels_full[1] + levels_full[2]
    assert int(d["qtdPerdidasSemPath"]) == total_plus - (levels_full[1] + levels_full[2])
    assert int(d["qtdPerdidasSemPath"]) > 0


def test_q4_offline_snapshot_valido_e_5_empresas(q4_snapshot_graph: Graph) -> None:
    assert WIKIDATA_SNAPSHOT_PATH.is_file(), "Snapshot offline out/wikidata-snapshot.ttl ausente."
    snap_only = Graph()
    snap_only.parse(str(WIKIDATA_SNAPSHOT_PATH), format="turtle")
    assert len(snap_only) >= 40

    q4_off = resolve_query_path("q4_offline_snapshot")
    res = execute_sparql_rdflib(
        q4_off.read_text(encoding="utf-8"),
        query_stem=q4_off.stem,
        store=q4_snapshot_graph,
    )
    assert len(res.rows) == 5
    by_tk = {_ticker(r["empresa"]): r for r in res.rows}
    assert set(by_tk.keys()) == {"PETR4", "VALE3", "WEGE3", "ITUB4", "BBAS3"}

    for tk, row in by_tk.items():
        assert row["sedes"], f"Sede vazia no snapshot para {tk}"
        assert row["setores"], f"Setor vazio no snapshot para {tk}"
        # Confirma achado A6: CEO (P169) ausente nas 5 empresas -> OPTIONAL obrigatório
        assert (row["ceos"] or "") == ""

    assert "Jaraguá do Sul" in (by_tk["WEGE3"]["sedes"] or "")
    assert "Rio de Janeiro" in (by_tk["PETR4"]["sedes"] or "")
    assert "São Paulo" in (by_tk["ITUB4"]["sedes"] or "")
    assert by_tk["VALE3"]["subsidiarias"]
    assert by_tk["ITUB4"]["subsidiarias"]
    assert by_tk["BBAS3"]["subsidiarias"]
