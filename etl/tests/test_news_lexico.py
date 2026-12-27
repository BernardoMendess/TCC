"""Testes unitários do léxico financeiro, classificação de notícias RSS e validação de out/noticias.ttl."""

from collections import Counter

from rdflib import Graph, Literal, RDF, URIRef
from rdflib.namespace import XSD as _XSD

from etl.config import (
    COMPANIES_BY_TICKER,
    CONCEPT_URI_MAP,
    EMP,
    LEXICO_PATH,
    OUT_DIR,
    SCHEMA,
    TCC,
    TEMAS_PATH,
)
from etl.news_to_rdf import (
    artigos_para_rdf,
    carregar_lexico,
    carregar_temas,
    classificar_sentimento,
    classificar_temas,
    gerar_iri_noticia,
    limpar_titulo,
)


def test_limpar_titulo_remove_sufixo_veiculo():
    limpo, veiculo = limpar_titulo("WEG reporta lucro recorde no trimestre - InfoMoney")
    assert limpo == "WEG reporta lucro recorde no trimestre"
    assert veiculo == "InfoMoney"

    sem_veiculo, v2 = limpar_titulo("Petrobras anuncia novo plano estratégico")
    assert sem_veiculo == "Petrobras anuncia novo plano estratégico"
    assert v2 == ""


def test_lexico_curado_tamanho_equilibrio_e_divida_neutra():
    bigrams, unigrams = carregar_lexico(LEXICO_PATH)
    total = len(bigrams) + len(unigrams)
    assert total >= 140
    # Palavra contábil "divida" isolada NÃO deve ser negativa no léxico unigrama
    assert "divida" not in unigrams
    # Mas bigramas direcionais sobre dívida devem existir com polaridades opostas
    assert bigrams[("reducao", "da", "divida")] == 1
    assert bigrams[("aumento", "da", "divida")] == -1


def test_classificar_sentimento_sem_stemming_bigramas_e_negacao():
    bigrams, unigrams = carregar_lexico(LEXICO_PATH)

    sent_pos, score_pos, _ = classificar_sentimento("WEG registra lucro recorde e forte crescimento", bigrams, unigrams)
    assert sent_pos == "Positivo" and score_pos > 0

    sent_div_pos, score_div_pos, _ = classificar_sentimento("Petrobras anuncia queda da dívida no trimestre", bigrams, unigrams)
    assert sent_div_pos == "Positivo" and score_div_pos > 0

    sent_div_neg, score_div_neg, _ = classificar_sentimento("Aumento da dívida preocupa investidores", bigrams, unigrams)
    assert sent_div_neg == "Negativo" and score_div_neg < 0

    sent_neg_inv, score_neg_inv, _ = classificar_sentimento("Empresa afirma que não houve prejuízo no período", bigrams, unigrams)
    assert sent_neg_inv == "Positivo" and score_neg_inv > 0

    sent_neutro, score_neutro, _ = classificar_sentimento("Vale divulga balanço com detalhes sobre dívida", bigrams, unigrams)
    assert sent_neutro == "Neutro" and score_neutro == 0


def test_classificar_temas_multiplos_e_sem_tema():
    rules = carregar_temas(TEMAS_PATH)
    assert classificar_temas("Petrobras reduz dívida e anuncia dividendos após lucro no 3T25", rules) == [
        "Divida",
        "Lucro",
        "Patrimonio",
    ]
    assert classificar_temas("Receita líquida da WEG cresce em exportações", rules) == ["Receita"]
    assert classificar_temas("Receita Federal e Petrobras firmam acordo fiscal", rules) == []
    assert classificar_temas("Empresa inaugura centro cultural em São Paulo", rules) == []


def test_iri_noticia_deterministica_e_escape_turtle():
    iri1 = gerar_iri_noticia("WEGE3", "WEG anuncia 'lucro' \"recorde\"")
    iri2 = gerar_iri_noticia("wege3", "WEG   anuncia 'lucro' \"recorde\"")
    assert iri1 == iri2

    artigos = [
        {
            "iri": str(iri1),
            "ticker": "WEGE3",
            "titulo": 'WEG anuncia "lucro"\ncom aspas e quebra',
            "url": "https://news.google.com/rss/articles/exemplo123",
            "data_publicacao": "2026-12-26",
            "sentimento": "Positivo",
            "temas": ["Lucro"],
        }
    ]
    g = artigos_para_rdf(artigos)
    ttl = g.serialize(format="turtle")
    g2 = Graph()
    g2.parse(data=ttl, format="turtle")
    assert len(g2) == len(g)


def test_out_noticias_ttl_valido_e_conforme_ontologia():
    path = OUT_DIR / "noticias.ttl"
    assert path.is_file(), f"Arquivo de notícias ausente: {path}"
    g = Graph()
    g.parse(str(path), format="turtle")

    articles = list(g.subjects(RDF.type, SCHEMA.NewsArticle))
    assert 20 <= len(articles) <= 100

    valid_emps = {EMP[t] for t in COMPANIES_BY_TICKER}
    valid_concepts = set(CONCEPT_URI_MAP.values())
    valid_sents = {"Positivo", "Negativo", "Neutro"}
    per_emp: Counter[URIRef] = Counter()

    for art in articles:
        emp = g.value(art, SCHEMA.about)
        assert emp in valid_emps
        per_emp[emp] += 1

        title = g.value(art, SCHEMA.name)
        assert isinstance(title, Literal) and len(str(title)) > 0

        url = g.value(art, SCHEMA.url)
        assert isinstance(url, URIRef)

        dt = g.value(art, SCHEMA.datePublished)
        assert isinstance(dt, Literal) and dt.datatype == _XSD.date

        sent = g.value(art, TCC.sentimento)
        assert str(sent) in valid_sents

        for conceito in g.objects(art, TCC.abordaConceito):
            assert conceito in valid_concepts

    # Todas as 5 empresas cobertas e no máximo 20 notícias por empresa
    assert set(per_emp.keys()) == valid_emps
    for emp, cnt in per_emp.items():
        assert 1 <= cnt <= 20, f"{emp} possui {cnt} notícias"
