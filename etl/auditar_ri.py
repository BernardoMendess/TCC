"""Consulta e audita indicadores contábeis no Fuseki (/financas/sparql) para conferência de RI.

Uso:
    python -m etl.auditar_ri --tickers WEGE3 --periodos 2025-Q3
    python -m etl.auditar_ri
"""

from __future__ import annotations

import argparse
import json
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import requests

from etl.config import FUSEKI_DATASET_INF, FUSEKI_PUBLIC_URL, PERIODS


def consultar_indicadores(
    tickers: Optional[Sequence[str]] = None,
    periodos: Optional[Sequence[str]] = None,
) -> List[Dict[str, object]]:
    """Consulta Dívida Bruta inferida, PL, Receita, Lucro Consolidado e Controladores no Fuseki."""
    endpoint = f"{FUSEKI_PUBLIC_URL}/{FUSEKI_DATASET_INF}/sparql"

    query = """
    PREFIX tcc: <http://tcc.br/onto#>
    PREFIX emp: <http://tcc.br/id/empresa/>
    PREFIX schema: <https://schema.org/>
    PREFIX fibo-cb: <https://spec.edmcouncil.org/fibo/ontology/BE/LegalEntities/CorporateBodies/>
    PREFIX fibo-fi: <https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/>
    PREFIX fibo-own: <https://spec.edmcouncil.org/fibo/ontology/FND/OwnershipAndControl/Ownership/>

    SELECT ?emp ?periodo ?dividaBruta ?qtdDivida ?patrimonioLiquido ?receita ?lucroConsolidado ?lucroControladores
    WHERE {
      ?emp a fibo-cb:StockCorporation .
      ?recItem a tcc:Revenue ;
               tcc:daEmpresa ?emp ;
               tcc:periodoReferencia ?periodo ;
               tcc:valorMonetario ?receita .
      OPTIONAL {
        # Subquery isolada: impede que OPTIONALs externos multipliquem linhas do SUM
        SELECT ?emp ?periodo (SUM(?divVal) AS ?dividaBruta) (COUNT(DISTINCT ?divItem) AS ?qtdDivida)
        WHERE {
          ?divItem a fibo-fi:DebtInstrument ;
                   tcc:daEmpresa ?emp ;
                   tcc:periodoReferencia ?periodo ;
                   tcc:valorMonetario ?divVal .
        }
        GROUP BY ?emp ?periodo
      }
      OPTIONAL {
        ?plItem a fibo-own:ShareholdersEquity ;
                tcc:daEmpresa ?emp ;
                tcc:periodoReferencia ?periodo ;
                tcc:valorMonetario ?patrimonioLiquido .
      }
      OPTIONAL {
        ?lucItem a fibo-own:Income ;
                 tcc:daEmpresa ?emp ;
                 tcc:periodoReferencia ?periodo ;
                 tcc:valorMonetario ?lucroConsolidado .
        OPTIONAL {
          ?ctrlItem tcc:subContaDe ?lucItem ;
                    schema:name ?ctrlNome ;
                    tcc:valorMonetario ?lucroControladores .
          FILTER(
            CONTAINS(LCASE(STR(?ctrlNome)), "controlador") &&
            !CONTAINS(LCASE(STR(?ctrlNome)), "não") &&
            !CONTAINS(LCASE(STR(?ctrlNome)), "nao")
          )
        }
      }
    }
    ORDER BY ?emp ?periodo
    """

    resp = requests.post(
        endpoint,
        data={"query": query},
        headers={"Accept": "application/sparql-results+json"},
        timeout=60,
    )
    resp.raise_for_status()
    bindings = resp.json()["results"]["bindings"]

    ticker_filter = {t.upper() for t in tickers} if tickers else None
    periodo_filter = set(periodos) if periodos else set(PERIODS)

    rows: List[Dict[str, object]] = []
    for b in bindings:
        ticker = b["emp"]["value"].rsplit("/", 1)[-1]
        periodo = b["periodo"]["value"]
        if ticker_filter and ticker not in ticker_filter:
            continue
        if periodo not in periodo_filter:
            continue

        def _dec(key: str) -> Optional[str]:
            if key not in b:
                return None
            return str(Decimal(b[key]["value"]).quantize(Decimal("0.01")))

        qtd_div = int(b["qtdDivida"]["value"]) if "qtdDivida" in b else 0
        rows.append(
            {
                "ticker": ticker,
                "periodo": periodo,
                "qtd_debt_instrument": qtd_div,
                "divida_bruta": _dec("dividaBruta") if qtd_div > 0 else None,
                "patrimonio_liquido": _dec("patrimonioLiquido"),
                "receita": _dec("receita"),
                "lucro_consolidado": _dec("lucroConsolidado"),
                "lucro_controladores": _dec("lucroControladores"),
            }
        )
    return rows


def _fmt_mi(val: Optional[str]) -> str:
    if val is None:
        return "N/A"
    mi = Decimal(val) / Decimal("1000000")
    return f"{mi:,.2f}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Audita indicadores no Fuseki para conferência de RI.")
    parser.add_argument("--tickers", nargs="+")
    parser.add_argument("--periodos", nargs="+")
    parser.add_argument("--out-json", type=Path)
    args = parser.parse_args()

    rows = consultar_indicadores(tickers=args.tickers, periodos=args.periodos)
    print(
        f"{'Ticker':<7} | {'Periodo':<7} | {'#Debt':>5} | {'Divida Bruta (R$M)':>18} | "
        f"{'PL (R$M)':>14} | {'Receita (R$M)':>14} | {'Lucro Cons (R$M)':>16} | {'Control. (R$M)':>14}"
    )
    print("-" * 112)
    for r in rows:
        print(
            f"{r['ticker']:<7} | {r['periodo']:<7} | {r['qtd_debt_instrument']:>5} | "
            f"{_fmt_mi(r['divida_bruta']):>18} | {_fmt_mi(r['patrimonio_liquido']):>14} | "
            f"{_fmt_mi(r['receita']):>14} | {_fmt_mi(r['lucro_consolidado']):>16} | "
            f"{_fmt_mi(r['lucro_controladores']):>14}"
        )

    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
