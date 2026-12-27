"""Testes de mapeamento contábil (indústrias x bancos), hierarquia e integridade dos .ttl gerados."""

from decimal import Decimal

import pandas as pd
import pytest
from rdflib import Graph, Literal, OWL, RDF, URIRef
from rdflib.namespace import XSD as _XSD

from etl.config import (
    COMPANIES,
    EMP,
    FIBO_CB,
    FIBO_FI,
    FIBO_OWN,
    OUT_DIR,
    PERIODS,
    TCC,
    WD,
)
from etl.cvm_to_rdf import gerar_arestas_subconta, mapear_contas, para_rdf


def _sample_industrial_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"CD_CVM": "5410", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "BPP_con", "CD_CONTA": "2", "DS_CONTA": "Passivo Total", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("30000.00")},
            {"CD_CVM": "5410", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "BPP_con", "CD_CONTA": "2.01", "DS_CONTA": "Passivo Circulante", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("5000.00")},
            {"CD_CVM": "5410", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "BPP_con", "CD_CONTA": "2.01.04", "DS_CONTA": "Empréstimos e Financiamentos", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("1000.00")},
            {"CD_CVM": "5410", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "BPP_con", "CD_CONTA": "2.01.04.01", "DS_CONTA": "Empréstimos e Financiamentos", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("700.00")},
            {"CD_CVM": "5410", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "BPP_con", "CD_CONTA": "2.01.04.03", "DS_CONTA": "Financiamento por Arrendamento", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("300.00")},
            {"CD_CVM": "5410", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "BPP_con", "CD_CONTA": "2.02.01", "DS_CONTA": "Empréstimos e Financiamentos", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("2000.00")},
            {"CD_CVM": "5410", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "BPP_con", "CD_CONTA": "2.03", "DS_CONTA": "Patrimônio Líquido Consolidado", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("20000.00")},
            {"CD_CVM": "5410", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "DRE_con", "CD_CONTA": "3.01", "DS_CONTA": "Receita de Venda de Bens e/ou Serviços", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("10000.00")},
            {"CD_CVM": "5410", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "DRE_con", "CD_CONTA": "3.11", "DS_CONTA": "Lucro/Prejuízo Consolidado do Período", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("1500.00")},
        ]
    )


def test_mapeamento_industrial_evita_dupla_contagem():
    mapped = mapear_contas(_sample_industrial_df(), validar_fail_fast=True)
    by_code = dict(zip(mapped["CD_CONTA"], mapped["CLASSE_RDF"]))

    assert by_code["2.01.04"] == "tcc:ShortTermDebt"
    assert by_code["2.02.01"] == "tcc:LongTermDebt"
    # Subcontas NÃO podem receber ShortTermDebt/LongTermDebt (anti-dupla contagem)
    assert by_code["2.01.04.01"] == "tcc:FinancialStatementItem"
    assert by_code["2.01.04.03"] == "tcc:FinancialStatementItem"
    assert by_code["2.03"] == "fibo-fnd-oac-own:ShareholdersEquity"
    assert by_code["3.01"] == "tcc:Revenue"
    assert by_code["3.11"] == "tcc:NetIncome"


def test_mapeamento_bancos_bb_e_itau_heterogeneos():
    df = pd.DataFrame(
        [
            # Banco do Brasil (1023): PL=2.07, 2.03=Provisões, Lucro=3.11 ("Lucro ou Prejuízo Líquido...")
            {"CD_CVM": "1023", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "BPP_con", "CD_CONTA": "2.03", "DS_CONTA": "Provisões", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("28967.00")},
            {"CD_CVM": "1023", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "BPP_con", "CD_CONTA": "2.07", "DS_CONTA": "Patrimônio Líquido Consolidado", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("187150.00")},
            {"CD_CVM": "1023", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "DRE_con", "CD_CONTA": "3.01", "DS_CONTA": "Receitas de Intermediação Financeira", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("84767.00")},
            {"CD_CVM": "1023", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "DRE_con", "CD_CONTA": "3.11", "DS_CONTA": "Lucro ou Prejuízo Líquido Consolidado do Período", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("3007.00")},
            # Itaú Unibanco (19348): PL=2.08, Lucro=3.09
            {"CD_CVM": "19348", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "BPP_con", "CD_CONTA": "2.03", "DS_CONTA": "Passivos Financeiros ao Custo Amortizado", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("2236838.00")},
            {"CD_CVM": "19348", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "BPP_con", "CD_CONTA": "2.08", "DS_CONTA": "Patrimônio Líquido Consolidado", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("224707.00")},
            {"CD_CVM": "19348", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "DRE_con", "CD_CONTA": "3.01", "DS_CONTA": "Receitas da Intermediação Financeira", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("97389.00")},
            {"CD_CVM": "19348", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "DRE_con", "CD_CONTA": "3.09", "DS_CONTA": "Lucro/Prejuízo Consolidado do Período", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("11600.00")},
        ]
    )
    mapped = mapear_contas(df, validar_fail_fast=True)
    lookup = {(r["TICKER"], r["CD_CONTA"]): r["CLASSE_RDF"] for _, r in mapped.iterrows()}

    assert lookup[("BBAS3", "2.03")] == "tcc:FinancialStatementItem"
    assert lookup[("BBAS3", "2.07")] == "fibo-fnd-oac-own:ShareholdersEquity"
    assert lookup[("BBAS3", "3.01")] == "tcc:Revenue"
    assert lookup[("BBAS3", "3.11")] == "tcc:NetIncome"

    assert lookup[("ITUB4", "2.03")] == "tcc:FinancialStatementItem"
    assert lookup[("ITUB4", "2.08")] == "fibo-fnd-oac-own:ShareholdersEquity"
    assert lookup[("ITUB4", "3.01")] == "tcc:Revenue"
    assert lookup[("ITUB4", "3.09")] == "tcc:NetIncome"
    assert "tcc:ShortTermDebt" not in set(mapped["CLASSE_RDF"])
    assert "tcc:LongTermDebt" not in set(mapped["CLASSE_RDF"])


def test_mapeamento_fallback_por_descricao_quando_codigo_muda():
    df = pd.DataFrame(
        [
            {"CD_CVM": "1023", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "BPP_con", "CD_CONTA": "2.09", "DS_CONTA": "Patrimônio Líquido Consolidado", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("100.00")},
            {"CD_CVM": "1023", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "DRE_con", "CD_CONTA": "3.01", "DS_CONTA": "Receitas de Intermediação Financeira", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("50.00")},
            {"CD_CVM": "1023", "PERIODO": "2025-Q3", "DEMONSTRATIVO": "DRE_con", "CD_CONTA": "3.15", "DS_CONTA": "Lucro ou Prejuízo Líquido Consolidado do Período", "ST_CONTA_FIXA": "S", "VALOR_REAIS": Decimal("10.00")},
        ]
    )
    mapped = mapear_contas(df, validar_fail_fast=True)
    by_code = dict(zip(mapped["CD_CONTA"], mapped["CLASSE_RDF"]))
    assert by_code["2.09"] == "fibo-fnd-oac-own:ShareholdersEquity"
    assert by_code["3.15"] == "tcc:NetIncome"


def test_fail_fast_quando_conta_essencial_ausente():
    df = _sample_industrial_df()
    df_sem_receita = df[df["CD_CONTA"] != "3.01"].copy()
    with pytest.raises(ValueError, match="tcc:Revenue"):
        mapear_contas(df_sem_receita, validar_fail_fast=True)


def test_hierarquia_subcontas_sem_links_orfaos():
    edges = gerar_arestas_subconta(["2", "2.01", "2.01.04", "2.01.04.01", "3.01", "3.01.01"])
    assert ("2.01.04.01", "2.01.04") in edges
    assert ("2.01.04", "2.01") in edges
    assert ("2.01", "2") in edges
    assert ("3.01.01", "3.01") in edges
    # Conta "3" não existe na DRE -> "3.01" não pode apontar para "3"
    assert ("3.01", "3") not in edges


def test_para_rdf_nao_materializa_classes_inferiveis():
    mapped = mapear_contas(_sample_industrial_df(), validar_fail_fast=True)
    g = para_rdf(mapped, periodo="2025-Q3")
    assert list(g.subjects(RDF.type, FIBO_FI.DebtInstrument)) == []
    assert list(g.subjects(RDF.type, FIBO_OWN.Income)) == []
    assert len(list(g.subjects(RDF.type, TCC.ShortTermDebt))) == 1
    assert len(list(g.subjects(RDF.type, TCC.LongTermDebt))) == 1
    assert len(list(g.subjects(RDF.type, FIBO_OWN.ShareholdersEquity))) == 1


def test_artefatos_out_empresas_e_trimestres_validos():
    # 1. empresas.ttl
    g_emp = Graph()
    g_emp.parse(str(OUT_DIR / "empresas.ttl"), format="turtle")
    assert len(list(g_emp.subjects(RDF.type, FIBO_CB.StockCorporation))) == 5
    for comp in COMPANIES:
        assert (EMP[comp.ticker], OWL.sameAs, WD[comp.wikidata_qid]) in g_emp
    assert (EMP.WEGE3, OWL.sameAs, WD.Q634794) in g_emp

    # 2. Todos os 8 arquivos trimestrais itr-AAAA-QN.ttl
    for periodo in PERIODS:
        path = OUT_DIR / f"itr-{periodo}.ttl"
        assert path.is_file(), f"Arquivo trimestral ausente: {path}"
        g = Graph()
        g.parse(str(path), format="turtle")
        assert len(g) > 5000

        # Invariante de inferência OWL
        assert list(g.subjects(RDF.type, FIBO_FI.DebtInstrument)) == []
        assert list(g.subjects(RDF.type, FIBO_OWN.Income)) == []

        # 3 industriais x 1 cada (CP e LP); 5 empresas x 1 cada (PL, Receita, Lucro)
        assert len(list(g.subjects(RDF.type, TCC.ShortTermDebt))) == 3
        assert len(list(g.subjects(RDF.type, TCC.LongTermDebt))) == 3
        assert len(list(g.subjects(RDF.type, FIBO_OWN.ShareholdersEquity))) == 5
        assert len(list(g.subjects(RDF.type, TCC.Revenue))) == 5
        assert len(list(g.subjects(RDF.type, TCC.NetIncome))) == 5

        # Checar ausência de namespaces incorretos e de notação científica em xsd:decimal
        for s, p, o in g:
            for term in (s, p, o):
                if isinstance(term, URIRef):
                    uri = str(term)
                    assert not uri.startswith("http://schema.org/"), uri
                    assert not uri.startswith("https://www.wikidata.org/"), uri
                    assert "FND/Accounting/AccountingEquity/" not in uri, uri
                elif isinstance(term, Literal) and term.datatype == _XSD.decimal:
                    val_str = str(term)
                    assert "E" not in val_str and "e" not in val_str, f"Notação científica em {path}: {val_str}"
