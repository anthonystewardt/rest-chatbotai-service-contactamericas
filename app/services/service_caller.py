# app/services/service_caller.py
from __future__ import annotations

import os
from typing import Dict
import httpx
from sqlmodel import select

from app.models.service import Service


def _build_auth_headers(svc: Service) -> Dict[str, str]:
    headers: Dict[str, str] = {}
    at = (svc.auth_type or "").lower()
    if at == "bearer" and svc.auth_token_env:
        token = os.getenv(svc.auth_token_env, "")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    elif at == "apikey" and svc.api_key_header and svc.api_key_env:
        api_key = os.getenv(svc.api_key_env, "")
        if api_key:
            headers[svc.api_key_header] = api_key
    return headers


def _render_body(template: dict | None, params: dict | None) -> dict | None:
    if not template:
        return None
    import copy
    body = copy.deepcopy(template)

    def _rep(v):
        if isinstance(v, str):
            for k, val in (params or {}).items():
                v = v.replace("{"+k+"}", str(val))
            return v
        if isinstance(v, dict):
            return {kk: _rep(vv) for kk, vv in v.items()}
        if isinstance(v, list):
            return [_rep(x) for x in v]
        return v

    return _rep(body)


async def execute_service(db, service_key: str, params: dict) -> dict:
    """Busca por key (sin org_id) y llama el endpoint configurado."""
    svc = db.exec(
        select(Service).where(
            (Service.key == service_key) & (Service.status == "active")
        )
    ).first()
    if not svc:
        return {"error": "service_not_found", "detail": f"No hay Service activo '{service_key}'"}

    # URL templating
    url = svc.url or ""
    for k, v in (params or {}).items():
        url = url.replace("{"+k+"}", str(v))

    # Si algún param no fue usado en el path, lo mandamos por query
    query = dict(svc.query_params or {})
    for k, v in (params or {}).items():
        if "{"+k+"}" not in (svc.url or ""):
            query.setdefault(k, v)

    headers = dict(svc.headers or {})
    headers.update(_build_auth_headers(svc))

    method = (svc.method or "GET").upper()
    timeout = httpx.Timeout((svc.timeout_ms or 15000) / 1000.0)

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            if method == "GET":
                resp = await client.get(url, params=query, headers=headers)
            else:
                resp = await client.request(
                    method, url, params=query,
                    json=_render_body(svc.body_template, params),
                    headers=headers
                )

        if not (200 <= resp.status_code < 300):
            return {"error": "http_error", "status_code": resp.status_code, "text": resp.text[:2000]}
        try:
            return resp.json()
        except Exception:
            return {"error": "invalid_json", "text": resp.text[:2000]}
    except httpx.ReadTimeout:
        return {"error": "timeout"}
    except Exception as e:
        return {"error": "unexpected_error", "detail": str(e)}
