"""Testes automatizados (pytest) da ontologia leve e do conjunto mínimo de teste."""

from decimal import Decimal
from pathlib import Path

from rdflib import Graph, Namespace, OWL, RDF, RDFS, URIRef

ONTO_DIR = Path(__file__).resolve().parent
ONTO_FILE = ONTO_DIR / "ontologia-tcc.ttl"
TEST_DATA_FILE = ONTO_DIR / "teste-minimo.ttl"

TCC = Namespace("http://tcc.br/onto#")
EMP = Namespace("http://tcc.br/id/empresa/")
LANC = Namespace("http://tcc.br/id/lancamento/")
CONCEITO = Namespace("http://tcc.br/id/conceito/")
WD = Namespace("http://www.wikidata.org/entity/")
FIBO_CB = Namespace("https://spec.edmcouncil.org/fibo/ontology/BE/LegalEntities/CorporateBodies/")
FIBO_FI = Namespace("https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/")
FIBO_OWN = Namespace("https://spec.edmcouncil.org/fibo/ontology/FND/OwnershipAndControl/Ownership/")
SCHEMA = Namespace("https://schema.org/")


def _load(path: Path) -> Graph:
    g = Graph()
    g.parse(path, format="turtle")
    return g


def test_parse_ontologia_e_dados_minimos():
    g_onto = _load(ONTO_FILE)
    g_test = _load(TEST_DATA_FILE)
    assert len(g_onto) > 0
    assert len(g_test) > 0


def test_ontologia_leve_sem_owl_imports():
    g = _load(ONTO_FILE)
    assert list(g.triples((None, OWL.imports, None))) == []
    assert (URIRef("http://tcc.br/onto"), RDF.type, OWL.Ontology) in g


def test_contagem_vocabulario_congelado():
    g = _load(ONTO_FILE)
    classes = set(g.subjects(RDF.type, OWL.Class))
    obj_props = set(g.subjects(RDF.type, OWL.ObjectProperty))
    dt_props = set(g.subjects(RDF.type, OWL.DatatypeProperty))
    concepts = set(g.subjects(RDF.type, TCC.FinancialConcept))

    assert len(classes) == 11
    assert len(obj_props | dt_props) == 9
    assert len(obj_props) == 4
    assert len(dt_props) == 5
    assert concepts == {CONCEITO.Divida, CONCEITO.Lucro, CONCEITO.Receita, CONCEITO.Patrimonio}


def test_alinhamentos_subclassof_fibo():
    g = _load(ONTO_FILE)
    assert (TCC.ShortTermDebt, RDFS.subClassOf, FIBO_FI.DebtInstrument) in g
    assert (TCC.LongTermDebt, RDFS.subClassOf, FIBO_FI.DebtInstrument) in g
    assert (TCC.ShortTermDebt, RDFS.subClassOf, TCC.FinancialStatementItem) in g
    assert (TCC.LongTermDebt, RDFS.subClassOf, TCC.FinancialStatementItem) in g
    assert (TCC.Revenue, RDFS.subClassOf, TCC.FinancialStatementItem) in g
    assert (TCC.NetIncome, RDFS.subClassOf, FIBO_OWN.Income) in g
    assert (TCC.NetIncome, RDFS.subClassOf, TCC.FinancialStatementItem) in g


def test_subconta_nao_transitiva():
    g = _load(ONTO_FILE)
    assert (TCC.subContaDe, RDF.type, OWL.TransitiveProperty) not in g


def test_sem_modulos_depreciados_ou_schema_http():
    for path in (ONTO_FILE, TEST_DATA_FILE):
        g = _load(path)
        for s, p, o in g:
            for term in (s, p, o):
                if isinstance(term, URIRef):
                    uri = str(term)
                    assert not uri.startswith("http://schema.org/"), uri
                    assert not uri.startswith("https://www.wikidata.org/"), uri
                    assert "FND/Accounting/AccountingEquity/" not in uri, uri


def test_teste_minimo_exige_inferencia_e_evita_dupla_contagem():
    g = _load(TEST_DATA_FILE)
    assert list(g.subjects(RDF.type, FIBO_FI.DebtInstrument)) == []
    assert list(g.subjects(RDF.type, FIBO_OWN.Income)) == []
    assert (EMP.WEGE3, OWL.sameAs, WD.Q634794) in g

    # Soma esperada de ShortTermDebt + LongTermDebt = 350.50 (sem a subconta 2.01.04.01)
    debt_items = list(g.subjects(RDF.type, TCC.ShortTermDebt)) + list(
        g.subjects(RDF.type, TCC.LongTermDebt)
    )
    assert len(debt_items) == 2
    total = sum(Decimal(str(g.value(item, TCC.valorMonetario))) for item in debt_items)
    assert total == Decimal("350.50")

    # Subconta existe e aponta para o pai, mas não é ShortTermDebt
    sub = LANC["WEGE3-2025Q3-2.01.04.01"]
    assert (sub, RDF.type, TCC.FinancialStatementItem) in g
    assert (sub, RDF.type, TCC.ShortTermDebt) not in g
    assert (sub, TCC.subContaDe, LANC["WEGE3-2025Q3-2.01.04"]) in g
