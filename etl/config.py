"""Configuração centralizada do pipeline ETL (namespaces, empresas, janela D2 e endpoints).

Mantém fonte única da verdade alinhada a:
- docs/decisoes.md (D1-D6, vocabulário congelado e identificadores verificados)
- ontologia/ontologia-tcc.ttl (prefixos, classes e propriedades)
- .env.example (variáveis de ambiente do Fuseki e Redis)
"""

from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

from rdflib import Graph, Namespace, OWL, RDF, RDFS, XSD

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - fallback defensivo
    load_dotenv = None

# ------------------------------------------------------------------------------
# Caminhos do repositório
# ------------------------------------------------------------------------------
ETL_DIR = Path(__file__).resolve().parent
ROOT_DIR = ETL_DIR.parent

if load_dotenv is not None:
    load_dotenv(ROOT_DIR / ".env", override=False)

ONTO_DIR = ROOT_DIR / "ontologia"
OUT_DIR = ROOT_DIR / "out"
QUERIES_DIR = ROOT_DIR / "queries"
QUERIES_RESULTS_DIR = QUERIES_DIR / "resultados"
DATA_RAW_DIR = ROOT_DIR / "data" / "raw"
DATA_RAW_CVM_DIR = DATA_RAW_DIR / "cvm"
DATA_RAW_CVM_EXTRACTED_DIR = DATA_RAW_CVM_DIR / "extracted"
DATA_RAW_RSS_DIR = DATA_RAW_DIR / "rss"
DOCS_DIR = ROOT_DIR / "docs"
DOCS_EVIDENCIAS_DIR = DOCS_DIR / "evidencias"

MAPA_CONTAS_PATH = ETL_DIR / "mapa_contas.csv"
LEXICO_PATH = ETL_DIR / "lexico_financeiro.csv"
TEMAS_PATH = ETL_DIR / "temas_noticias.csv"
WIKIDATA_SNAPSHOT_PATH = OUT_DIR / "wikidata-snapshot.ttl"

# ------------------------------------------------------------------------------
# Infraestrutura (Fuseki, Redis & Wikidata)
# ------------------------------------------------------------------------------
FUSEKI_PUBLIC_URL = os.getenv("FUSEKI_PUBLIC_URL", "http://localhost:3030").rstrip("/")
FUSEKI_DATASET_RAW = os.getenv("FUSEKI_DATASET_RAW", "financas-raw")
FUSEKI_DATASET_INF = os.getenv("FUSEKI_DATASET_INF", "financas")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
IRI_BASE = os.getenv("IRI_BASE", "http://tcc.br/").rstrip("/") + "/"
WIKIDATA_ENDPOINT = os.getenv("WIKIDATA_ENDPOINT", "https://query.wikidata.org/sparql")

# ------------------------------------------------------------------------------
# Namespaces RDF (100% alinhados a ontologia/ontologia-tcc.ttl)
# ------------------------------------------------------------------------------
TCC = Namespace(f"{IRI_BASE}onto#")
EMP = Namespace(f"{IRI_BASE}id/empresa/")
LANC = Namespace(f"{IRI_BASE}id/lancamento/")
NOTICIA = Namespace(f"{IRI_BASE}id/noticia/")
CONCEITO = Namespace(f"{IRI_BASE}id/conceito/")
GRAPH_NS = Namespace(f"{IRI_BASE}graph/")

FIBO_CB = Namespace("https://spec.edmcouncil.org/fibo/ontology/BE/LegalEntities/CorporateBodies/")
FIBO_FI = Namespace(
    "https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/"
)
FIBO_OWN = Namespace("https://spec.edmcouncil.org/fibo/ontology/FND/OwnershipAndControl/Ownership/")
SCHEMA = Namespace("https://schema.org/")
WD = Namespace("http://www.wikidata.org/entity/")

PREFIX_BINDINGS = {
    "tcc": TCC,
    "emp": EMP,
    "lanc": LANC,
    "noticia": NOTICIA,
    "conceito": CONCEITO,
    "graph": GRAPH_NS,
    "fibo-be-le-cb": FIBO_CB,
    "fibo-fbc-fi-fi": FIBO_FI,
    "fibo-fnd-oac-own": FIBO_OWN,
    "schema": SCHEMA,
    "wd": WD,
    "owl": OWL,
    "rdf": RDF,
    "rdfs": RDFS,
    "xsd": XSD,
}

# Mapeamento de nomes curtos (usados em mapa_contas.csv) para IRIs de classes RDF
CLASS_URI_MAP = {
    "tcc:FinancialStatementItem": TCC.FinancialStatementItem,
    "tcc:ShortTermDebt": TCC.ShortTermDebt,
    "tcc:LongTermDebt": TCC.LongTermDebt,
    "tcc:Revenue": TCC.Revenue,
    "tcc:NetIncome": TCC.NetIncome,
    "fibo-fnd-oac-own:ShareholdersEquity": FIBO_OWN.ShareholdersEquity,
}

# Classes obrigatórias por setor em cada (empresa, trimestre) — validação fail-fast
REQUIRED_CLASSES_BY_SECTOR: Dict[str, Tuple[str, ...]] = {
    "industrial": (
        "tcc:ShortTermDebt",
        "tcc:LongTermDebt",
        "fibo-fnd-oac-own:ShareholdersEquity",
        "tcc:Revenue",
        "tcc:NetIncome",
    ),
    "banco": (
        "fibo-fnd-oac-own:ShareholdersEquity",
        "tcc:Revenue",
        "tcc:NetIncome",
    ),
}

# Conceitos canônicos congelados na ontologia
CONCEPT_URI_MAP = {
    "Divida": CONCEITO.Divida,
    "Lucro": CONCEITO.Lucro,
    "Receita": CONCEITO.Receita,
    "Patrimonio": CONCEITO.Patrimonio,
}


# ------------------------------------------------------------------------------
# Catálogo das 5 companhias verificadas no Bloco 0 (docs/decisoes.md §5)
# ------------------------------------------------------------------------------
@dataclass(frozen=True)
class CompanyConfig:
    ticker: str
    cd_cvm: str
    cnpj: str
    nome: str
    nome_curto: str
    setor: str  # "industrial" | "banco"
    wikidata_qid: str
    rss_queries: Tuple[str, ...]


COMPANIES: Tuple[CompanyConfig, ...] = (
    CompanyConfig(
        ticker="PETR4",
        cd_cvm="9512",
        cnpj="33.000.167/0001-01",
        nome="Petróleo Brasileiro S.A. - Petrobras",
        nome_curto="Petrobras",
        setor="industrial",
        wikidata_qid="Q210047",
        rss_queries=(
            "Petrobras",
            "Petrobras (lucro OR receita OR balanço OR patrimônio OR dividendos)",
            "Petrobras (dívida OR endividamento OR debêntures OR alavancagem)",
        ),
    ),
    CompanyConfig(
        ticker="VALE3",
        cd_cvm="4170",
        cnpj="33.592.510/0001-54",
        nome="Vale S.A.",
        nome_curto="Vale",
        setor="industrial",
        wikidata_qid="Q583268",
        rss_queries=(
            "Vale VALE3",
            "Vale VALE3 (lucro OR receita OR balanço OR dividendos)",
            "Vale (VALE3 OR mineradora) (dívida OR endividamento OR debêntures OR alavancagem)",
        ),
    ),
    CompanyConfig(
        ticker="WEGE3",
        cd_cvm="5410",
        cnpj="84.429.695/0001-11",
        nome="WEG S.A.",
        nome_curto="WEG",
        setor="industrial",
        wikidata_qid="Q634794",
        rss_queries=(
            "WEG WEGE3",
            "WEG (lucro OR receita OR balanço OR patrimônio OR dividendos)",
            "WEG (WEGE3 OR empresa) (dívida OR endividamento OR financiamento OR alavancagem)",
        ),
    ),
    CompanyConfig(
        ticker="ITUB4",
        cd_cvm="19348",
        cnpj="60.872.504/0001-23",
        nome="Itaú Unibanco Holding S.A.",
        nome_curto="Itaú Unibanco",
        setor="banco",
        wikidata_qid="Q1424293",
        rss_queries=(
            '"Itaú Unibanco" OR ITUB4',
            '"Itaú" (lucro OR receita OR balanço OR patrimônio OR dividendos)',
            '"Itaú" (ITUB4 OR Unibanco) (inadimplência OR dívida OR captação OR crédito)',
        ),
    ),
    CompanyConfig(
        ticker="BBAS3",
        cd_cvm="1023",
        cnpj="00.000.000/0001-91",
        nome="Banco do Brasil S.A.",
        nome_curto="Banco do Brasil",
        setor="banco",
        wikidata_qid="Q610817",
        rss_queries=(
            '"Banco do Brasil" OR BBAS3',
            '"Banco do Brasil" (lucro OR receita OR balanço OR patrimônio OR dividendos)',
            '"Banco do Brasil" (inadimplência OR dívida OR captação OR crédito)',
        ),
    ),
)

COMPANIES_BY_TICKER: Dict[str, CompanyConfig] = {c.ticker: c for c in COMPANIES}
COMPANIES_BY_CVM: Dict[str, CompanyConfig] = {c.cd_cvm: c for c in COMPANIES}

# ------------------------------------------------------------------------------
# Janela Temporal D2 (1T24-4T25 = 8 trimestres) e Fontes CVM
# ------------------------------------------------------------------------------
YEARS: Tuple[int, ...] = (2024, 2025)
PERIODS: Tuple[str, ...] = (
    "2024-Q1",
    "2024-Q2",
    "2024-Q3",
    "2024-Q4",
    "2025-Q1",
    "2025-Q2",
    "2025-Q3",
    "2025-Q4",
)

CVM_BASE_URL = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC"
CVM_DEMONSTRATIVOS: Tuple[str, ...] = ("BPA_con", "BPP_con", "DRE_con")

CVM_ARCHIVES: Tuple[Dict[str, object], ...] = tuple(
    {
        "doc": doc,
        "ano": ano,
        "filename": f"{doc.lower()}_cia_aberta_{ano}.zip",
        "url": f"{CVM_BASE_URL}/{doc}/DADOS/{doc.lower()}_cia_aberta_{ano}.zip",
    }
    for ano in YEARS
    for doc in ("ITR", "DFP")
)

USER_AGENT = "TCC-Financas-RDF/1.0 (+https://github.com/tcc-financas-rdf; contato academico)"


def bind_prefixes(graph: Graph) -> Graph:
    """Registra todos os prefixos padronizados da ontologia em um grafo RDFLib."""
    for prefix, ns in PREFIX_BINDINGS.items():
        graph.bind(prefix, ns, override=True)
    return graph


def normalize_cd_cvm(value: object) -> str:
    """Normaliza CD_CVM removendo espaços e zeros à esquerda (ex.: '005410' -> '5410')."""
    text = str(value).strip()
    stripped = text.lstrip("0")
    return stripped if stripped else "0"


def normalize_text(text: str) -> str:
    """Remove acentos, converte para minúsculas e colapsa espaços (sem stemming)."""
    decomposed = unicodedata.normalize("NFKD", str(text))
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", without_accents.lower()).strip()


def get_named_graphs() -> List[Tuple[str, Path]]:
    """Retorna a lista ordenada dos 11 Named Graphs oficiais e seus arquivos Turtle."""
    graphs: List[Tuple[str, Path]] = [
        (str(GRAPH_NS.ontologia), ONTO_DIR / "ontologia-tcc.ttl"),
        (str(GRAPH_NS.empresas), OUT_DIR / "empresas.ttl"),
    ]
    for periodo in PERIODS:
        graphs.append((str(GRAPH_NS[f"itr-{periodo}"]), OUT_DIR / f"itr-{periodo}.ttl"))
    graphs.append((str(GRAPH_NS.noticias), OUT_DIR / "noticias.ttl"))
    return graphs


def get_optional_named_graphs() -> List[Tuple[str, Path]]:
    """Retorna Named Graphs opcionais carregados apenas sob demanda (Decisão D8)."""
    return [
        (str(GRAPH_NS["wikidata-snapshot"]), WIKIDATA_SNAPSHOT_PATH),
    ]
