"""Validação por listas brancas e renderização segura de templates SPARQL (Decisão D9).

Módulo puro (sem dependência de bibliotecas HTTP síncronas), compartilhado entre:
- `queries/executar_queries.py` (CLI / testes do Bloco 3)
- `api/sparql.py` (Backend FastAPI assíncrono do Bloco 4)

Toda injeção de parâmetros ocorre exclusivamente substituindo linhas `VALUES`
dentro do bloco delimitado `# >>> PARAMS ... # <<< PARAMS`, eliminando qualquer
possibilidade de injeção SPARQL a partir de entrada do usuário.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from etl.config import COMPANIES_BY_TICKER, CONCEPT_URI_MAP, PERIODS

# Expressão regular estrita para código de conta CVM (ex.: "2", "2.01", "2.01.04", "3.11.01")
CVM_ACCOUNT_CODE_RE = re.compile(r"^[1-7](\.\d{2})*$")

# Bloco delimitador de parâmetros no corpo das consultas `.rq`
PARAMS_BLOCK_RE = re.compile(
    r"(^[ \t]*# >>> PARAMS[ \t]*\r?\n)(.*?)(^[ \t]*# <<< PARAMS[ \t]*$)",
    flags=re.MULTILINE | re.DOTALL,
)


def validate_tickers(tickers: Sequence[str]) -> List[str]:
    """Valida tickers contra o catálogo oficial das 5 companhias (lista branca)."""
    valid: List[str] = []
    for raw in tickers:
        ticker = raw.strip().upper()
        if ticker not in COMPANIES_BY_TICKER:
            raise ValueError(
                f"Ticker inválido '{raw}'. Permitidos: {sorted(COMPANIES_BY_TICKER.keys())}"
            )
        if ticker not in valid:
            valid.append(ticker)
    if not valid:
        raise ValueError("Lista de tickers vazia.")
    return valid


def validate_periodos(periodos: Sequence[str]) -> List[str]:
    """Valida períodos fiscais contra a janela congelada D2 (`2024-Q1`..`2025-Q4`)."""
    valid: List[str] = []
    allowed = set(PERIODS)
    for raw in periodos:
        p = raw.strip().upper()
        if p not in allowed:
            raise ValueError(f"Período inválido '{raw}'. Permitidos: {list(PERIODS)}")
        if p not in valid:
            valid.append(p)
    if not valid:
        raise ValueError("Lista de períodos vazia.")
    return valid


def validate_codigo_conta(codigo: str) -> str:
    """Valida código hierárquico CVM (ex.: '2', '2.01.04') contra regex estrita."""
    code = codigo.strip()
    if not CVM_ACCOUNT_CODE_RE.match(code):
        raise ValueError(
            f"Código de conta CVM inválido '{codigo}'. Formato esperado: dígitos separados por ponto (ex.: 2.01.04)."
        )
    return code


def validate_conceitos(conceitos: Sequence[str]) -> List[str]:
    """Valida conceitos financeiros contra os 4 indivíduos canônicos da ontologia."""
    lookup = {k.lower(): k for k in CONCEPT_URI_MAP}
    valid: List[str] = []
    for raw in conceitos:
        key = raw.strip().lower()
        if key not in lookup:
            raise ValueError(
                f"Conceito financeiro inválido '{raw}'. Permitidos: {list(CONCEPT_URI_MAP.keys())}"
            )
        canonical = lookup[key]
        if canonical not in valid:
            valid.append(canonical)
    if not valid:
        raise ValueError("Lista de conceitos vazia.")
    return valid


def render_query_template(
    query_text: str,
    *,
    empresas: Optional[Sequence[str]] = None,
    periodos: Optional[Sequence[str]] = None,
    codigo_raiz: Optional[str] = None,
    conceitos: Optional[Sequence[str]] = None,
) -> Tuple[str, Dict[str, Any]]:
    """Substitui declarações `VALUES` dentro de `# >>> PARAMS ... # <<< PARAMS` de forma segura."""
    applied: Dict[str, Any] = {}
    if not any(x is not None for x in (empresas, periodos, codigo_raiz, conceitos)):
        return query_text, applied

    match = PARAMS_BLOCK_RE.search(query_text)
    if not match:
        raise ValueError("A consulta não possui bloco delimitado `# >>> PARAMS ... # <<< PARAMS`.")

    prefix_marker, block_body, suffix_marker = match.group(1), match.group(2), match.group(3)
    updated_body = block_body

    def _replace_values(var_names: Tuple[str, ...], new_values: str, label: str) -> None:
        nonlocal updated_body
        for var in var_names:
            pattern = re.compile(
                rf"^([ \t]*)VALUES[ \t]+\?{re.escape(var)}[ \t]+\{{[^\}}]*\}}",
                flags=re.MULTILINE,
            )
            if pattern.search(updated_body):
                updated_body = pattern.sub(
                    rf"\1VALUES ?{var} {{ {new_values} }}",
                    updated_body,
                    count=1,
                )
                return
        raise ValueError(
            f"Parâmetro '{label}' não é aceito por esta consulta (variável ausente no bloco PARAMS)."
        )

    if empresas is not None:
        tickers = validate_tickers(empresas)
        _replace_values(("empresa",), " ".join(f"emp:{t}" for t in tickers), "empresa")
        applied["empresas"] = tickers

    if periodos is not None:
        pers = validate_periodos(periodos)
        _replace_values(("periodo", "periodoParam"), " ".join(f'"{p}"^^xsd:string' for p in pers), "periodo")
        applied["periodos"] = pers

    if codigo_raiz is not None:
        code = validate_codigo_conta(codigo_raiz)
        _replace_values(("codigoRaiz",), f'"{code}"^^xsd:string', "codigo_raiz")
        applied["codigo_raiz"] = code

    if conceitos is not None:
        concs = validate_conceitos(conceitos)
        _replace_values(("conceito",), " ".join(f"conceito:{c}" for c in concs), "conceito")
        applied["conceitos"] = concs

    rendered = (
        query_text[: match.start()]
        + prefix_marker
        + updated_body
        + suffix_marker
        + query_text[match.end() :]
    )
    return rendered, applied
