"""Modelos Pydantic para documentação OpenAPI (`/docs`) e contratos de erro."""

from __future__ import annotations

from typing import Dict, Optional

from pydantic import BaseModel


class DependencyHealth(BaseModel):
    status: str
    url: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    dependencies: Dict[str, DependencyHealth]


class ErrorResponse(BaseModel):
    detail: str
    upstream: Optional[str] = None
