"""Configuração pytest para a suíte de testes das consultas SPARQL (Bloco 3)."""

from __future__ import annotations

import os

import pytest
import requests

from etl.config import FUSEKI_PUBLIC_URL


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "wikidata: executa consulta federada real contra o Wikidata Query Service (habilitar com RUN_WIKIDATA_TESTS=1).",
    )


def fuseki_is_available(timeout_s: float = 3.0) -> bool:
    """Verifica se o Apache Jena Fuseki responde HTTP 200 em /$/ping."""
    try:
        resp = requests.get(f"{FUSEKI_PUBLIC_URL}/$/ping", timeout=timeout_s)
        return resp.status_code == 200
    except requests.RequestException:
        return False


def wikidata_tests_enabled() -> bool:
    """Retorna True quando testes federados ao vivo contra o WDQS estão habilitados."""
    return os.getenv("RUN_WIKIDATA_TESTS", "").strip().lower() in ("1", "true", "yes", "sim")
