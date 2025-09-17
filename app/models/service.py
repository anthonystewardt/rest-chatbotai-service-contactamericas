# app/models/service.py
from __future__ import annotations

from typing import Optional
from datetime import datetime

from sqlmodel import SQLModel, Field
from sqlalchemy import Column as SAColumn, JSON


class Service(SQLModel, table=True):
    """
    Service externo configurable por organización.
    Evitamos Literals/Enums para que SQLModel no intente introspecciones raras.
    Los dicts se guardan como JSON nativo.
    """
    id: Optional[int] = Field(default=None, primary_key=True)

    # Identificación
    org_id: str = Field(index=True)
    key: str = Field(index=True)           # p.ej. "balance_inquiry"
    name: str                               # p.ej. "Consulta de Saldo"

    # Endpoint
    method: str                             # "GET" | "POST" | "PUT" | ...
    url: str

    # Auth (opcionales)
    auth_type: Optional[str] = None         # "Bearer" | "APIKey" | None
    auth_token_env: Optional[str] = None    # nombre de env var si es Bearer
    api_key_header: Optional[str] = None    # p.ej. "X-API-Key"
    api_key_env: Optional[str] = None       # nombre de env var si APIKey
    description: Optional[str] = None
    # Config request (JSON)
    headers: Optional[dict] = Field(default=None, sa_column=SAColumn(JSON))
    query_params: Optional[dict] = Field(default=None, sa_column=SAColumn(JSON))
    body_template: Optional[dict] = Field(default=None, sa_column=SAColumn(JSON))

    timeout_ms: int = 15000

    # Estado/entorno (usa str, no Literal)
    status: str = "active"                  # "active" | "disabled"
    environment: str = "DEV"                # "DEV" | "PROD"

    # Tiempos
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Si quieres unicidad por org+key:
    __table_args__ = (
        # UniqueConstraint('org_id', 'key', name='uq_service_org_key'),  # descomenta si usas Alembic
    )
