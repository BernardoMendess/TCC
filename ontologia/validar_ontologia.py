"""Validador CLI da ontologia leve (ontologia-tcc.ttl) e dos dados mínimos (teste-minimo.ttl)."""

from pathlib import Path
from rdflib import Graph, Namespace, OWL, RDF, RDFS, URIRef

ONTO_DIR = Path(__file__).resolve().parent
ONTO_FILE = ONTO_DIR / "ontologia-tcc.ttl"
TEST_DATA_FILE = ONTO_DIR / "teste-minimo.ttl"

TCC = Namespace("http://tcc.br/onto#")
CONCEITO = Namespace("http://tcc.br/id/conceito/")
FIBO_CB = Namespace("https://spec.edmcouncil.org/fibo/ontology/BE/LegalEntities/CorporateBodies/")
FIBO_FI = Namespace("https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/")
FIBO_OWN = Namespace("https://spec.edmcouncil.org/fibo/ontology/FND/OwnershipAndControl/Ownership/")
SCHEMA = Namespace("https://schema.org/")

EXPECTED_REUSED_CLASSES = {
    FIBO_CB.StockCorporation,
    FIBO_FI.DebtInstrument,
    FIBO_OWN.Income,
    FIBO_OWN.ShareholdersEquity,
    SCHEMA.NewsArticle,
}

EXPECTED_LOCAL_CLASSES = {
    TCC.FinancialStatementItem,
    TCC.ShortTermDebt,
    TCC.LongTermDebt,
    TCC.Revenue,
    TCC.NetIncome,
    TCC.FinancialConcept,
}

EXPECTED_LOCAL_PROPERTIES = {
    TCC.daEmpresa,
    TCC.subContaDe,
    TCC.abordaConceito,
    TCC.conceitoFinanceiro,
    TCC.codigoContaCVM,
    TCC.valorMonetario,
    TCC.periodoReferencia,
    TCC.sentimento,
    TCC.codigoCVM,
}

EXPECTED_CONCEPTS = {
    CONCEITO.Divida,
    CONCEITO.Lucro,
    CONCEITO.Receita,
    CONCEITO.Patrimonio,
}


def validate() -> None:
    g_onto = Graph()
    g_onto.parse(ONTO_FILE, format="turtle")

    g_test = Graph()
    g_test.parse(TEST_DATA_FILE, format="turtle")

    declared_classes = set(g_onto.subjects(RDF.type, OWL.Class))
    obj_props = set(g_onto.subjects(RDF.type, OWL.ObjectProperty))
    dt_props = set(g_onto.subjects(RDF.type, OWL.DatatypeProperty))
    concepts = set(g_onto.subjects(RDF.type, TCC.FinancialConcept))
    imports = list(g_onto.triples((None, OWL.imports, None)))

    # Verificações estruturais
    assert not imports, f"Ontologia leve não deve usar owl:imports: {imports}"
    assert declared_classes == (EXPECTED_REUSED_CLASSES | EXPECTED_LOCAL_CLASSES), (
        f"Conjunto de classes divergente: {declared_classes}"
    )
    assert (obj_props | dt_props) == EXPECTED_LOCAL_PROPERTIES, (
        f"Conjunto de propriedades locais divergente: {obj_props | dt_props}"
    )
    assert concepts == EXPECTED_CONCEPTS, f"Conceitos divergentes: {concepts}"
    assert (TCC.subContaDe, RDF.type, OWL.TransitiveProperty) not in g_onto, (
        "tcc:subContaDe deve permanecer não-transitiva para a Q3."
    )

    # Garantir que teste-minimo.ttl não declara os tipos inferíveis
    assert not list(g_test.subjects(RDF.type, FIBO_FI.DebtInstrument)), (
        "teste-minimo.ttl não deve declarar fibo-fbc-fi-fi:DebtInstrument explicitamente."
    )
    assert not list(g_test.subjects(RDF.type, FIBO_OWN.Income)), (
        "teste-minimo.ttl não deve declarar fibo-fnd-oac-own:Income explicitamente."
    )

    # Garantir que não há IRIs http://schema.org ou módulos FIBO depreciados
    for graph_name, graph in [("ontologia-tcc.ttl", g_onto), ("teste-minimo.ttl", g_test)]:
        for s, p, o in graph:
            for term in (s, p, o):
                if isinstance(term, URIRef):
                    uri_str = str(term)
                    assert not uri_str.startswith("http://schema.org/"), (
                        f"Use https://schema.org/ em {graph_name}: {uri_str}"
                    )
                    assert "FND/Accounting/AccountingEquity/" not in uri_str, (
                        f"Módulo FIBO depreciado em {graph_name}: {uri_str}"
                    )

    print("=== Validação da Ontologia TCC ===")
    print(f"ontologia-tcc.ttl : {len(g_onto)} triplas")
    print(f"  Classes totais  : {len(declared_classes)} (5 reusadas + 6 locais)")
    print(f"  Props locais    : {len(obj_props) + len(dt_props)} ({len(obj_props)} Object + {len(dt_props)} Datatype)")
    print(f"  Conceitos       : {len(concepts)}")
    print(f"  owl:imports     : {len(imports)}")
    print(f"teste-minimo.ttl  : {len(g_test)} triplas")
    print(f"  União combinada : {len(g_onto + g_test)} triplas")
    print("Status: OK — todas as invariantes satisfeitas.")


if __name__ == "__main__":
    validate()
