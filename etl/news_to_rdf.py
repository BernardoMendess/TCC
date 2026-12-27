"""Pipeline ETL de notícias financeiras (Google News RSS) para RDF/Turtle.

Funcionalidades:
- Coleta feeds RSS do Google News por empresa (busca geral + busca orientada a conceitos).
- Salva XML bruto datado em data/raw/rss/YYYY-MM-DD/ + manifesto_rss.json (SHA-256).
- Suporta modo 100% offline via --from-raw <diretorio> para reprodutibilidade exata.
- Higieniza títulos (remove sufixo ' - Veículo') e deduplica por URL e título normalizado.
- Classifica tema (4 conceitos canônicos da ontologia) e polaridade léxica determinística
  SEM stemming (Januário et al., 2022; D6), com suporte a bigramas e janela de negação.
- Gera out/noticias.ttl (Named Graph http://tcc.br/graph/noticias) com IRIs determinísticas.

Uso:
    python -m etl.news_to_rdf
    python -m etl.news_to_rdf --from-raw data/raw/rss/2026-12-26
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
import time
from calendar import timegm
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import quote_plus

import feedparser
import pandas as pd
import requests
from rdflib import Graph, Literal, RDF, URIRef, XSD

from etl.config import (
    COMPANIES,
    COMPANIES_BY_TICKER,
    CONCEPT_URI_MAP,
    DATA_RAW_RSS_DIR,
    EMP,
    LEXICO_PATH,
    NOTICIA,
    OUT_DIR,
    SCHEMA,
    TCC,
    TEMAS_PATH,
    USER_AGENT,
    bind_prefixes,
    normalize_text,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("etl.news_to_rdf")

GOOGLE_NEWS_RSS_TEMPLATE = (
    "https://news.google.com/rss/search?q={query}&hl=pt-BR&gl=BR&ceid=BR:pt-419"
)
NEGATION_TOKENS: Set[str] = {"nao", "sem", "nem", "nunca", "jamais"}
NEGATION_WINDOW = 2


def tokenize(texto: str) -> List[str]:
    """Normaliza sem stemming (minúsculas, sem acentos) e extrai tokens alfanuméricos."""
    norm = normalize_text(texto)
    return re.findall(r"[a-z0-9]+", norm)


def limpar_titulo(titulo_bruto: str) -> Tuple[str, str]:
    """Separa o sufixo ' - Nome do Veículo' retornado pelo Google News RSS.

    Retorna (titulo_limpo, veiculo). Se não houver sufixo plausível, veiculo == ''.
    """
    texto = re.sub(r"\s+", " ", str(titulo_bruto or "")).strip()
    if " - " in texto:
        corpo, candidato_veiculo = texto.rsplit(" - ", 1)
        if corpo and 1 <= len(candidato_veiculo.strip()) <= 60:
            return corpo.strip(), candidato_veiculo.strip()
    return texto, ""


def carregar_lexico(caminho: Path = LEXICO_PATH) -> Tuple[Dict[Tuple[str, ...], int], Dict[str, int]]:
    """Carrega o léxico financeiro versionado separando bigramas/expressões e unigramas."""
    df = pd.read_csv(caminho, dtype=str).fillna("")
    bigrams: Dict[Tuple[str, ...], int] = {}
    unigrams: Dict[str, int] = {}

    for _, row in df.iterrows():
        tokens = tuple(tokenize(row["termo"]))
        if not tokens:
            continue
        pol = int(row["polaridade"])
        tipo = row["tipo_match"].strip().lower()
        if tipo == "bigrama" or len(tokens) > 1:
            bigrams[tokens] = pol
        else:
            unigrams[tokens[0]] = pol

    return bigrams, unigrams


def carregar_temas(caminho: Path = TEMAS_PATH) -> List[Tuple[str, Tuple[str, ...]]]:
    """Carrega o mapa de palavras-chave -> conceito canônico da ontologia."""
    df = pd.read_csv(caminho, dtype=str).fillna("")
    rules: List[Tuple[str, Tuple[str, ...]]] = []
    for _, row in df.iterrows():
        conceito = row["conceito"].strip()
        if conceito not in CONCEPT_URI_MAP:
            raise ValueError(f"Conceito não pertencente à ontologia congelada: {conceito!r}")
        tokens = tuple(tokenize(row["termo"]))
        if tokens:
            rules.append((conceito, tokens))
    return rules


def _has_negation_before(tokens: Sequence[str], start_idx: int) -> bool:
    """Verifica se há token de negação nos 1..NEGATION_WINDOW tokens anteriores."""
    left = max(0, start_idx - NEGATION_WINDOW)
    return any(tok in NEGATION_TOKENS for tok in tokens[left:start_idx])


def classificar_sentimento(
    titulo: str,
    bigrams: Dict[Tuple[str, ...], int],
    unigrams: Dict[str, int],
) -> Tuple[str, int, List[str]]:
    """Classifica polaridade do título sem stemming, respeitando bigramas e negação simples."""
    tokens = tokenize(titulo)
    consumed: Set[int] = set()
    score = 0
    matched: List[str] = []

    # 1. Expressões multi-palavra (maior comprimento primeiro; consomem seus tokens)
    if bigrams and tokens:
        max_n = max(len(k) for k in bigrams)
        for n in range(max_n, 1, -1):
            for i in range(0, len(tokens) - n + 1):
                if any(idx in consumed for idx in range(i, i + n)):
                    continue
                span = tuple(tokens[i : i + n])
                if span in bigrams:
                    pol = bigrams[span]
                    neg = _has_negation_before(tokens, i)
                    eff = -pol if neg else pol
                    score += eff
                    tag = f"{'NEG:' if neg else ''}{' '.join(span)}({eff:+d})"
                    matched.append(tag)
                    consumed.update(range(i, i + n))

    # 2. Unigramas nos tokens ainda não consumidos por bigramas
    for i, tok in enumerate(tokens):
        if i in consumed:
            continue
        if tok in unigrams:
            pol = unigrams[tok]
            neg = _has_negation_before(tokens, i)
            eff = -pol if neg else pol
            score += eff
            tag = f"{'NEG:' if neg else ''}{tok}({eff:+d})"
            matched.append(tag)

    if score > 0:
        label = "Positivo"
    elif score < 0:
        label = "Negativo"
    else:
        label = "Neutro"

    return label, score, matched


THEME_STOP_PHRASES = ("receita federal", "receita estadual", "receita municipal")


def classificar_temas(
    titulo: str,
    tema_rules: Sequence[Tuple[str, Tuple[str, ...]]],
) -> List[str]:
    """Identifica todos os conceitos financeiros canônicos abordados no título.

    Remove expressões homônimas não-contábeis (ex.: 'Receita Federal') antes de casar 'receita'.
    """
    norm = normalize_text(titulo)
    for stop in THEME_STOP_PHRASES:
        norm = norm.replace(stop, " ")
    tokens = re.findall(r"[a-z0-9]+", norm)
    if not tokens:
        return []
    found: Set[str] = set()
    n_toks = len(tokens)

    for conceito, pattern in tema_rules:
        if conceito in found:
            continue
        plen = len(pattern)
        if plen == 1:
            if pattern[0] in tokens:
                found.add(conceito)
        else:
            for i in range(0, n_toks - plen + 1):
                if tuple(tokens[i : i + plen]) == pattern:
                    found.add(conceito)
                    break

    return sorted(found)


def gerar_iri_noticia(ticker: str, titulo_limpo: str) -> URIRef:
    """Gera IRI determinística noticia:{TICKER}-{hash12} baseada em ticker + título normalizado."""
    chave = f"{ticker.upper()}|{normalize_text(titulo_limpo)}"
    digest = hashlib.sha256(chave.encode("utf-8")).hexdigest()[:12]
    return NOTICIA[f"{ticker.upper()}-{digest}"]


def extrair_data_iso(entry: object, fallback_date: str) -> str:
    """Extrai data de publicação ISO (YYYY-MM-DD) de uma entrada feedparser."""
    for attr in ("published_parsed", "updated_parsed"):
        parsed = getattr(entry, attr, None)
        if parsed is not None:
            ts = timegm(parsed)
            return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
    return fallback_date


def coletar_rss_online(dest_dir: Path, pause_s: float = 1.5) -> Path:
    """Baixa feeds RSS do Google News para as 5 empresas e grava XMLs brutos + manifesto."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    manifest_entries: List[Dict[str, object]] = []

    for comp in COMPANIES:
        for idx, query in enumerate(comp.rss_queries, start=1):
            url = GOOGLE_NEWS_RSS_TEMPLATE.format(query=quote_plus(query))
            logger.info("Coletando RSS %s (q%d): %s", comp.ticker, idx, query)
            resp = requests.get(
                url,
                headers={"User-Agent": USER_AGENT},
                timeout=30,
            )
            resp.raise_for_status()

            xml_name = f"{comp.ticker}_q{idx}.xml"
            xml_path = dest_dir / xml_name
            xml_path.write_bytes(resp.content)
            sha = hashlib.sha256(resp.content).hexdigest()

            manifest_entries.append(
                {
                    "ticker": comp.ticker,
                    "query_index": idx,
                    "query": query,
                    "url": url,
                    "xml_file": xml_name,
                    "http_status": resp.status_code,
                    "size_bytes": len(resp.content),
                    "sha256": sha,
                    "collected_at_utc": datetime.now(timezone.utc).isoformat(),
                }
            )
            time.sleep(pause_s)

    manifest = {
        "collected_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "Google News RSS (pt-BR / BR)",
        "feeds": manifest_entries,
    }
    manifest_path = dest_dir / "manifesto_rss.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("XMLs brutos e manifesto gravados em %s", dest_dir)
    return dest_dir


def processar_diretorio_rss(
    raw_dir: Path,
    max_por_empresa: int = 20,
    lexico_path: Path = LEXICO_PATH,
    temas_path: Path = TEMAS_PATH,
) -> Tuple[List[Dict[str, object]], Dict[str, object]]:
    """Lê os XMLs brutos, deduplica, classifica tema e sentimento e retorna registros + estatísticas."""
    bigrams, unigrams = carregar_lexico(lexico_path)
    tema_rules = carregar_temas(temas_path)

    fallback_date = raw_dir.name if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_dir.name) else datetime.now(timezone.utc).strftime("%Y-%m-%d")

    all_articles: List[Dict[str, object]] = []
    stats_por_empresa: Dict[str, Dict[str, object]] = {}
    tema_counter: Counter[str] = Counter()
    sent_counter: Counter[str] = Counter()
    total_bruto = 0
    total_sem_tema = 0

    for comp in COMPANIES:
        # Coleta as 3 frentes: q3 (dívida/crédito), q2 (lucro/receita/balanço/patrimônio), q1 (geral)
        q3_path = raw_dir / f"{comp.ticker}_q3.xml"
        q2_path = raw_dir / f"{comp.ticker}_q2.xml"
        q1_path = raw_dir / f"{comp.ticker}_q1.xml"

        def _parse_xml(path: Path, origem: str) -> List[Dict[str, object]]:
            if not path.is_file():
                logger.warning("XML não encontrado: %s", path)
                return []
            feed = feedparser.parse(path.read_bytes())
            items: List[Dict[str, object]] = []
            for entry in feed.entries:
                titulo_bruto = getattr(entry, "title", "")
                link = str(getattr(entry, "link", "")).strip()
                if not titulo_bruto or not link:
                    continue
                titulo_limpo, veiculo = limpar_titulo(titulo_bruto)
                if not titulo_limpo:
                    continue
                items.append(
                    {
                        "ticker": comp.ticker,
                        "titulo": titulo_limpo,
                        "titulo_norm": normalize_text(titulo_limpo),
                        "veiculo": veiculo,
                        "url": link,
                        "data_publicacao": extrair_data_iso(entry, fallback_date),
                        "origem_feed": origem,
                    }
                )
            return items

        raw_q3 = _parse_xml(q3_path, "q3_divida")
        raw_q2 = _parse_xml(q2_path, "q2_resultados")
        raw_q1 = _parse_xml(q1_path, "q1_geral")
        total_bruto += len(raw_q3) + len(raw_q2) + len(raw_q1)

        seen_urls: Set[str] = set()
        seen_titles: Set[str] = set()

        def _dedup(items: List[Dict[str, object]]) -> List[Dict[str, object]]:
            unique: List[Dict[str, object]] = []
            for item in items:
                u_key = item["url"]
                t_key = item["titulo_norm"]
                if u_key in seen_urls or t_key in seen_titles:
                    continue
                seen_urls.add(u_key)
                seen_titles.add(t_key)
                unique.append(item)
            return unique

        uniq_q3 = _dedup(raw_q3)
        uniq_q2 = _dedup(raw_q2)
        uniq_q1 = _dedup(raw_q1)

        # Seleção balanceada: até 6 de q3 (dívida) + até 9 de q2 (resultados) + até 5 de q1 (geral)
        quota_q3 = min(6, max_por_empresa)
        quota_q2 = min(9, max(0, max_por_empresa - quota_q3))
        quota_q1 = max(0, max_por_empresa - quota_q3 - quota_q2)

        selecionadas = uniq_q3[:quota_q3] + uniq_q2[:quota_q2] + uniq_q1[:quota_q1]
        if len(selecionadas) < max_por_empresa:
            overflow = uniq_q2[quota_q2:] + uniq_q3[quota_q3:] + uniq_q1[quota_q1:]
            selecionadas.extend(overflow[: max_por_empresa - len(selecionadas)])

        sem_tema_emp = 0
        sent_emp: Counter[str] = Counter()
        tema_emp: Counter[str] = Counter()

        for art in selecionadas:
            sent, score, matched = classificar_sentimento(art["titulo"], bigrams, unigrams)
            temas = classificar_temas(art["titulo"], tema_rules)
            iri = str(gerar_iri_noticia(comp.ticker, art["titulo"]))

            art_record = {
                "iri": iri,
                "ticker": comp.ticker,
                "titulo": art["titulo"],
                "veiculo": art["veiculo"],
                "url": art["url"],
                "data_publicacao": art["data_publicacao"],
                "origem_feed": art["origem_feed"],
                "temas": temas,
                "sentimento": sent,
                "score_lexico": score,
                "termos_casados": matched,
            }
            all_articles.append(art_record)

            sent_counter[sent] += 1
            sent_emp[sent] += 1
            if not temas:
                total_sem_tema += 1
                sem_tema_emp += 1
            else:
                for t in temas:
                    tema_counter[t] += 1
                    tema_emp[t] += 1

        stats_por_empresa[comp.ticker] = {
            "bruto_coletado": len(raw_q3) + len(raw_q2) + len(raw_q1),
            "pos_dedup_disponivel": len(uniq_q3) + len(uniq_q2) + len(uniq_q1),
            "selecionadas": len(selecionadas),
            "sem_tema": sem_tema_emp,
            "por_tema": dict(tema_emp),
            "por_sentimento": dict(sent_emp),
        }

    stats = {
        "raw_dir": str(raw_dir),
        "total_bruto_entradas": total_bruto,
        "total_selecionadas": len(all_articles),
        "total_sem_tema": total_sem_tema,
        "total_com_tema": len(all_articles) - total_sem_tema,
        "distribuicao_temas": dict(tema_counter),
        "distribuicao_sentimentos": dict(sent_counter),
        "por_empresa": stats_por_empresa,
    }
    return all_articles, stats


def artigos_para_rdf(artigos: Sequence[Dict[str, object]]) -> Graph:
    """Converte a lista de artigos classificados em um rdflib.Graph pronto para Turtle."""
    g = bind_prefixes(Graph())

    for art in sorted(artigos, key=lambda x: (str(x["ticker"]), str(x["iri"]))):
        n_uri = URIRef(str(art["iri"]))
        emp_uri = EMP[str(art["ticker"])]

        g.add((n_uri, RDF.type, SCHEMA.NewsArticle))
        g.add((n_uri, SCHEMA.about, emp_uri))
        g.add((n_uri, SCHEMA.name, Literal(str(art["titulo"]), datatype=XSD.string)))
        g.add((n_uri, SCHEMA.url, URIRef(str(art["url"]))))
        g.add((n_uri, SCHEMA.datePublished, Literal(str(art["data_publicacao"]), datatype=XSD.date)))
        g.add((n_uri, TCC.sentimento, Literal(str(art["sentimento"]), datatype=XSD.string)))

        for tema in art["temas"]:
            g.add((n_uri, TCC.abordaConceito, CONCEPT_URI_MAP[str(tema)]))

    return g


def run(
    from_raw: Optional[Path] = None,
    max_por_empresa: int = 20,
    output_path: Path = OUT_DIR / "noticias.ttl",
) -> Tuple[Path, Dict[str, object]]:
    """Executa coleta (ou leitura offline), classificação e geração de out/noticias.ttl."""
    if from_raw is not None:
        raw_dir = from_raw
        if not raw_dir.is_dir():
            raise FileNotFoundError(f"Diretório RSS bruto não encontrado: {raw_dir}")
        logger.info("Modo offline: processando XMLs brutos de %s", raw_dir)
    else:
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        raw_dir = DATA_RAW_RSS_DIR / today_str
        coletar_rss_online(raw_dir)

    artigos, stats = processar_diretorio_rss(raw_dir, max_por_empresa=max_por_empresa)
    if not artigos:
        raise RuntimeError("Nenhuma notícia processada a partir dos feeds RSS.")

    g = artigos_para_rdf(artigos)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(output_path), format="turtle", encoding="utf-8")

    # Validação de sintaxe Turtle por re-parse
    check = Graph()
    check.parse(str(output_path), format="turtle")
    if len(check) != len(g):
        raise RuntimeError(f"Falha ao re-parsear {output_path}: {len(check)} != {len(g)}")

    stats["triplas_geradas"] = len(check)
    resumo_path = raw_dir / "resumo_noticias.json"
    resumo_path.write_text(
        json.dumps({"stats": stats, "artigos": artigos}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    logger.info(
        "Gerado %s (%d notícias, %d triplas | com tema=%d, sem tema=%d | sentimentos=%s)",
        output_path,
        len(artigos),
        len(check),
        stats["total_com_tema"],
        stats["total_sem_tema"],
        stats["distribuicao_sentimentos"],
    )
    return output_path, stats


def main() -> None:
    parser = argparse.ArgumentParser(description="ETL de notícias financeiras (RSS -> RDF/Turtle).")
    parser.add_argument(
        "--from-raw",
        type=Path,
        help="Reprocessa XMLs brutos já salvos em data/raw/rss/YYYY-MM-DD (100%% offline).",
    )
    parser.add_argument(
        "--max-por-empresa",
        type=int,
        default=20,
        help="Máximo de notícias deduplicadas por empresa (padrão: 20).",
    )
    args = parser.parse_args()
    run(from_raw=args.from_raw, max_por_empresa=args.max_por_empresa)


if __name__ == "__main__":
    main()
