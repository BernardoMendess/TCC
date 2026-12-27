"""Geração da amostra estratificada de 50 manchetes e cálculo de métricas do léxico.

Uso:
    # 1. Gerar amostra estratificada (10 manchetes x 5 empresas = 50, seed=42)
    python -m etl.avaliar_lexico gerar-amostra

    # 2. Calcular acurácia, precisão/revocação/F1 e matriz de confusão após rotulagem manual
    python -m etl.avaliar_lexico calcular-metricas
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Set

from rdflib import Graph, RDF

from etl.config import (
    COMPANIES,
    DOCS_EVIDENCIAS_DIR,
    OUT_DIR,
    SCHEMA,
    TCC,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("etl.avaliar_lexico")

DEFAULT_SAMPLE_PATH = DOCS_EVIDENCIAS_DIR / "amostra_50_manchetes.csv"
CLASSES_SENT = ("Positivo", "Neutro", "Negativo")


def gerar_amostra(
    noticias_ttl: Path = OUT_DIR / "noticias.ttl",
    out_csv: Path = DEFAULT_SAMPLE_PATH,
    por_empresa: int = 10,
    seed: int = 42,
) -> Path:
    """Sorteia amostra estratificada (seed fixa) a partir de out/noticias.ttl."""
    g = Graph()
    g.parse(str(noticias_ttl), format="turtle")

    by_ticker: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    for subj in sorted(g.subjects(RDF.type, SCHEMA.NewsArticle), key=str):
        emp_uri = str(g.value(subj, SCHEMA.about))
        ticker = emp_uri.rsplit("/", 1)[-1]
        titulo = str(g.value(subj, SCHEMA.name))
        data = str(g.value(subj, SCHEMA.datePublished))
        sent = str(g.value(subj, TCC.sentimento))
        temas = sorted(str(o).rsplit("/", 1)[-1] for o in g.objects(subj, TCC.abordaConceito))
        by_ticker[ticker].append(
            {
                "iri": str(subj),
                "ticker": ticker,
                "data_publicacao": data,
                "titulo": titulo,
                "temas_auto": ";".join(temas),
                "sentimento_auto": sent,
            }
        )

    rng = random.Random(seed)
    amostra: List[Dict[str, str]] = []
    idx = 1
    for comp in COMPANIES:
        pool = list(by_ticker.get(comp.ticker, []))
        rng.shuffle(pool)
        selecionados = pool[:por_empresa]
        for item in selecionados:
            amostra.append(
                {
                    "id": f"M{idx:02d}",
                    "ticker": item["ticker"],
                    "data_publicacao": item["data_publicacao"],
                    "titulo": item["titulo"],
                    "temas_auto": item["temas_auto"],
                    "sentimento_auto": item["sentimento_auto"],
                    "temas_manual": "",
                    "sentimento_manual": "",
                    "observacao": "",
                }
            )
            idx += 1

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "id",
        "ticker",
        "data_publicacao",
        "titulo",
        "temas_auto",
        "sentimento_auto",
        "temas_manual",
        "sentimento_manual",
        "observacao",
    ]
    with out_csv.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(amostra)

    logger.info("Amostra estratificada salva em %s (%d manchetes, seed=%d)", out_csv, len(amostra), seed)
    return out_csv


def _parse_temas(raw: str) -> Set[str]:
    return {t.strip() for t in str(raw or "").split(";") if t.strip()}


def calcular_metricas(csv_path: Path = DEFAULT_SAMPLE_PATH) -> Dict[str, object]:
    """Calcula acurácia, precisão/revocação/F1, matriz de confusão e concordância temática."""
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))

    labeled = [r for r in rows if r.get("sentimento_manual", "").strip()]
    if not labeled:
        raise ValueError(
            f"Nenhuma linha com 'sentimento_manual' preenchido em {csv_path}. "
            "Preencha os rótulos manuais antes de calcular as métricas."
        )

    matrix: Dict[str, Counter[str]] = {c: Counter() for c in CLASSES_SENT}
    corretos = 0
    for r in labeled:
        gold = r["sentimento_manual"].strip()
        pred = r["sentimento_auto"].strip()
        if gold not in CLASSES_SENT:
            raise ValueError(f"Rótulo manual inválido na linha {r['id']}: {gold!r}")
        matrix[gold][pred] += 1
        if gold == pred:
            corretos += 1

    total = len(labeled)
    acuracia = corretos / total

    por_classe: Dict[str, Dict[str, float]] = {}
    f1s: List[float] = []
    for cls in CLASSES_SENT:
        tp = matrix[cls][cls]
        fp = sum(matrix[g][cls] for g in CLASSES_SENT if g != cls)
        fn = sum(matrix[cls][p] for p in CLASSES_SENT if p != cls)
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        f1s.append(f1)
        por_classe[cls] = {
            "suporte": tp + fn,
            "precisao": round(prec, 4),
            "revocacao": round(rec, 4),
            "f1": round(f1, 4),
        }

    # Avaliação temática (se preenchida)
    temas_labeled = [r for r in labeled if "temas_manual" in r and r.get("observacao") is not None]
    tema_exact = 0
    tema_jaccards: List[float] = []
    temas_avaliados = 0
    for r in temas_labeled:
        # Só contabiliza tema se coluna temas_manual estiver preenchida ou explicitamente marcada como 'Nenhum'
        raw_tm = r.get("temas_manual", "").strip()
        if not raw_tm:
            continue
        temas_avaliados += 1
        gold_t = set() if raw_tm.lower() == "nenhum" else _parse_temas(raw_tm)
        pred_t = _parse_temas(r.get("temas_auto", ""))
        if gold_t == pred_t:
            tema_exact += 1
        union = gold_t | pred_t
        tema_jaccards.append(1.0 if not union else len(gold_t & pred_t) / len(union))

    result: Dict[str, object] = {
        "total_rotuladas": total,
        "acertos_sentimento": corretos,
        "acuracia_sentimento": round(acuracia, 4),
        "macro_f1": round(sum(f1s) / len(f1s), 4),
        "por_classe": por_classe,
        "matriz_confusao": {g: {p: matrix[g][p] for p in CLASSES_SENT} for g in CLASSES_SENT},
        "temas_avaliados": temas_avaliados,
        "tema_exato": round(tema_exact / temas_avaliados, 4) if temas_avaliados else None,
        "tema_jaccard_medio": round(sum(tema_jaccards) / temas_avaliados, 4) if temas_avaliados else None,
    }

    print(f"Total avaliado: {total} | Acurácia sentimento: {acuracia * 100:.1f}% ({corretos}/{total}) | Macro-F1: {result['macro_f1']:.4f}")
    print("\n| Real \\ Predito | Positivo | Neutro | Negativo |")
    print("| :-- | --: | --: | --: |")
    for g in CLASSES_SENT:
        print(f"| **{g}** | {matrix[g]['Positivo']} | {matrix[g]['Neutro']} | {matrix[g]['Negativo']} |")
    print("\n| Classe | Suporte | Precisão | Revocação | F1 |")
    print("| :-- | --: | --: | --: | --: |")
    for cls in CLASSES_SENT:
        m = por_classe[cls]
        print(f"| {cls} | {m['suporte']} | {m['precisao']:.2%} | {m['revocacao']:.2%} | {m['f1']:.2%} |")
    if temas_avaliados:
        print(
            f"\nTemas ({temas_avaliados} manchetes): exatidão={result['tema_exato']:.2%}, "
            f"Jaccard médio={result['tema_jaccard_medio']:.2%}"
        )

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Avaliação manual da amostra de 50 manchetes.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_gen = sub.add_parser("gerar-amostra", help="Gera amostra estratificada de 50 manchetes.")
    p_gen.add_argument("--por-empresa", type=int, default=10)
    p_gen.add_argument("--seed", type=int, default=42)
    p_gen.add_argument("--out", type=Path, default=DEFAULT_SAMPLE_PATH)

    p_met = sub.add_parser("calcular-metricas", help="Calcula métricas sobre o CSV rotulado.")
    p_met.add_argument("--csv", type=Path, default=DEFAULT_SAMPLE_PATH)
    p_met.add_argument("--out-json", type=Path)

    args = parser.parse_args()
    if args.cmd == "gerar-amostra":
        gerar_amostra(out_csv=args.out, por_empresa=args.por_empresa, seed=args.seed)
    elif args.cmd == "calcular-metricas":
        res = calcular_metricas(csv_path=args.csv)
        if args.out_json:
            args.out_json.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
