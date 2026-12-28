"""Camada de cache-aside em Redis com chaves determinísticas `ativo:*` e degradação graciosa.

Alinhamento:
- Chaves sob prefixo `ativo:` garantem invalidação completa via `etl/load_fuseki.py`.
- TTL local padrão: 300 s; TTL federado (Wikidata Q4): 3600 s.
- Falhas transitórias do Redis não derrubam a API (fallback transparente para o Fuseki).
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from redis.asyncio import Redis
from redis.exceptions import RedisError

from api.settings import Settings

logger = logging.getLogger("api.cache")


# ------------------------------------------------------------------------------
# Geradores determinísticos de chaves (prefixo `ativo:*`)
# ------------------------------------------------------------------------------
def key_resumo(ticker: str, periodo: Optional[str] = None) -> str:
    return f"ativo:{ticker.upper()}:resumo:{(periodo or 'latest').upper()}"


def key_serie_trimestral(ticker: str) -> str:
    return f"ativo:{ticker.upper()}:serie-trimestral"


def key_noticias(
    ticker: str,
    conceito: Optional[str] = None,
    periodo: Optional[str] = None,
) -> str:
    conc = conceito.strip() if conceito else "all"
    per = (periodo or "latest").upper()
    return f"ativo:{ticker.upper()}:noticias:{conc}:{per}"


def key_hierarquia(ticker: str, periodo: str, codigo_raiz: str) -> str:
    return f"ativo:{ticker.upper()}:hierarquia:{periodo.upper()}:{codigo_raiz.strip()}"


def key_enriquecimento(ticker: str) -> str:
    return f"ativo:{ticker.upper()}:enriquecimento"


def key_data_rdf(ticker: str, fmt: str) -> str:
    return f"ativo:{ticker.upper()}:data:{fmt.lower()}"


class RedisCache:
    """Cliente assíncrono Redis para operações de cache-aside da API."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._redis: Optional[Redis] = None

    async def start(self) -> None:
        if self._redis is None:
            self._redis = Redis.from_url(
                self._settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=2.0,
                socket_timeout=2.0,
            )

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None

    async def ping(self) -> bool:
        """Verifica conectividade com o Redis (`PING` -> `True`)."""
        if self._redis is None:
            return False
        try:
            return bool(await self._redis.ping())
        except RedisError as exc:
            logger.warning("Redis PING falhou (%s): %s", self._settings.redis_url, exc)
            return False

    async def get_text(self, key: str) -> Optional[str]:
        """Recupera valor textual do cache; retorna None em MISS ou erro do Redis."""
        if self._redis is None:
            return None
        try:
            return await self._redis.get(key)
        except RedisError as exc:
            logger.warning("Redis GET falhou para '%s' (seguindo sem cache): %s", key, exc)
            return None

    async def set_text(self, key: str, value: str, ttl_s: int) -> bool:
        """Grava valor textual com TTL em segundos; retorna False em caso de erro."""
        if self._redis is None:
            return False
        try:
            await self._redis.set(key, value, ex=ttl_s)
            return True
        except RedisError as exc:
            logger.warning("Redis SET falhou para '%s' (ignorado): %s", key, exc)
            return False

    async def get_json(self, key: str) -> Optional[Any]:
        """Recupera payload JSON desserializado do cache."""
        raw = await self.get_text(key)
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Valor corrompido no Redis para chave '%s'; ignorando.", key)
            return None

    async def set_json(self, key: str, payload: Any, ttl_s: int) -> bool:
        """Serializa payload em JSON compacto e grava no cache com TTL."""
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        return await self.set_text(key, encoded, ttl_s)

    async def invalidate_prefix(self, pattern: str = "ativo:*") -> int:
        """Remove todas as chaves correspondentes ao padrão via SCAN não-bloqueante."""
        if self._redis is None:
            return 0
        try:
            keys = [key async for key in self._redis.scan_iter(match=pattern)]
            if not keys:
                return 0
            deleted = await self._redis.delete(*keys)
            return int(deleted)
        except RedisError as exc:
            logger.warning("Redis invalidate_prefix('%s') falhou: %s", pattern, exc)
            return 0
