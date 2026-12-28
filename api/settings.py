"""Configurações da API FastAPI carregadas via variáveis de ambiente (`.env`)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

API_DIR = Path(__file__).resolve().parent
ROOT_DIR = API_DIR.parent


class Settings(BaseSettings):
    """Parâmetros operacionais da API (Fuseki, Redis, Cool URIs, CORS e TTLs)."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Aplicação ---
    app_title: str = "Finanças em RDF — API Semântica (TCC)"
    app_version: str = "1.0.0"
    api_public_url: str = Field(default="http://localhost:8000", alias="API_PUBLIC_URL")
    frontend_public_url: str = Field(default="http://localhost:3000", alias="FRONTEND_PUBLIC_URL")

    # --- Apache Jena Fuseki ---
    # Fora do Docker, prefere localhost:3030; no compose, FUSEKI_URL=http://fuseki:3030
    fuseki_url: str = Field(default="http://localhost:3030", alias="FUSEKI_URL")
    fuseki_dataset_inf: str = Field(default="financas", alias="FUSEKI_DATASET_INF")
    fuseki_dataset_raw: str = Field(default="financas-raw", alias="FUSEKI_DATASET_RAW")
    fuseki_timeout_local_s: float = Field(default=10.0, alias="FUSEKI_TIMEOUT_LOCAL_S")
    fuseki_timeout_federated_s: float = Field(default=35.0, alias="FUSEKI_TIMEOUT_FEDERATED_S")

    # --- Redis (Cache-aside) ---
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    cache_ttl_local_s: int = Field(default=300, alias="CACHE_TTL_LOCAL_S")
    cache_ttl_federated_s: int = Field(default=3600, alias="CACHE_TTL_FEDERATED_S")

    # --- Linked Data / Namespaces ---
    iri_base: str = Field(default="http://tcc.br/", alias="IRI_BASE")

    # --- CORS (expõe X-Cache para instrumentação da Tela 1 — Bloco 5) ---
    cors_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        alias="CORS_ORIGINS",
    )

    @property
    def fuseki_inf_sparql_url(self) -> str:
        return f"{self.fuseki_url.rstrip('/')}/{self.fuseki_dataset_inf}/sparql"

    @property
    def fuseki_raw_sparql_url(self) -> str:
        return f"{self.fuseki_url.rstrip('/')}/{self.fuseki_dataset_raw}/sparql"

    @property
    def fuseki_ping_url(self) -> str:
        return f"{self.fuseki_url.rstrip('/')}/$/ping"

    @property
    def normalized_iri_base(self) -> str:
        return self.iri_base.rstrip("/") + "/"

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Retorna instância cacheada das configurações da API."""
    return Settings()
