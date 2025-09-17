# app/routers/services.py
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from typing import List

from app.database import get_session
from app.models.service import Service
from app.schemas.service import (
    ServiceCreate, ServiceUpdate, ServiceOut,
)

router = APIRouter(prefix="/services", tags=["services"])

def _val(x):
    return getattr(x, "value", x)

# return all services
@router.get("/all", response_model=List[ServiceOut])
def list_services(db: Session = Depends(get_session)):
    # Correcto: primero construyes el select, luego ejecutas, y al final .all()
    rows = db.exec(select(Service)).all()

    return [
        ServiceOut(
            id=r.id,
            org_id=r.org_id,
            key=r.key,
            name=r.name,
            method=r.method,
            url=r.url,
            auth_type=r.auth_type or "none",
            auth_token_env=r.auth_token_env,
            api_key_header=r.api_key_header,
            api_key_env=r.api_key_env,
            headers=r.headers,
            query_params=r.query_params,
            body_template=r.body_template,
            timeout_ms=r.timeout_ms,
            status=r.status,
            environment=r.environment,
        )
        for r in rows
    ]


@router.post("", response_model=ServiceOut)
def create_service(payload: ServiceCreate, db: Session = Depends(get_session)):
    # Verifica unicidad por org_id+key si aplica
    existing = db.exec(
        select(Service).where(
            (Service.org_id == payload.org_id) & (Service.key == payload.key)
        )
    ).first()
    if existing:
        raise HTTPException(400, "Service key already exists for this org")

    # Enum -> str
    svc = Service(
      org_id=payload.org_id,
      key=payload.key,
      name=payload.name,
      method=_val(payload.method),           # "GET" | "POST" | ...
      url=payload.url,
      auth_type=_val(payload.auth_type),     # "none" | "Bearer" | "APIKey" | None
      auth_token_env=payload.auth_token_env,
      api_key_header=payload.api_key_header,
      api_key_env=payload.api_key_env,
      description=payload.description,
      headers=payload.headers or {},
      query_params=payload.query_params or {},
      body_template=payload.body_template,   # para GET normalmente None
      timeout_ms=payload.timeout_ms or 15000,
      status=_val(payload.status),           # "active" | "disabled"
      environment=_val(payload.environment), # "DEV" | "PROD"
    )

    db.add(svc)
    db.commit()
    db.refresh(svc)

    return ServiceOut(
        id=svc.id,
        org_id=svc.org_id,
        key=svc.key,
        name=svc.name,
        method=svc.method,          # ya es str compatible con Enum en respuesta
        url=svc.url,
        auth_type=svc.auth_type or "none",
        auth_token_env=svc.auth_token_env,
        api_key_header=svc.api_key_header,
        description=svc.description,
        api_key_env=svc.api_key_env,
        headers=svc.headers,
        query_params=svc.query_params,
        body_template=svc.body_template,
        timeout_ms=svc.timeout_ms,
        status=svc.status,
        environment=svc.environment,
    )

@router.get("", response_model=List[ServiceOut])
def list_services(org_id: str, db: Session = Depends(get_session)):
    rows = db.exec(select(Service).where(Service.org_id == org_id)).all()
    return [
        ServiceOut(
            id=r.id,
            org_id=r.org_id,
            key=r.key,
            name=r.name,
            method=r.method,
            url=r.url,
            auth_type=r.auth_type or "none",
            auth_token_env=r.auth_token_env,
            api_key_header=r.api_key_header,
            api_key_env=r.api_key_env,
            headers=r.headers,
            query_params=r.query_params,
            body_template=r.body_template,
            timeout_ms=r.timeout_ms,
            status=r.status,
            environment=r.environment,
        )
        for r in rows
    ]

@router.patch("/{service_id}", response_model=ServiceOut)
def update_service(service_id: int, payload: ServiceUpdate, db: Session = Depends(get_session)):
    svc = db.get(Service, service_id)
    if not svc:
        raise HTTPException(404, "Service not found")

    # Solo actualiza lo presente; convierte Enum -> str donde aplique
    if payload.name is not None:
        svc.name = payload.name
    if payload.method is not None:
        svc.method = str(payload.method)
    if payload.url is not None:
        svc.url = payload.url

    if payload.auth_type is not None:
        svc.auth_type = str(payload.auth_type)
    if payload.auth_token_env is not None:
        svc.auth_token_env = payload.auth_token_env
    if payload.api_key_header is not None:
        svc.api_key_header = payload.api_key_header
    if payload.api_key_env is not None:
        svc.api_key_env = payload.api_key_env

    if payload.headers is not None:
        svc.headers = payload.headers
    if payload.query_params is not None:
        svc.query_params = payload.query_params
    if payload.body_template is not None:
        svc.body_template = payload.body_template

    if payload.timeout_ms is not None:
        svc.timeout_ms = payload.timeout_ms
    if payload.status is not None:
        svc.status = str(payload.status)
    if payload.environment is not None:
        svc.environment = str(payload.environment)

    db.add(svc)
    db.commit()
    db.refresh(svc)

    return ServiceOut(
        id=svc.id,
        org_id=svc.org_id,
        key=svc.key,
        name=svc.name,
        method=svc.method,
        url=svc.url,
        auth_type=svc.auth_type or "none",
        auth_token_env=svc.auth_token_env,
        api_key_header=svc.api_key_header,
        api_key_env=svc.api_key_env,
        headers=svc.headers,
        query_params=svc.query_params,
        body_template=svc.body_template,
        timeout_ms=svc.timeout_ms,
        status=svc.status,
        environment=svc.environment,
    )
