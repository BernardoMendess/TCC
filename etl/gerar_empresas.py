"""Gera o artefato RDF das 5 companhias da B3 com owl:sameAs verificados (out/empresas.ttl).

Named Graph de destino no Fuseki: http://tcc.br/graph/empresas

Uso:
    python -m etl.gerar_empresas
"""

from __future__ import annotations

import logging
from pathlib import Path

from rdflib import Graph, Literal, OWL, RDF, XSD

from etl.config import (
    COMPANIES,
    EMP,
    FIBO_CB,
    OUT_DIR,
    SCHEMA,
    TCC,
    WD,
    bind_prefixes,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("etl.gerar_empresas")


def build_empresas_graph() -> Graph:
    """Constrói o grafo RDFLib das 5 companhias verificadas no Bloco 0."""
    g = bind_prefixes(Graph())

    for comp in COMPANIES:
        emp_uri = EMP[comp.ticker]
        wd_uri = WD[comp.wikidata_qid]
        g.add((emp_uri, RDF.type, FIBO_CB.StockCorporation))
        g.add((emp_uri, SCHEMA.name, Literal(comp.nome, datatype=XSD.string)))
        g.add((emp_uri, TCC.codigoCVM, Literal(comp.cd_cvm, datatype=XSD.string)))
        g.add((emp_uri, OWL.sameAs, wd_uri))

    return g


def save_empresas(output_path: Path | None = None) -> Path:
    """Serializa out/empresas.ttl e valida o Turtle gerado via re-parse RDFLib."""
    dest = output_path or (OUT_DIR / "empresas.ttl")
    dest.parent.mkdir(parents=True, exist_ok=True)

    g = build_empresas_graph()
    g.serialize(destination=str(dest), format="turtle", encoding="utf-8")

    # Validação imediata de sintaxe Turtle
    check = Graph()
    check.parse(str(dest), format="turtle")
    if len(check) != len(g):
        raise RuntimeError(f"Contagem divergente ao re-parsear {dest}: {len(check)} != {len(g)}")

    logger.info("Gerado %s (%d empresas, %d triplas)", dest, len(COMPANIES), len(check))
    return dest


if __name__ == "__main__":
    save_empresas()
