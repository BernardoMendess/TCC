"""Serialização JSON-LD 1.1 e contexto semântico oficial da API (Bloco 4).

O dicionário `JSONLD_CONTEXT` é a fonte única da verdade servida em `GET /context.jsonld`
e embutida nas respostas JSON-LD, permitindo:
- consumo simples como JSON comum pelo front-end Next.js (Tela 1 — Modo A);
- validação e parsing direto em triplas RDF via RDFLib (`format="json-ld"`) 100% offline
  e no JSON-LD Playground público sem depender de resolução HTTP em `localhost`.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional

from etl.config import COMPANIES, CompanyConfig, PERIODS

# ------------------------------------------------------------------------------
# Contexto JSON-LD 1.1 oficial do TCC (alinhado a ontologia/ontologia-tcc.ttl)
# ------------------------------------------------------------------------------
JSONLD_CONTEXT: Dict[str, Any] = {
    "tcc": "http://tcc.br/onto#",
    "emp": "http://tcc.br/id/empresa/",
    "lanc": "http://tcc.br/id/lancamento/",
    "noticia": "http://tcc.br/id/noticia/",
    "conceito": "http://tcc.br/id/conceito/",
    "schema": "https://schema.org/",
    "fibo-be-le-cb": "https://spec.edmcouncil.org/fibo/ontology/BE/LegalEntities/CorporateBodies/",
    "fibo-fbc-fi-fi": "https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/",
    "fibo-fnd-oac-own": "https://spec.edmcouncil.org/fibo/ontology/FND/OwnershipAndControl/Ownership/",
    "owl": "http://www.w3.org/2002/07/owl#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "wd": "http://www.wikidata.org/entity/",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
    # Propriedades canônicas reusadas e locais da ontologia
    "name": "schema:name",
    "url": {"@id": "schema:url", "@type": "@id"},
    "datePublished": {"@id": "schema:datePublished", "@type": "xsd:date"},
    "about": {"@id": "schema:about", "@type": "@id"},
    "sameAs": {"@id": "owl:sameAs", "@type": "@id"},
    "codigoCVM": "tcc:codigoCVM",
    "codigoContaCVM": "tcc:codigoContaCVM",
    "periodoReferencia": "tcc:periodoReferencia",
    "valorMonetario": {"@id": "tcc:valorMonetario", "@type": "xsd:decimal"},
    "sentimento": "tcc:sentimento",
    "abordaConceito": {"@id": "tcc:abordaConceito", "@type": "@id"},
    "daEmpresa": {"@id": "tcc:daEmpresa", "@type": "@id"},
    "subContaDe": {"@id": "tcc:subContaDe", "@type": "@id"},
    # Termos estruturados de resposta da API (ancorados no namespace tcc:)
    "ticker": "tcc:ticker",
    "nomeCurto": "tcc:nomeCurto",
    "setor": "tcc:setor",
    "dividaBruta": {"@id": "tcc:dividaBruta", "@type": "xsd:decimal"},
    "patrimonioLiquido": {"@id": "tcc:patrimonioLiquido", "@type": "xsd:decimal"},
    "receita": {"@id": "tcc:receita", "@type": "xsd:decimal"},
    "lucroLiquido": {"@id": "tcc:lucroLiquido", "@type": "xsd:decimal"},
    "valorIndicador": {"@id": "tcc:valorIndicador", "@type": "xsd:decimal"},
    "qtdInstrumentosDivida": {"@id": "tcc:qtdInstrumentosDivida", "@type": "xsd:integer"},
    "profundidade": {"@id": "tcc:profundidade", "@type": "xsd:integer"},
    "sedes": "tcc:sedes",
    "setoresWikidata": "tcc:setoresWikidata",
    "ceos": "tcc:ceos",
    "subsidiarias": "tcc:subsidiarias",
    "indicadores": "tcc:indicadores",
    "serie": "tcc:serieTrimestral",
    "noticias": "tcc:noticias",
    "contas": "tcc:subcontas",
    "empresas": "tcc:empresas",
}

TEMPORAL_MISMATCH_NOTE = (
    "Integração semântica por empresa e conceito financeiro (Decisão §2.2 / Ameaça A1): "
    "os demonstrativos CVM cobrem a janela 1T24–4T25 e as notícias refletem a coleta RSS recente."
)


def _to_number(raw: Optional[str]) -> Optional[float]:
    """Converte literal numérico SPARQL para float com precisão de 2 casas decimais."""
    if raw is None or raw == "":
        return None
    try:
        dec = Decimal(raw).quantize(Decimal("0.01"))
        return float(dec)
    except (InvalidOperation, ValueError):
        return None


def _to_int(raw: Optional[str], default: int = 0) -> int:
    if raw is None or raw == "":
        return default
    try:
        return int(Decimal(raw))
    except (InvalidOperation, ValueError):
        return default


def _split_concat(raw: Optional[str]) -> List[str]:
    """Converte string agregada via GROUP_CONCAT (`, `) em lista ordenada limpa."""
    if not raw or not raw.strip():
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _company_id(company: CompanyConfig, iri_base: str = "http://tcc.br/") -> str:
    return f"{iri_base.rstrip('/')}/id/empresa/{company.ticker}"


def _wikidata_uri(company: CompanyConfig) -> str:
    return f"http://www.wikidata.org/entity/{company.wikidata_qid}"


def _format_indicator_row(company: CompanyConfig, row: Optional[Dict[str, Optional[str]]], periodo: str) -> Dict[str, Any]:
    is_bank = company.setor == "banco"
    divida = _to_number(row.get("dividaBruta")) if row else None
    qtd_div = _to_int(row.get("qtdInstrumentosDivida"), 0) if row else 0
    return {
        "@type": "tcc:FinancialStatementItem",
        "periodoReferencia": (row.get("periodo") if row and row.get("periodo") else periodo),
        "qtdInstrumentosDivida": qtd_div,
        "dividaBruta": None if is_bank else divida,
        "dividaBrutaAplicavel": not is_bank,
        "observacaoDivida": (
            "N/A (instituição financeira — D1/§2.1)"
            if is_bank
            else "Inferida via fibo-fbc-fi-fi:DebtInstrument (ShortTermDebt + LongTermDebt)"
        ),
        "patrimonioLiquido": _to_number(row.get("patrimonioLiquido")) if row else None,
        "receita": _to_number(row.get("receita")) if row else None,
        "lucroLiquido": _to_number(row.get("lucroLiquido")) if row else None,
    }


def _format_news_rows(company: CompanyConfig, rows: List[Dict[str, Optional[str]]], iri_base: str) -> List[Dict[str, Any]]:
    emp_iri = _company_id(company, iri_base)
    items: List[Dict[str, Any]] = []
    for r in rows:
        conceito_uri = r.get("conceito") or ""
        conceito_slug = conceito_uri.rsplit("/", 1)[-1] if conceito_uri else ""
        item: Dict[str, Any] = {
            "@id": r.get("noticia") or "",
            "@type": "schema:NewsArticle",
            "about": emp_iri,
            "name": r.get("titulo") or "",
            "sentimento": r.get("sentimento") or "Neutro",
            "datePublished": r.get("dataPublicacao") or None,
            "url": r.get("url") or None,
            "abordaConceito": conceito_uri or None,
            "conceitoCodigo": conceito_slug,
            "conceitoRotulo": r.get("rotuloConceito") or conceito_slug,
            "periodoAncora": r.get("periodoAncora") or None,
            "valorIndicador": _to_number(r.get("valorIndicador")),
        }
        items.append(item)
    return items


def build_context_document() -> Dict[str, Any]:
    """Retorna o documento estático servido em `GET /context.jsonld`."""
    return {"@context": JSONLD_CONTEXT}


def build_ativos_jsonld(iri_base: str = "http://tcc.br/") -> Dict[str, Any]:
    """Constrói catálogo JSON-LD das 5 companhias da B3."""
    return {
        "@context": JSONLD_CONTEXT,
        "@id": f"{iri_base.rstrip('/')}/id/empresa/",
        "@type": "schema:ItemList",
        "periodosDisponiveis": list(PERIODS),
        "empresas": [
            {
                "@id": _company_id(c, iri_base),
                "@type": "fibo-be-le-cb:StockCorporation",
                "ticker": c.ticker,
                "name": c.nome,
                "nomeCurto": c.nome_curto,
                "setor": c.setor,
                "codigoCVM": c.cd_cvm,
                "sameAs": _wikidata_uri(c),
                "coolUri": f"/id/empresa/{c.ticker}",
            }
            for c in COMPANIES
        ],
    }


def build_resumo_jsonld(
    company: CompanyConfig,
    q1_rows: List[Dict[str, Optional[str]]],
    q2_rows: List[Dict[str, Optional[str]]],
    periodo: str,
    iri_base: str = "http://tcc.br/",
) -> Dict[str, Any]:
    """Constrói resposta JSON-LD de `GET /api/ativo/{ticker}/resumo` (Q1 último tri + Q2)."""
    indicator_row = q1_rows[0] if q1_rows else None
    news_items = _format_news_rows(company, q2_rows, iri_base)

    # Agrupamento por conceito e contagem de sentimentos (pronto para Tela 1)
    by_concept: Dict[str, List[Dict[str, Any]]] = {}
    sentiment_counts: Dict[str, int] = {"Positivo": 0, "Negativo": 0, "Neutro": 0}
    seen_news_for_sentiment: set[str] = set()

    for item in news_items:
        slug = item["conceitoCodigo"] or "SemTema"
        by_concept.setdefault(slug, []).append(item)
        nid = item["@id"] or item["name"]
        if nid not in seen_news_for_sentiment:
            seen_news_for_sentiment.add(nid)
            sent = item["sentimento"]
            sentiment_counts[sent] = sentiment_counts.get(sent, 0) + 1

    return {
        "@context": JSONLD_CONTEXT,
        "@id": _company_id(company, iri_base),
        "@type": "fibo-be-le-cb:StockCorporation",
        "ticker": company.ticker,
        "name": company.nome,
        "nomeCurto": company.nome_curto,
        "setor": company.setor,
        "codigoCVM": company.cd_cvm,
        "sameAs": _wikidata_uri(company),
        "indicadores": _format_indicator_row(company, indicator_row, periodo),
        "resumoSentimento": {
            **sentiment_counts,
            "totalNoticiasUnicas": len(seen_news_for_sentiment),
            "totalAssociacoesConceito": len(news_items),
        },
        "noticiasPorConceito": by_concept,
        "noticias": news_items,
        "notaMetodologica": TEMPORAL_MISMATCH_NOTE,
    }


def build_serie_trimestral_jsonld(
    company: CompanyConfig,
    q1_rows: List[Dict[str, Optional[str]]],
    iri_base: str = "http://tcc.br/",
) -> Dict[str, Any]:
    """Constrói resposta JSON-LD de `GET /api/ativo/{ticker}/serie-trimestral` (Q1 × 8 tri)."""
    sorted_rows = sorted(q1_rows, key=lambda r: r.get("periodo") or "")
    serie = [
        _format_indicator_row(company, row, row.get("periodo") or "")
        for row in sorted_rows
    ]
    return {
        "@context": JSONLD_CONTEXT,
        "@id": _company_id(company, iri_base),
        "@type": "fibo-be-le-cb:StockCorporation",
        "ticker": company.ticker,
        "name": company.nome,
        "nomeCurto": company.nome_curto,
        "setor": company.setor,
        "codigoCVM": company.cd_cvm,
        "sameAs": _wikidata_uri(company),
        "totalPeriodos": len(serie),
        "serie": serie,
    }


def build_noticias_jsonld(
    company: CompanyConfig,
    q2_rows: List[Dict[str, Optional[str]]],
    *,
    conceito: Optional[str] = None,
    periodo: Optional[str] = None,
    iri_base: str = "http://tcc.br/",
) -> Dict[str, Any]:
    """Constrói resposta JSON-LD de `GET /api/ativo/{ticker}/noticias` (paridade 1:1 Q2)."""
    news_items = _format_news_rows(company, q2_rows, iri_base)
    periodo_ancora = (
        news_items[0]["periodoAncora"]
        if news_items and news_items[0].get("periodoAncora")
        else (periodo or PERIODS[-1])
    )
    return {
        "@context": JSONLD_CONTEXT,
        "@id": _company_id(company, iri_base),
        "@type": "fibo-be-le-cb:StockCorporation",
        "ticker": company.ticker,
        "name": company.nome,
        "setor": company.setor,
        "codigoCVM": company.cd_cvm,
        "filtroConceito": conceito,
        "periodoAncora": periodo_ancora,
        "totalRegistros": len(news_items),
        "noticias": news_items,
        "notaMetodologica": TEMPORAL_MISMATCH_NOTE,
    }


def build_hierarquia_jsonld(
    company: CompanyConfig,
    q3_rows: List[Dict[str, Optional[str]]],
    *,
    periodo: str,
    codigo_raiz: str,
    iri_base: str = "http://tcc.br/",
) -> Dict[str, Any]:
    """Constrói resposta JSON-LD de `GET /api/ativo/{ticker}/hierarquia` (paridade 1:1 Q3)."""
    emp_iri = _company_id(company, iri_base)
    contas: List[Dict[str, Any]] = []
    for r in q3_rows:
        codigo = r.get("codigoConta") or ""
        contas.append(
            {
                "@id": f"{iri_base.rstrip('/')}/id/lancamento/{company.ticker}-{periodo.replace('-', '')}-{codigo}",
                "@type": "tcc:FinancialStatementItem",
                "daEmpresa": emp_iri,
                "periodoReferencia": periodo,
                "codigoContaCVM": codigo,
                "name": r.get("descricao") or "",
                "valorMonetario": _to_number(r.get("valor")),
                "profundidade": _to_int(r.get("profundidade"), 0),
            }
        )
    return {
        "@context": JSONLD_CONTEXT,
        "@id": emp_iri,
        "@type": "fibo-be-le-cb:StockCorporation",
        "ticker": company.ticker,
        "name": company.nome,
        "codigoCVM": company.cd_cvm,
        "periodoReferencia": periodo,
        "codigoRaiz": codigo_raiz,
        "totalSubcontas": len(contas),
        "contas": contas,
    }


def build_enriquecimento_jsonld(
    company: CompanyConfig,
    q4_rows: List[Dict[str, Optional[str]]],
    *,
    disponivel: bool = True,
    aviso: Optional[str] = None,
    iri_base: str = "http://tcc.br/",
) -> Dict[str, Any]:
    """Constrói resposta JSON-LD de `GET /api/ativo/{ticker}/enriquecimento` (Q4 federada)."""
    row = q4_rows[0] if q4_rows else {}
    wd_uri = row.get("wd") or _wikidata_uri(company)
    sedes = _split_concat(row.get("sedes")) if disponivel else []
    setores = _split_concat(row.get("setores")) if disponivel else []
    ceos = _split_concat(row.get("ceos")) if disponivel else []
    subsidiarias = _split_concat(row.get("subsidiarias")) if disponivel else []

    return {
        "@context": JSONLD_CONTEXT,
        "@id": _company_id(company, iri_base),
        "@type": "fibo-be-le-cb:StockCorporation",
        "ticker": company.ticker,
        "name": row.get("nomeLocal") or company.nome,
        "codigoCVM": row.get("codigoCVM") or company.cd_cvm,
        "sameAs": wd_uri,
        "enriquecimentoDisponivel": disponivel,
        "fonteExterna": "https://query.wikidata.org/sparql",
        "sedes": sedes,
        "setoresWikidata": setores,
        "ceos": ceos,
        "subsidiarias": subsidiarias,
        "aviso": aviso,
    }


def build_empresa_data_jsonld(
    company: CompanyConfig,
    q1_rows: List[Dict[str, Optional[str]]],
    q2_rows: List[Dict[str, Optional[str]]],
    periodo: str,
    iri_base: str = "http://tcc.br/",
) -> Dict[str, Any]:
    """Constrói documento JSON-LD servido pela Cool URI `/data/empresa/{ticker}.jsonld`."""
    doc = build_resumo_jsonld(company, q1_rows, q2_rows, periodo=periodo, iri_base=iri_base)
    doc["coolUri"] = f"/id/empresa/{company.ticker}"
    doc["representacoes"] = {
        "turtle": f"/data/empresa/{company.ticker}.ttl",
        "jsonld": f"/data/empresa/{company.ticker}.jsonld",
    }
    return doc
