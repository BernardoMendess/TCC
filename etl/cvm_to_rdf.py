"""Pipeline ETL de demonstrativos contábeis da CVM (ITR e DFP) para RDF/Turtle.

Implementa os 4 filtros de higienização (Tema 06 / Fase 2):
1. Versão máxima numérica por (CD_CVM, DT_REFER)
2. Apenas exercício corrente (ORDEM_EXERC == "ÚLTIMO")
3. Conversão de escala (MIL -> *1000, UNIDADE -> *1) em Decimal exato (ponto fixo .2f)
4. DRE trimestral (3M em 1T/2T/3T; 4T derivado como DFP 12M - ITR 3T 9M via outer join)

Emite 1 arquivo Turtle por trimestre em out/itr-AAAA-QN.ttl com:
- IRIs determinísticas: lanc:{TICKER}-{ANO}Q{N}-{CD_CONTA}
- Hierarquia contábil local tcc:subContaDe (sem links órfãos) para Q3
- Mapeamento versionado (etl/mapa_contas.csv) + fail-fast por setor
- Zero materialização de DebtInstrument/Income (preservando prova de inferência OWL na Q1)

Uso:
    # Fatia 1 (vertical mínimo: WEG 3T25)
    python -m etl.cvm_to_rdf --tickers WEGE3 --periodos 2025-Q3

    # Fatia 2 (3 industriais x 8 trimestres)
    python -m etl.cvm_to_rdf --setores industrial

    # Completo (5 companhias x 8 trimestres)
    python -m etl.cvm_to_rdf
"""

from __future__ import annotations

import argparse
import logging
import re
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import pandas as pd
from rdflib import Graph, Literal, RDF, XSD

from etl.config import (
    CLASS_URI_MAP,
    COMPANIES,
    COMPANIES_BY_CVM,
    COMPANIES_BY_TICKER,
    DATA_RAW_CVM_EXTRACTED_DIR,
    EMP,
    FIBO_OWN,
    LANC,
    MAPA_CONTAS_PATH,
    OUT_DIR,
    PERIODS,
    REQUIRED_CLASSES_BY_SECTOR,
    SCHEMA,
    TCC,
    YEARS,
    bind_prefixes,
    normalize_cd_cvm,
    normalize_text,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("etl.cvm_to_rdf")

BASE_COLS = [
    "DT_REFER",
    "VERSAO",
    "CD_CVM",
    "ESCALA_MOEDA",
    "ORDEM_EXERC",
    "DT_FIM_EXERC",
    "CD_CONTA",
    "DS_CONTA",
    "VL_CONTA",
    "ST_CONTA_FIXA",
]
DRE_EXTRA_COLS = ["DT_INI_EXERC"]

CENT = Decimal("0.01")


def ler_csv(caminho: Path, demonstrativo: str) -> pd.DataFrame:
    """Lê um CSV consolidado da CVM em latin-1 mantendo colunas essenciais como string."""
    if not caminho.is_file():
        raise FileNotFoundError(
            f"Arquivo CVM não encontrado: {caminho}. Execute 'python -m etl.baixar_cvm'."
        )

    usecols = list(BASE_COLS)
    if demonstrativo == "DRE_con":
        usecols.extend(DRE_EXTRA_COLS)

    df = pd.read_csv(caminho, sep=";", encoding="latin-1", dtype=str, usecols=usecols)
    df["CD_CVM"] = df["CD_CVM"].map(normalize_cd_cvm)
    df["CD_CONTA"] = df["CD_CONTA"].astype(str).str.strip()
    df["DS_CONTA"] = df["DS_CONTA"].astype(str).str.strip()
    df["ST_CONTA_FIXA"] = df["ST_CONTA_FIXA"].fillna("").astype(str).str.strip().str.upper()
    df["DEMONSTRATIVO"] = demonstrativo
    return df


def filtrar_empresas(df: pd.DataFrame, cd_cvms: Iterable[str]) -> pd.DataFrame:
    """Filtra o DataFrame mantendo apenas os CD_CVM normalizados do recorte."""
    alvo = {normalize_cd_cvm(c) for c in cd_cvms}
    out = df[df["CD_CVM"].isin(alvo)].copy()
    return out


def ultima_versao(df: pd.DataFrame) -> pd.DataFrame:
    """Filtro 1: mantém apenas a maior VERSAO (numérica) por (CD_CVM, DT_REFER)."""
    if df.empty:
        return df.copy()
    work = df.copy()
    work["_VERSAO_INT"] = work["VERSAO"].astype(str).str.strip().astype(int)
    max_versao = work.groupby(["CD_CVM", "DT_REFER"])["_VERSAO_INT"].transform("max")
    filtered = work[work["_VERSAO_INT"] == max_versao].drop(columns=["_VERSAO_INT"]).copy()
    return filtered


def so_exercicio_corrente(df: pd.DataFrame) -> pd.DataFrame:
    """Filtro 2: mantém apenas ORDEM_EXERC == 'ÚLTIMO' (descarta comparativo 'PENÚLTIMO')."""
    if df.empty:
        return df.copy()
    mask = df["ORDEM_EXERC"].map(normalize_text) == "ultimo"
    return df[mask].copy()


def converter_valor_decimal(vl_conta: object, escala_moeda: object) -> Decimal:
    """Converte VL_CONTA + ESCALA_MOEDA em Decimal exato em reais (ponto fixo .2f)."""
    if vl_conta is None or (isinstance(vl_conta, float) and pd.isna(vl_conta)):
        raise ValueError("VL_CONTA nulo encontrado durante a conversão de escala.")
    raw_val = str(vl_conta).strip()
    if not raw_val or raw_val.lower() == "nan":
        raise ValueError(f"VL_CONTA inválido: {vl_conta!r}")

    valor = Decimal(raw_val)
    escala = str(escala_moeda).strip().upper()
    if escala == "MIL":
        valor = valor * Decimal("1000")
    elif escala == "UNIDADE":
        valor = valor * Decimal("1")
    else:
        raise ValueError(f"ESCALA_MOEDA desconhecida: {escala_moeda!r}")

    return valor.quantize(CENT, rounding=ROUND_HALF_UP)


def aplicar_escala(df: pd.DataFrame) -> pd.DataFrame:
    """Filtro 3: converte VL_CONTA para Decimal em reais na coluna VALOR_REAIS."""
    if df.empty:
        out = df.copy()
        out["VALOR_REAIS"] = pd.Series(dtype=object)
        return out
    work = df.copy()
    work["VALOR_REAIS"] = [
        converter_valor_decimal(v, e)
        for v, e in zip(work["VL_CONTA"].tolist(), work["ESCALA_MOEDA"].tolist())
    ]
    return work


def _dt_refer_to_periodo(dt_refer: str) -> str:
    """Mapeia DT_REFER ('YYYY-03-31', '06-30', '09-30', '12-31') para 'YYYY-Qn'."""
    ano, mes, _ = dt_refer.strip().split("-")
    quarter_map = {"03": "Q1", "06": "Q2", "09": "Q3", "12": "Q4"}
    if mes not in quarter_map:
        raise ValueError(f"DT_REFER fora do calendário trimestral padrão: {dt_refer!r}")
    return f"{ano}-{quarter_map[mes]}"


def _calcular_dias_periodo(df: pd.DataFrame) -> pd.Series:
    """Calcula a duração em dias entre DT_INI_EXERC e DT_FIM_EXERC."""
    dt_ini = pd.to_datetime(df["DT_INI_EXERC"], format="%Y-%m-%d")
    dt_fim = pd.to_datetime(df["DT_FIM_EXERC"], format="%Y-%m-%d")
    return (dt_fim - dt_ini).dt.days


def dre_trimestral(df_itr_dre: pd.DataFrame, df_dfp_dre: pd.DataFrame, ano: int) -> pd.DataFrame:
    """Filtro 4: extrai DRE de 3 meses (1T, 2T, 3T) e deriva 4T = DFP(12M) - ITR_3T(9M).

    Espera DataFrames já filtrados por empresa, versão máxima, ORDEM_EXERC == ÚLTIMO e com
    coluna VALOR_REAIS (Decimal em reais).
    """
    parts: List[pd.DataFrame] = []

    itr = df_itr_dre.copy()
    if not itr.empty:
        itr["_DIAS"] = _calcular_dias_periodo(itr)
        # Trimestres isolados (3M): ~89 a 92 dias (margem segura 75..105 dias)
        itr_3m = itr[(itr["_DIAS"] >= 75) & (itr["_DIAS"] <= 105)].copy()
        itr_3m["PERIODO"] = itr_3m["DT_REFER"].map(_dt_refer_to_periodo)
        parts.append(
            itr_3m[
                [
                    "CD_CVM",
                    "PERIODO",
                    "DEMONSTRATIVO",
                    "CD_CONTA",
                    "DS_CONTA",
                    "ST_CONTA_FIXA",
                    "VALOR_REAIS",
                ]
            ]
        )

    # Derivação do 4T: DFP (12M) - ITR 3T acumulado (9M)
    dfp = df_dfp_dre.copy()
    if not dfp.empty and not itr.empty:
        dfp["_DIAS"] = _calcular_dias_periodo(dfp)
        dfp_12m = dfp[(dfp["DT_REFER"] == f"{ano}-12-31") & (dfp["_DIAS"] >= 350)].copy()
        itr_9m = itr[(itr["DT_REFER"] == f"{ano}-09-30") & (itr["_DIAS"] >= 250) & (itr["_DIAS"] <= 285)].copy()

        merged = pd.merge(
            dfp_12m[["CD_CVM", "CD_CONTA", "DS_CONTA", "ST_CONTA_FIXA", "VALOR_REAIS"]],
            itr_9m[["CD_CVM", "CD_CONTA", "DS_CONTA", "ST_CONTA_FIXA", "VALOR_REAIS"]],
            on=["CD_CVM", "CD_CONTA"],
            how="outer",
            suffixes=("_DFP", "_9M"),
        )

        only_dfp = merged["VALOR_REAIS_9M"].isna().sum()
        only_9m = merged["VALOR_REAIS_DFP"].isna().sum()
        if only_dfp or only_9m:
            logger.info(
                "DRE 4T %d (outer join): %d subconta(s) só na DFP 12M, %d só no ITR 9M (preenchidas com 0.00)",
                ano,
                int(only_dfp),
                int(only_9m),
            )

        rows_4t: List[Dict[str, object]] = []
        for _, r in merged.iterrows():
            v_dfp = r["VALOR_REAIS_DFP"] if pd.notna(r["VALOR_REAIS_DFP"]) else Decimal("0.00")
            v_9m = r["VALOR_REAIS_9M"] if pd.notna(r["VALOR_REAIS_9M"]) else Decimal("0.00")
            ds = r["DS_CONTA_DFP"] if pd.notna(r["DS_CONTA_DFP"]) else r["DS_CONTA_9M"]
            st = r["ST_CONTA_FIXA_DFP"] if pd.notna(r["ST_CONTA_FIXA_DFP"]) else r["ST_CONTA_FIXA_9M"]
            val_4t = (v_dfp - v_9m).quantize(CENT, rounding=ROUND_HALF_UP)
            rows_4t.append(
                {
                    "CD_CVM": r["CD_CVM"],
                    "PERIODO": f"{ano}-Q4",
                    "DEMONSTRATIVO": "DRE_con",
                    "CD_CONTA": r["CD_CONTA"],
                    "DS_CONTA": str(ds).strip(),
                    "ST_CONTA_FIXA": str(st).strip().upper(),
                    "VALOR_REAIS": val_4t,
                }
            )
        parts.append(pd.DataFrame(rows_4t))

    if not parts:
        return pd.DataFrame(
            columns=[
                "CD_CVM",
                "PERIODO",
                "DEMONSTRATIVO",
                "CD_CONTA",
                "DS_CONTA",
                "ST_CONTA_FIXA",
                "VALOR_REAIS",
            ]
        )

    out = pd.concat(parts, ignore_index=True)
    return out


def preparar_balanco(df_itr: pd.DataFrame, df_dfp: pd.DataFrame) -> pd.DataFrame:
    """Combina BPA_con ou BPP_con de ITR (1T-3T) e DFP (4T) já higienizados."""
    frames: List[pd.DataFrame] = []
    for df in (df_itr, df_dfp):
        if df.empty:
            continue
        part = df.copy()
        part["PERIODO"] = part["DT_REFER"].map(_dt_refer_to_periodo)
        frames.append(
            part[
                [
                    "CD_CVM",
                    "PERIODO",
                    "DEMONSTRATIVO",
                    "CD_CONTA",
                    "DS_CONTA",
                    "ST_CONTA_FIXA",
                    "VALOR_REAIS",
                ]
            ]
        )
    if not frames:
        return pd.DataFrame(
            columns=[
                "CD_CVM",
                "PERIODO",
                "DEMONSTRATIVO",
                "CD_CONTA",
                "DS_CONTA",
                "ST_CONTA_FIXA",
                "VALOR_REAIS",
            ]
        )
    return pd.concat(frames, ignore_index=True)


def carregar_mapa_contas(caminho: Path = MAPA_CONTAS_PATH) -> pd.DataFrame:
    """Carrega etl/mapa_contas.csv ordenado por prioridade e especificidade."""
    df = pd.read_csv(caminho, dtype=str).fillna("")
    df["prioridade_int"] = df["prioridade"].astype(int)
    df["tem_cd_cvm"] = (df["cd_cvm"].str.strip() != "").astype(int)
    df = df.sort_values(["prioridade_int", "tem_cd_cvm"], ascending=[True, False]).reset_index(drop=True)
    return df


def mapear_contas(
    df: pd.DataFrame,
    mapa_df: Optional[pd.DataFrame] = None,
    validar_fail_fast: bool = True,
) -> pd.DataFrame:
    """Mapeia cada conta para sua classe RDF usando mapa_contas.csv (primário + fallback)."""
    if df.empty:
        out = df.copy()
        out["TICKER"] = pd.Series(dtype=str)
        out["SETOR"] = pd.Series(dtype=str)
        out["CLASSE_RDF"] = pd.Series(dtype=str)
        return out

    mapa = carregar_mapa_contas() if mapa_df is None else mapa_df.copy()
    compiled_rules = []
    for _, rule in mapa.iterrows():
        compiled_rules.append(
            {
                "setor": rule["setor"].strip().lower(),
                "cd_cvm": normalize_cd_cvm(rule["cd_cvm"]) if rule["cd_cvm"].strip() else "",
                "demonstrativo": rule["demonstrativo"].strip(),
                "cd_conta": rule["cd_conta"].strip(),
                "regex": re.compile(rule["ds_conta_regex"].strip()) if rule["ds_conta_regex"].strip() else None,
                "st_conta_fixa": rule["st_conta_fixa"].strip().upper(),
                "classe_rdf": rule["classe_rdf"].strip(),
                "prioridade": int(rule["prioridade"]),
            }
        )

    work = df.copy()
    work["TICKER"] = work["CD_CVM"].map(lambda c: COMPANIES_BY_CVM[c].ticker)
    work["SETOR"] = work["CD_CVM"].map(lambda c: COMPANIES_BY_CVM[c].setor)

    classes: List[str] = []
    for _, row in work.iterrows():
        setor = row["SETOR"]
        cd_cvm = row["CD_CVM"]
        dem = row["DEMONSTRATIVO"]
        cd_conta = row["CD_CONTA"]
        ds_norm = normalize_text(row["DS_CONTA"])
        st_fixa = row["ST_CONTA_FIXA"]

        matched_class = "tcc:FinancialStatementItem"
        for rule in compiled_rules:
            if rule["setor"] != setor:
                continue
            if rule["cd_cvm"] and rule["cd_cvm"] != cd_cvm:
                continue
            if rule["demonstrativo"] != dem:
                continue
            if rule["st_conta_fixa"] and rule["st_conta_fixa"] != st_fixa:
                continue
            if rule["cd_conta"] and rule["cd_conta"] != cd_conta:
                continue
            if rule["regex"] is not None and not rule["regex"].search(ds_norm):
                continue
            matched_class = rule["classe_rdf"]
            break

        classes.append(matched_class)

    work["CLASSE_RDF"] = classes

    # Checar ausência de duplicatas em (TICKER, PERIODO, CD_CONTA)
    dups = work[work.duplicated(subset=["TICKER", "PERIODO", "CD_CONTA"], keep=False)]
    if not dups.empty:
        sample = dups[["TICKER", "PERIODO", "DEMONSTRATIVO", "CD_CONTA"]].head(5).to_dict("records")
        raise ValueError(f"Contas duplicadas encontradas após higienização: {sample}")

    if validar_fail_fast:
        for (ticker, periodo), grp in work.groupby(["TICKER", "PERIODO"]):
            setor = grp["SETOR"].iloc[0]
            counts = grp["CLASSE_RDF"].value_counts().to_dict()

            for req_cls in REQUIRED_CLASSES_BY_SECTOR[setor]:
                qtd = counts.get(req_cls, 0)
                if qtd != 1:
                    raise ValueError(
                        f"Validação fail-fast falhou para {ticker} em {periodo} (setor={setor}): "
                        f"classe obrigatória {req_cls} encontrada {qtd} vez(es) (esperado exatamente 1)."
                    )

            if setor == "banco":
                for forbidden in ("tcc:ShortTermDebt", "tcc:LongTermDebt"):
                    if counts.get(forbidden, 0) != 0:
                        raise ValueError(
                            f"Banco {ticker} em {periodo} recebeu classe industrial proibida {forbidden}."
                        )

    return work


def gerar_arestas_subconta(cd_contas: Sequence[str]) -> List[Tuple[str, str]]:
    """Retorna pares (cd_filha, cd_pai) apenas quando o pai imediato existe no conjunto."""
    code_set = set(cd_contas)
    edges: List[Tuple[str, str]] = []
    for code in sorted(code_set):
        if "." not in code:
            continue
        parent = code.rsplit(".", 1)[0]
        if parent in code_set:
            edges.append((code, parent))
    return edges


def format_decimal_literal(valor: Decimal) -> Literal:
    """Formata Decimal como xsd:decimal em ponto fixo (nunca notação científica)."""
    quantized = valor.quantize(CENT, rounding=ROUND_HALF_UP)
    text = f"{quantized:.2f}"
    if "E" in text or "e" in text:  # pragma: no cover - guarda absoluta
        raise ValueError(f"Notação científica inesperada em xsd:decimal: {text}")
    return Literal(text, datatype=XSD.decimal)


def para_rdf(df_periodo: pd.DataFrame, periodo: str) -> Graph:
    """Converte todas as contas de um trimestre em um rdflib.Graph pronto para serialização."""
    g = bind_prefixes(Graph())
    periodo_compact = periodo.replace("-", "")

    for ticker, grp in df_periodo.groupby("TICKER", sort=True):
        emp_uri = EMP[ticker]

        # 1. Nós de lançamento contábil
        for _, row in grp.sort_values("CD_CONTA").iterrows():
            cd_conta = row["CD_CONTA"]
            lanc_uri = LANC[f"{ticker}-{periodo_compact}-{cd_conta}"]
            classe_key = row["CLASSE_RDF"]

            if classe_key not in CLASS_URI_MAP:
                raise ValueError(f"Classe RDF desconhecida no mapeamento: {classe_key!r}")

            if classe_key == "fibo-fnd-oac-own:ShareholdersEquity":
                # Conforme docs/decisoes.md §4.1: PL é tipado com ambas as classes
                g.add((lanc_uri, RDF.type, TCC.FinancialStatementItem))
                g.add((lanc_uri, RDF.type, FIBO_OWN.ShareholdersEquity))
            else:
                # ShortTermDebt, LongTermDebt, Revenue, NetIncome e FinancialStatementItem
                # NÃO materializamos DebtInstrument nem Income (surgem por inferência OWL!)
                g.add((lanc_uri, RDF.type, CLASS_URI_MAP[classe_key]))

            g.add((lanc_uri, TCC.daEmpresa, emp_uri))
            g.add((lanc_uri, TCC.codigoContaCVM, Literal(cd_conta, datatype=XSD.string)))
            g.add((lanc_uri, SCHEMA.name, Literal(row["DS_CONTA"], datatype=XSD.string)))
            g.add((lanc_uri, TCC.periodoReferencia, Literal(periodo, datatype=XSD.string)))
            g.add((lanc_uri, TCC.valorMonetario, format_decimal_literal(row["VALOR_REAIS"])))

        # 2. Arestas hierárquicas tcc:subContaDe (sem links órfãos)
        for filha, pai in gerar_arestas_subconta(grp["CD_CONTA"].tolist()):
            filha_uri = LANC[f"{ticker}-{periodo_compact}-{filha}"]
            pai_uri = LANC[f"{ticker}-{periodo_compact}-{pai}"]
            g.add((filha_uri, TCC.subContaDe, pai_uri))

    return g


def salvar_turtle(graph: Graph, caminho: Path) -> int:
    """Serializa o grafo em Turtle UTF-8 e valida com re-parse imediato em RDFLib."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    graph.serialize(destination=str(caminho), format="turtle", encoding="utf-8")

    check = Graph()
    check.parse(str(caminho), format="turtle")
    if len(check) != len(graph):
        raise RuntimeError(
            f"Falha na verificação pós-serialização de {caminho}: {len(check)} != {len(graph)}"
        )
    return len(check)


def carregar_ano_higienizado(
    ano: int,
    cd_cvms: Sequence[str],
    extracted_dir: Path = DATA_RAW_CVM_EXTRACTED_DIR,
) -> pd.DataFrame:
    """Executa os 4 filtros CVM para um ano inteiro (ITR + DFP) e retorna BPA+BPP+DRE unificados."""
    def _clean(doc: str, dem: str) -> pd.DataFrame:
        path = extracted_dir / f"{doc.lower()}_cia_aberta_{dem}_{ano}.csv"
        df = ler_csv(path, dem)
        n_raw = len(df)
        df = filtrar_empresas(df, cd_cvms)
        n_emp = len(df)
        df = ultima_versao(df)
        df = so_exercicio_corrente(df)
        df = aplicar_escala(df)
        logger.info(
            "%s %s %d: lidas=%d, recorte=%d, apos_filtros=%d",
            doc,
            dem,
            ano,
            n_raw,
            n_emp,
            len(df),
        )
        return df

    bpa = preparar_balanco(_clean("ITR", "BPA_con"), _clean("DFP", "BPA_con"))
    bpp = preparar_balanco(_clean("ITR", "BPP_con"), _clean("DFP", "BPP_con"))
    dre = dre_trimestral(_clean("ITR", "DRE_con"), _clean("DFP", "DRE_con"), ano=ano)

    return pd.concat([bpa, bpp, dre], ignore_index=True)


def executar_pipeline(
    tickers: Optional[Sequence[str]] = None,
    setores: Optional[Sequence[str]] = None,
    periodos: Optional[Sequence[str]] = None,
    out_dir: Path = OUT_DIR,
    extracted_dir: Path = DATA_RAW_CVM_EXTRACTED_DIR,
) -> Dict[str, Dict[str, object]]:
    """Executa o pipeline CVM -> RDF respeitando filtros de fatiamento vertical."""
    selecionadas = list(COMPANIES)
    if setores:
        setor_set = {s.strip().lower() for s in setores}
        selecionadas = [c for c in selecionadas if c.setor in setor_set]
    if tickers:
        ticker_set = {t.strip().upper() for t in tickers}
        unknown = ticker_set - set(COMPANIES_BY_TICKER.keys())
        if unknown:
            raise ValueError(f"Ticker(s) desconhecido(s): {sorted(unknown)}")
        selecionadas = [c for c in selecionadas if c.ticker in ticker_set]

    if not selecionadas:
        raise ValueError("Nenhuma companhia selecionada pelos filtros informados.")

    periodos_alvo = list(periodos) if periodos else list(PERIODS)
    unknown_p = set(periodos_alvo) - set(PERIODS)
    if unknown_p:
        raise ValueError(f"Período(s) fora da janela D2 (2024-Q1..2025-Q4): {sorted(unknown_p)}")

    anos_necessarios = sorted({int(p.split("-")[0]) for p in periodos_alvo})
    cd_cvms = [c.cd_cvm for c in selecionadas]

    logger.info(
        "Iniciando ETL CVM -> RDF | empresas=%s | periodos=%s",
        [c.ticker for c in selecionadas],
        periodos_alvo,
    )

    dfs_anos = [
        carregar_ano_higienizado(ano, cd_cvms=cd_cvms, extracted_dir=extracted_dir)
        for ano in anos_necessarios
    ]
    df_all = pd.concat(dfs_anos, ignore_index=True)
    df_all = df_all[df_all["PERIODO"].isin(periodos_alvo)].copy()
    df_mapped = mapear_contas(df_all, validar_fail_fast=True)

    summary: Dict[str, Dict[str, object]] = {}
    for periodo in periodos_alvo:
        df_p = df_mapped[df_mapped["PERIODO"] == periodo].copy()
        if df_p.empty:
            raise RuntimeError(f"Nenhum lançamento encontrado para o período {periodo}.")
        g = para_rdf(df_p, periodo=periodo)
        out_path = out_dir / f"itr-{periodo}.ttl"
        triples = salvar_turtle(g, out_path)
        summary[periodo] = {
            "arquivo": str(out_path),
            "empresas": sorted(df_p["TICKER"].unique().tolist()),
            "lancamentos": len(df_p),
            "triplas": triples,
        }
        logger.info(
            "Trimestre %s -> %s (%d lançamentos, %d triplas)",
            periodo,
            out_path.name,
            len(df_p),
            triples,
        )

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="ETL CVM (ITR/DFP) para RDF/Turtle.")
    parser.add_argument(
        "--tickers",
        nargs="+",
        help="Filtrar tickers específicos (ex.: --tickers WEGE3).",
    )
    parser.add_argument(
        "--setores",
        nargs="+",
        choices=["industrial", "banco"],
        help="Filtrar por setor (ex.: --setores industrial).",
    )
    parser.add_argument(
        "--periodos",
        nargs="+",
        help="Filtrar períodos da janela D2 (ex.: --periodos 2025-Q3).",
    )
    args = parser.parse_args()
    executar_pipeline(
        tickers=args.tickers,
        setores=args.setores,
        periodos=args.periodos,
    )


if __name__ == "__main__":
    main()
