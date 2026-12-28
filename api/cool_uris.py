"""Negociação de conteúdo HTTP (RFC 9110) e resolução de Cool URIs (W3C HTTP 303).

Implementa a separação recomendada em *Cool URIs for the Semantic Web*
(Sauermann & Cyganiak, 2008):
- `/id/empresa/{ticker}` -> recurso não-informação (a companhia no mundo real),
  sempre respondendo `303 See Other` + `Location` + `Vary: Accept`.
- `/data/empresa/{ticker}.ttl` -> documento RDF em Turtle (`text/turtle`).
- `/data/empresa/{ticker}.jsonld` -> documento RDF em JSON-LD (`application/ld+json`).
- `{FRONTEND_PUBLIC_URL}/ativo/{ticker}` -> página HTML humana no app web.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

SUPPORTED_TARGETS: Tuple[str, ...] = (
    "text/turtle",
    "application/ld+json",
    "text/html",
)

# Sinônimos aceitos para os tipos suportados
MEDIA_ALIASES = {
    "text/turtle": "text/turtle",
    "application/x-turtle": "text/turtle",
    "application/turtle": "text/turtle",
    "application/ld+json": "application/ld+json",
    "application/json": "application/ld+json",
    "text/html": "text/html",
    "application/xhtml+xml": "text/html",
}


@dataclass(frozen=True)
class _AcceptRange:
    media_range: str
    q: float
    order: int


def _parse_accept_header(accept_header: Optional[str]) -> List[_AcceptRange]:
    if not accept_header or not accept_header.strip():
        return []

    parsed: List[_AcceptRange] = []
    for idx, part in enumerate(accept_header.split(",")):
        token = part.strip()
        if not token:
            continue
        segments = [seg.strip() for seg in token.split(";")]
        media = segments[0].lower()
        if "/" not in media:
            continue
        q_val = 1.0
        for param in segments[1:]:
            if "=" not in param:
                continue
            key, val = param.split("=", 1)
            if key.strip().lower() == "q":
                try:
                    q_val = max(0.0, min(1.0, float(val.strip())))
                except ValueError:
                    q_val = 0.0
        parsed.append(_AcceptRange(media_range=media, q=q_val, order=idx))
    return parsed


def _specificity_and_q(target: str, ranges: List[_AcceptRange]) -> Tuple[float, int, int]:
    """Calcula melhor (q, especificidade, -ordem) para um media type canônico."""
    target_type = target.split("/", 1)[0]
    best_spec = -1
    best_q = 0.0
    best_order = 10_000

    for item in ranges:
        canonical = MEDIA_ALIASES.get(item.media_range)
        if canonical == target:
            spec = 3
        elif item.media_range == f"{target_type}/*":
            spec = 2
        elif item.media_range == "*/*":
            spec = 1
        else:
            continue

        # Em RFC 9110, uma correspondência mais específica (ex.: text/turtle;q=0) prevalece sobre */*
        if spec > best_spec or (spec == best_spec and item.q > best_q):
            best_spec = spec
            best_q = item.q
            best_order = item.order

    return (best_q, best_spec, -best_order)


def negotiate_media_type(accept_header: Optional[str]) -> str:
    """Escolhe o formato preferido (`text/turtle`, `application/ld+json` ou `text/html`)."""
    ranges = _parse_accept_header(accept_header)
    if not ranges:
        return "text/html"

    # Avalia cada tipo suportado considerando q-value e especificidade
    candidates: List[Tuple[float, int, int, str]] = []
    for idx, target in enumerate(SUPPORTED_TARGETS):
        q, spec, neg_order = _specificity_and_q(target, ranges)
        if q > 0.0:
            # Em empate puro (ex.: apenas `*/*`), prioriza text/html como fallback amigável a navegadores
            html_fallback_tiebreak = 1 if (spec == 1 and target == "text/html") else 0
            candidates.append((q, spec, html_fallback_tiebreak, -idx if spec > 1 else neg_order, target))  # type: ignore[arg-type]

    if not candidates:
        return "text/html"

    candidates.sort(reverse=True)
    return candidates[0][-1]


def resolve_cool_uri_location(
    ticker: str,
    accept_header: Optional[str],
    frontend_public_url: str = "http://localhost:3000",
) -> Tuple[str, str]:
    """Resolve `(location_url, chosen_media_type)` para resposta `303 See Other`."""
    canonical_ticker = ticker.strip().upper()
    chosen = negotiate_media_type(accept_header)
    if chosen == "text/turtle":
        return f"/data/empresa/{canonical_ticker}.ttl", chosen
    if chosen == "application/ld+json":
        return f"/data/empresa/{canonical_ticker}.jsonld", chosen
    base = frontend_public_url.rstrip("/")
    return f"{base}/ativo/{canonical_ticker}", "text/html"
