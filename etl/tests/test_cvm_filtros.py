"""Testes unitários dos 4 filtros de higienização CVM (versão, exercício, escala e DRE 4T)."""

from decimal import Decimal

import pandas as pd
import pytest

from etl.config import normalize_cd_cvm
from etl.cvm_to_rdf import (
    aplicar_escala,
    converter_valor_decimal,
    dre_trimestral,
    format_decimal_literal,
    so_exercicio_corrente,
    ultima_versao,
)


def test_normalizacao_cd_cvm_zeros_esquerda():
    assert normalize_cd_cvm("005410") == "5410"
    assert normalize_cd_cvm("009512") == "9512"
    assert normalize_cd_cvm("001023") == "1023"
    assert normalize_cd_cvm(" 019348 ") == "19348"
    assert normalize_cd_cvm("4170") == "4170"


def test_ultima_versao_numerica_com_dois_digitos():
    df = pd.DataFrame(
        [
            {"CD_CVM": "5410", "DT_REFER": "2025-09-30", "VERSAO": "1", "VL_CONTA": "100"},
            {"CD_CVM": "5410", "DT_REFER": "2025-09-30", "VERSAO": "9", "VL_CONTA": "200"},
            {"CD_CVM": "5410", "DT_REFER": "2025-09-30", "VERSAO": "10", "VL_CONTA": "300"},
            {"CD_CVM": "9512", "DT_REFER": "2025-09-30", "VERSAO": "2", "VL_CONTA": "400"},
            {"CD_CVM": "9512", "DT_REFER": "2025-09-30", "VERSAO": "1", "VL_CONTA": "350"},
        ]
    )
    out = ultima_versao(df)
    assert len(out) == 2
    by_cvm = dict(zip(out["CD_CVM"], out["VL_CONTA"]))
    assert by_cvm == {"5410": "300", "9512": "400"}


def test_so_exercicio_corrente_descarta_penultimo():
    df = pd.DataFrame(
        [
            {"CD_CVM": "5410", "ORDEM_EXERC": "ÚLTIMO", "VL_CONTA": "100"},
            {"CD_CVM": "5410", "ORDEM_EXERC": "PENÚLTIMO", "VL_CONTA": "80"},
            {"CD_CVM": "9512", "ORDEM_EXERC": "ULTIMO", "VL_CONTA": "200"},
        ]
    )
    out = so_exercicio_corrente(df)
    assert len(out) == 2
    assert set(out["VL_CONTA"]) == {"100", "200"}


def test_aplicar_escala_mil_unidade_negativos_e_sem_notacao_cientifica():
    df = pd.DataFrame(
        [
            {"VL_CONTA": "50", "ESCALA_MOEDA": "MIL"},
            {"VL_CONTA": "-2515000.0000000000", "ESCALA_MOEDA": "MIL"},
            {"VL_CONTA": "0.0000000000", "ESCALA_MOEDA": "MIL"},
            {"VL_CONTA": "1234.56", "ESCALA_MOEDA": "UNIDADE"},
        ]
    )
    out = aplicar_escala(df)
    vals = out["VALOR_REAIS"].tolist()
    assert vals == [
        Decimal("50000.00"),
        Decimal("-2515000000.00"),
        Decimal("0.00"),
        Decimal("1234.56"),
    ]
    # Garantir que format_decimal_literal nunca gera notação científica (ex.: 0E-10)
    for v in vals:
        lit = format_decimal_literal(v)
        assert "E" not in str(lit) and "e" not in str(lit)
    assert str(format_decimal_literal(Decimal("0.00"))) == "0.00"


def test_aplicar_escala_rejeita_escala_desconhecida():
    with pytest.raises(ValueError, match="ESCALA_MOEDA desconhecida"):
        converter_valor_decimal("100", "BILHAO")


def test_dre_trimestral_filtra_3m_e_deriva_4t_com_outer_join():
    # Dados sintéticos pequenos:
    # 1T = 100, 2T = 120 (6M = 220), 3T = 130 (9M = 350), DFP 12M = 500 -> 4T esperado = 150
    # Conta 3.06.02 existe só na DFP (valor 20 -> 4T = 20)
    # Conta 3.04.03 existe só no ITR 9M (valor 15 -> 4T = -15)
    df_itr = pd.DataFrame(
        [
            {
                "CD_CVM": "5410",
                "DT_REFER": "2025-03-31",
                "DT_INI_EXERC": "2025-01-01",
                "DT_FIM_EXERC": "2025-03-31",
                "DEMONSTRATIVO": "DRE_con",
                "CD_CONTA": "3.01",
                "DS_CONTA": "Receita de Venda de Bens e/ou Serviços",
                "ST_CONTA_FIXA": "S",
                "VALOR_REAIS": Decimal("100.00"),
            },
            # 2T: 6M (descartar) + 3M (manter)
            {
                "CD_CVM": "5410",
                "DT_REFER": "2025-06-30",
                "DT_INI_EXERC": "2025-01-01",
                "DT_FIM_EXERC": "2025-06-30",
                "DEMONSTRATIVO": "DRE_con",
                "CD_CONTA": "3.01",
                "DS_CONTA": "Receita de Venda de Bens e/ou Serviços",
                "ST_CONTA_FIXA": "S",
                "VALOR_REAIS": Decimal("220.00"),
            },
            {
                "CD_CVM": "5410",
                "DT_REFER": "2025-06-30",
                "DT_INI_EXERC": "2025-04-01",
                "DT_FIM_EXERC": "2025-06-30",
                "DEMONSTRATIVO": "DRE_con",
                "CD_CONTA": "3.01",
                "DS_CONTA": "Receita de Venda de Bens e/ou Serviços",
                "ST_CONTA_FIXA": "S",
                "VALOR_REAIS": Decimal("120.00"),
            },
            # 3T: 9M (usado p/ derivar 4T) + 3M (manter)
            {
                "CD_CVM": "5410",
                "DT_REFER": "2025-09-30",
                "DT_INI_EXERC": "2025-01-01",
                "DT_FIM_EXERC": "2025-09-30",
                "DEMONSTRATIVO": "DRE_con",
                "CD_CONTA": "3.01",
                "DS_CONTA": "Receita de Venda de Bens e/ou Serviços",
                "ST_CONTA_FIXA": "S",
                "VALOR_REAIS": Decimal("350.00"),
            },
            {
                "CD_CVM": "5410",
                "DT_REFER": "2025-09-30",
                "DT_INI_EXERC": "2025-07-01",
                "DT_FIM_EXERC": "2025-09-30",
                "DEMONSTRATIVO": "DRE_con",
                "CD_CONTA": "3.01",
                "DS_CONTA": "Receita de Venda de Bens e/ou Serviços",
                "ST_CONTA_FIXA": "S",
                "VALOR_REAIS": Decimal("130.00"),
            },
            {
                "CD_CVM": "5410",
                "DT_REFER": "2025-09-30",
                "DT_INI_EXERC": "2025-01-01",
                "DT_FIM_EXERC": "2025-09-30",
                "DEMONSTRATIVO": "DRE_con",
                "CD_CONTA": "3.04.03",
                "DS_CONTA": "Conta só no 9M",
                "ST_CONTA_FIXA": "N",
                "VALOR_REAIS": Decimal("15.00"),
            },
        ]
    )

    df_dfp = pd.DataFrame(
        [
            {
                "CD_CVM": "5410",
                "DT_REFER": "2025-12-31",
                "DT_INI_EXERC": "2025-01-01",
                "DT_FIM_EXERC": "2025-12-31",
                "DEMONSTRATIVO": "DRE_con",
                "CD_CONTA": "3.01",
                "DS_CONTA": "Receita de Venda de Bens e/ou Serviços",
                "ST_CONTA_FIXA": "S",
                "VALOR_REAIS": Decimal("500.00"),
            },
            {
                "CD_CVM": "5410",
                "DT_REFER": "2025-12-31",
                "DT_INI_EXERC": "2025-01-01",
                "DT_FIM_EXERC": "2025-12-31",
                "DEMONSTRATIVO": "DRE_con",
                "CD_CONTA": "3.06.02",
                "DS_CONTA": "Conta só na DFP",
                "ST_CONTA_FIXA": "N",
                "VALOR_REAIS": Decimal("20.00"),
            },
        ]
    )

    out = dre_trimestral(df_itr, df_dfp, ano=2025)
    lookup = {(r["PERIODO"], r["CD_CONTA"]): r["VALOR_REAIS"] for _, r in out.iterrows()}

    assert lookup[("2025-Q1", "3.01")] == Decimal("100.00")
    assert lookup[("2025-Q2", "3.01")] == Decimal("120.00")
    assert lookup[("2025-Q3", "3.01")] == Decimal("130.00")
    assert lookup[("2025-Q4", "3.01")] == Decimal("150.00")
    assert lookup[("2025-Q4", "3.06.02")] == Decimal("20.00")
    assert lookup[("2025-Q4", "3.04.03")] == Decimal("-15.00")
