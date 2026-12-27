"""Script exploratório auditável dos demonstrativos CVM (ITR e DFP 2024-2025).

Inspeciona os 12 CSVs consolidados (BPA_con, BPP_con, DRE_con de ITR/DFP 2024 e 2025)
para as 5 companhias do TCC, verificando:
- Colunas, moedas, escalas, ORDEM_EXERC e reapresentações (VERSAO > 1)
- Estabilidade dos códigos CD_CONTA/DS_CONTA nas contas-chave em todos os 8 trimestres
- Igualdade pai == soma(filhas imediatas) em 2.01.04 e 2.02.01 (anti-dupla contagem)
- Janelas DT_INI_EXERC..DT_FIM_EXERC da DRE e contas assimétricas na derivação 4T = DFP - 9M
- Profundidade máxima e raízes da árvore hierárquica CD_CONTA

Grava relatório estruturado em data/raw/cvm/diagnostico_cvm.json (para subsidiar docs/notas-cvm.md).

Uso:
    python -m etl.explorar_cvm
"""

from __future__ import annotations

import json
import logging
from decimal import Decimal
from pathlib import Path
from typing import Dict, List

import pandas as pd

from etl.config import (
    COMPANIES,
    COMPANIES_BY_CVM,
    CVM_DEMONSTRATIVOS,
    DATA_RAW_CVM_DIR,
    DATA_RAW_CVM_EXTRACTED_DIR,
    YEARS,
    normalize_cd_cvm,
    normalize_text,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("etl.explorar_cvm")


def load_raw_csv(doc: str, dem: str, ano: int) -> pd.DataFrame:
    """Lê um CSV extraído da CVM em latin-1 mantendo todas as colunas como string."""
    path = DATA_RAW_CVM_EXTRACTED_DIR / f"{doc.lower()}_cia_aberta_{dem}_{ano}.csv"
    if not path.is_file():
        raise FileNotFoundError(f"CSV não encontrado: {path}. Execute 'python -m etl.baixar_cvm'.")
    return pd.read_csv(path, sep=";", encoding="latin-1", dtype=str)


def to_decimal(val: str, escala: str) -> Decimal:
    """Converte VL_CONTA + ESCALA_MOEDA em reais usando Decimal exato."""
    d = Decimal(str(val).strip())
    esc = str(escala).strip().upper()
    if esc == "MIL":
        return d * Decimal("1000")
    if esc == "UNIDADE":
        return d
    raise ValueError(f"ESCALA_MOEDA desconhecida: {escala!r}")


def inspect_all() -> Dict[str, object]:
    """Executa toda a varredura exploratória nos 12 CSVs da CVM."""
    target_cvms = set(COMPANIES_BY_CVM.keys())

    report: Dict[str, object] = {
        "arquivos": [],
        "reapresentacoes_versao_gt_1": [],
        "contas_chave_por_empresa": {},
        "checagem_pai_vs_filhas_divida": [],
        "dre_janelas_observadas": [],
        "dre_4t_assimetria_contas": [],
        "arvore_hierarquia_resumo": [],
    }

    # Cache filtrado por (doc, dem, ano)
    filtered_dfs: Dict[tuple[str, str, int], pd.DataFrame] = {}

    for ano in YEARS:
        for doc in ("ITR", "DFP"):
            for dem in CVM_DEMONSTRATIVOS:
                df = load_raw_csv(doc, dem, ano)
                total_rows = len(df)

                df["CD_CVM_RAW"] = df["CD_CVM"].astype(str).str.strip()
                df["CD_CVM_NORM"] = df["CD_CVM_RAW"].map(normalize_cd_cvm)
                df_f = df[df["CD_CVM_NORM"].isin(target_cvms)].copy()
                df_f["TICKER"] = df_f["CD_CVM_NORM"].map(lambda c: COMPANIES_BY_CVM[c].ticker)
                df_f["VERSAO_INT"] = df_f["VERSAO"].astype(int)

                # Estatísticas básicas do arquivo
                ordem_counts = df_f["ORDEM_EXERC"].value_counts().to_dict()
                file_stat = {
                    "arquivo": f"{doc.lower()}_cia_aberta_{dem}_{ano}.csv",
                    "colunas": list(df.columns),
                    "linhas_totais_csv": total_rows,
                    "linhas_5_empresas": len(df_f),
                    "moedas": sorted(df_f["MOEDA"].dropna().unique().tolist()),
                    "escalas": sorted(df_f["ESCALA_MOEDA"].dropna().unique().tolist()),
                    "ordem_exerc_counts": ordem_counts,
                    "cd_cvm_raw_exemplos": sorted(df_f["CD_CVM_RAW"].unique().tolist()),
                }
                report["arquivos"].append(file_stat)

                # Reapresentações (VERSAO > 1 ou múltiplas versões por CD_CVM + DT_REFER)
                vers_grp = (
                    df_f.groupby(["TICKER", "DT_REFER"])["VERSAO_INT"]
                    .agg(["min", "max", "nunique"])
                    .reset_index()
                )
                for _, row in vers_grp.iterrows():
                    if int(row["max"]) > 1 or int(row["nunique"]) > 1:
                        report["reapresentacoes_versao_gt_1"].append(
                            {
                                "arquivo": file_stat["arquivo"],
                                "ticker": row["TICKER"],
                                "dt_refer": row["DT_REFER"],
                                "versao_min": int(row["min"]),
                                "versao_max": int(row["max"]),
                                "versoes_distintas": int(row["nunique"]),
                            }
                        )

                # Filtra versão máxima + ORDEM_EXERC == ÚLTIMO
                max_v = df_f.groupby(["CD_CVM_NORM", "DT_REFER"])["VERSAO_INT"].transform("max")
                df_clean = df_f[
                    (df_f["VERSAO_INT"] == max_v)
                    & (df_f["ORDEM_EXERC"].map(normalize_text) == "ultimo")
                ].copy()
                filtered_dfs[(doc, dem, ano)] = df_clean

                if dem == "DRE_con":
                    janelas = (
                        df_clean[["TICKER", "DT_REFER", "DT_INI_EXERC", "DT_FIM_EXERC"]]
                        .drop_duplicates()
                        .sort_values(["TICKER", "DT_REFER", "DT_INI_EXERC"])
                    )
                    for _, jrow in janelas.iterrows():
                        d_ini = pd.to_datetime(jrow["DT_INI_EXERC"])
                        d_fim = pd.to_datetime(jrow["DT_FIM_EXERC"])
                        report["dre_janelas_observadas"].append(
                            {
                                "doc": doc,
                                "ano": ano,
                                "ticker": jrow["TICKER"],
                                "dt_refer": jrow["DT_REFER"],
                                "dt_ini": jrow["DT_INI_EXERC"],
                                "dt_fim": jrow["DT_FIM_EXERC"],
                                "dias": int((d_fim - d_ini).days),
                            }
                        )

    # Inspecionar contas-chave por empresa em todos os períodos (2024 e 2025)
    for comp in COMPANIES:
        key_rows: List[Dict[str, object]] = []
        for ano in YEARS:
            for doc in ("ITR", "DFP"):
                # BPP: procurar dívida CP/LP e PL
                bpp = filtered_dfs[(doc, "BPP_con", ano)]
                bpp_c = bpp[bpp["TICKER"] == comp.ticker]
                for dt_ref, grp in bpp_c.groupby("DT_REFER"):
                    for _, r in grp.iterrows():
                        ds_norm = normalize_text(r["DS_CONTA"])
                        cd = str(r["CD_CONTA"]).strip()
                        is_key = (
                            cd in {"2.01.04", "2.02.01", "2.03", "2.07", "2.08"}
                            or "patrimonio liquido consolidado" in ds_norm
                        )
                        if is_key:
                            val = to_decimal(r["VL_CONTA"], r["ESCALA_MOEDA"])
                            key_rows.append(
                                {
                                    "doc": doc,
                                    "dem": "BPP_con",
                                    "dt_refer": dt_ref,
                                    "cd_conta": cd,
                                    "ds_conta": r["DS_CONTA"],
                                    "st_fixa": r["ST_CONTA_FIXA"],
                                    "valor_reais": str(val),
                                }
                            )

                    # Checar pai == soma(filhas imediatas) para industriais
                    if comp.setor == "industrial":
                        for pai in ("2.01.04", "2.02.01"):
                            pai_rows = grp[grp["CD_CONTA"].str.strip() == pai]
                            filhas = grp[
                                grp["CD_CONTA"].str.strip().str.startswith(pai + ".")
                                & (grp["CD_CONTA"].str.strip().str.count(r"\.") == pai.count(".") + 1)
                            ]
                            if not pai_rows.empty:
                                v_pai = to_decimal(
                                    pai_rows.iloc[0]["VL_CONTA"], pai_rows.iloc[0]["ESCALA_MOEDA"]
                                )
                                v_filhas = sum(
                                    (to_decimal(fr["VL_CONTA"], fr["ESCALA_MOEDA"]) for _, fr in filhas.iterrows()),
                                    Decimal("0"),
                                )
                                report["checagem_pai_vs_filhas_divida"].append(
                                    {
                                        "ticker": comp.ticker,
                                        "dt_refer": dt_ref,
                                        "conta_pai": pai,
                                        "qtd_filhas": len(filhas),
                                        "valor_pai": str(v_pai),
                                        "soma_filhas": str(v_filhas),
                                        "diferenca": str(v_pai - v_filhas),
                                    }
                                )

                # DRE: procurar receita (3.01) e lucro consolidado (3.09, 3.11 ou descrição)
                dre = filtered_dfs[(doc, "DRE_con", ano)]
                dre_c = dre[dre["TICKER"] == comp.ticker].copy()
                dre_c["DIAS"] = (
                    pd.to_datetime(dre_c["DT_FIM_EXERC"]) - pd.to_datetime(dre_c["DT_INI_EXERC"])
                ).dt.days
                for dt_ref, grp in dre_c.groupby("DT_REFER"):
                    if doc == "ITR":
                        grp = grp[grp["DIAS"] <= 105]  # apenas 3M
                    for _, r in grp.iterrows():
                        ds_norm = normalize_text(r["DS_CONTA"])
                        cd = str(r["CD_CONTA"]).strip()
                        is_key = (
                            cd in {"3.01", "3.09", "3.11"}
                            or "lucro/prejuizo consolidado do periodo" in ds_norm
                        )
                        if is_key:
                            val = to_decimal(r["VL_CONTA"], r["ESCALA_MOEDA"])
                            key_rows.append(
                                {
                                    "doc": doc,
                                    "dem": "DRE_con",
                                    "dt_refer": dt_ref,
                                    "dt_ini": r["DT_INI_EXERC"],
                                    "cd_conta": cd,
                                    "ds_conta": r["DS_CONTA"],
                                    "st_fixa": r["ST_CONTA_FIXA"],
                                    "valor_reais": str(val),
                                }
                            )

        report["contas_chave_por_empresa"][comp.ticker] = key_rows

    # Checar assimetria de contas na derivação DRE 4T = DFP(12M) - ITR 3T(9M)
    for ano in YEARS:
        dfp_dre = filtered_dfs[("DFP", "DRE_con", ano)].copy()
        itr_dre = filtered_dfs[("ITR", "DRE_con", ano)].copy()
        itr_dre["DIAS"] = (
            pd.to_datetime(itr_dre["DT_FIM_EXERC"]) - pd.to_datetime(itr_dre["DT_INI_EXERC"])
        ).dt.days
        itr_9m = itr_dre[(itr_dre["DT_REFER"] == f"{ano}-09-30") & (itr_dre["DIAS"] >= 250)]

        for comp in COMPANIES:
            c_dfp = set(dfp_dre[dfp_dre["TICKER"] == comp.ticker]["CD_CONTA"].str.strip())
            c_9m = set(itr_9m[itr_9m["TICKER"] == comp.ticker]["CD_CONTA"].str.strip())
            only_dfp = sorted(c_dfp - c_9m)
            only_9m = sorted(c_9m - c_dfp)
            report["dre_4t_assimetria_contas"].append(
                {
                    "ano": ano,
                    "ticker": comp.ticker,
                    "contas_dfp_12m": len(c_dfp),
                    "contas_itr_9m": len(c_9m),
                    "so_no_dfp": only_dfp,
                    "so_no_itr_9m": only_9m,
                }
            )

    # Resumo da árvore CD_CONTA (usando 3T25 como referência representativa)
    for comp in COMPANIES:
        all_codes: List[str] = []
        for dem in CVM_DEMONSTRATIVOS:
            df_d = filtered_dfs[("ITR", dem, 2025)]
            sub = df_d[(df_d["TICKER"] == comp.ticker) & (df_d["DT_REFER"] == "2025-09-30")]
            if dem == "DRE_con":
                dias = (pd.to_datetime(sub["DT_FIM_EXERC"]) - pd.to_datetime(sub["DT_INI_EXERC"])).dt.days
                sub = sub[dias <= 105]
            all_codes.extend(sub["CD_CONTA"].str.strip().tolist())
        code_set = set(all_codes)
        max_depth = max((c.count(".") + 1 for c in code_set), default=0)
        with_parent = 0
        without_parent: List[str] = []
        for c in sorted(code_set):
            if "." in c:
                parent = c.rsplit(".", 1)[0]
                if parent in code_set:
                    with_parent += 1
                else:
                    without_parent.append(c)
            else:
                without_parent.append(c)
        report["arvore_hierarquia_resumo"].append(
            {
                "ticker": comp.ticker,
                "periodo_ref": "2025-Q3",
                "total_contas": len(code_set),
                "profundidade_maxima": max_depth,
                "arestas_subContaDe": with_parent,
                "raizes_sem_pai": without_parent,
            }
        )

    return report


def main() -> None:
    report = inspect_all()
    out_path = DATA_RAW_CVM_DIR / "diagnostico_cvm.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("Diagnóstico gravado em %s", out_path)

    logger.info("=== RESUMO EXPLORATÓRIO ===")
    logger.info("Reapresentações (VERSAO > 1): %d registros", len(report["reapresentacoes_versao_gt_1"]))
    for r in report["reapresentacoes_versao_gt_1"]:
        logger.info("  %s | %s | %s | v%d..v%d", r["arquivo"], r["ticker"], r["dt_refer"], r["versao_min"], r["versao_max"])

    diffs = [x for x in report["checagem_pai_vs_filhas_divida"] if Decimal(x["diferenca"]) != 0]
    logger.info(
        "Checagem pai == soma(filhas) em 2.01.04/2.02.01: %d verificações, %d divergências",
        len(report["checagem_pai_vs_filhas_divida"]),
        len(diffs),
    )
    for d in diffs:
        logger.warning("  DIVERGÊNCIA: %s", d)

    for a in report["arvore_hierarquia_resumo"]:
        logger.info(
            "Árvore %s (3T25): %d contas, prof=%d, arestas=%d, raízes=%d",
            a["ticker"],
            a["total_contas"],
            a["profundidade_maxima"],
            a["arestas_subContaDe"],
            len(a["raizes_sem_pai"]),
        )


if __name__ == "__main__":
    main()
