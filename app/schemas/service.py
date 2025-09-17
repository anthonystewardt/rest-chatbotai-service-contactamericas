# app/schemas/service.py
from __future__ import annotations
from typing import Optional, Dict, Any
from enum import Enum
from pydantic import BaseModel

# Enums SOLO para la API. En BD guardamos strings simples.
class ServiceEnv(str, Enum):
    DEV = "DEV"
    PROD = "PROD"

class ServiceStatus(str, Enum):
    active = "active"
    disabled = "disabled"

class ServiceAuthType(str, Enum):
    none = "none"
    Bearer = "Bearer"
    APIKey = "APIKey"

class HttpMethod(str, Enum):
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"
    PATCH = "PATCH"

class ServiceBase(BaseModel):
    key: str
    name: str
    method: HttpMethod
    url: str

    auth_type: Optional[ServiceAuthType] = ServiceAuthType.none
    auth_token_env: Optional[str] = None
    api_key_header: Optional[str] = None
    api_key_env: Optional[str] = None
    description: Optional[str] = None

    headers: Optional[Dict[str, Any]] = None
    query_params: Optional[Dict[str, Any]] = None
    body_template: Optional[Dict[str, Any]] = None

    timeout_ms: int = 15000
    status: ServiceStatus = ServiceStatus.active
    environment: ServiceEnv = ServiceEnv.DEV

class ServiceCreate(ServiceBase):
    org_id: str

class ServiceUpdate(BaseModel):
    name: Optional[str] = None
    method: Optional[HttpMethod] = None
    url: Optional[str] = None

    auth_type: Optional[ServiceAuthType] = None
    auth_token_env: Optional[str] = None
    api_key_header: Optional[str] = None
    api_key_env: Optional[str] = None
    description: Optional[str] = None 

    headers: Optional[Dict[str, Any]] = None
    query_params: Optional[Dict[str, Any]] = None
    body_template: Optional[Dict[str, Any]] = None

    timeout_ms: Optional[int] = None
    status: Optional[ServiceStatus] = None
    environment: Optional[ServiceEnv] = None

class ServiceOut(ServiceBase):
    id: int
    org_id: str
