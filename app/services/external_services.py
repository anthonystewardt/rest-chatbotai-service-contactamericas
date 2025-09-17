import os
import requests
import httpx
from typing import Dict, Any

# Base URL de tu propio backend (FastAPI)
SALDO_BASE_URL = os.getenv("SALDO_BASE_URL", "http://localhost:8000")

# Configuración de servicios externos (ejemplo: API REST de terceros)
SERVICES = {
    "consulta_saldo": {
        "method": "POST",
        "url": os.getenv("SALDO_URL", "https://api.mi-backend.com/saldo"),
        "auth": {"type": "bearer", "token_env": "SALDO_BEARER"},
        "headers": {"Content-Type": "application/json"},
        "body_template": lambda params: {"dni": params["dni"]},
        "response_mapping": lambda rjson: {
            "saldo": rjson.get("saldo"),
            "moneda": rjson.get("moneda", "PEN"),
        },
    }
}


# ---------------------------------------------------------------------
# 1) Llamada a TU propio backend (GET /saldos/dni/{dni})
# ---------------------------------------------------------------------
async def get_saldo_by_dni(dni: str) -> dict | None:
    """
    Consulta el saldo desde el backend FastAPI por DNI.

    Espera que el endpoint devuelva algo como:
    {
      "saldo": {
        "response": { "saldo": 105.9, "moneda": "PEN" }
      }
    }
    """
    url = f"{SALDO_BASE_URL}/saldos/dni/{dni}"
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(url)
        if r.status_code == 200:
            data = r.json()
            return data.get("saldo", {}).get("response")
        return None


# ---------------------------------------------------------------------
# 2) Llamada a un servicio externo (POST)
# ---------------------------------------------------------------------
def call_service(service_key: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Llama a un servicio externo definido en SERVICES.
    Ejemplo: consulta saldo en otro backend vía POST.
    """
    cfg = SERVICES[service_key]
    url = cfg["url"]
    method = cfg["method"]
    headers = dict(cfg.get("headers", {}))

    # auth tipo Bearer
    if cfg.get("auth", {}).get("type") == "bearer":
        token = os.getenv(cfg["auth"]["token_env"], "")
        if token:
            headers["Authorization"] = f"Bearer {token}"

    # armar el body dinámicamente
    body = cfg["body_template"](params)

    # llamada HTTP sincrónica
    resp = requests.request(method, url, json=body, headers=headers, timeout=8)
    resp.raise_for_status()
    data = resp.json()

    # mapear la respuesta al formato común
    return cfg["response_mapping"](data)
