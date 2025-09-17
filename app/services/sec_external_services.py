import os, requests
from typing import Dict, Any
import httpx

SALDO_BASE_URL = os.getenv("SALDO_BASE_URL", "http://localhost:8000")

SERVICES = {
    "consulta_saldo": {
        "method": "POST",
        "url": os.getenv("SALDO_URL", "https://api.mi-backend.com/saldo"),
        "auth": {"type": "bearer", "token_env": "SALDO_BEARER"},
        "headers": {"Content-Type": "application/json"},
        "body_template": lambda params: {"dni": params["dni"]},
        "response_mapping": lambda rjson: {
            "saldo": rjson.get("saldo"),
            "moneda": rjson.get("moneda", "PEN")
        }
    }
}

async def get_saldo_by_dni(dni: str) -> dict | None:
    url = f"{SALDO_BASE_URL}/saldos/dni/{dni}"
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(url)
        if r.status_code == 200:
            data = r.json()
            # Esperado: {"saldo": {..., "response": {"saldo": 105.9, "moneda": "PEN"}}}
            return data.get("saldo", {}).get("response")
        return None


def call_service(service_key: str, params: Dict[str, Any]) -> Dict[str, Any]:
    cfg = SERVICES[service_key]
    url = cfg["url"]
    method = cfg["method"]
    headers = dict(cfg.get("headers", {}))

    # auth
    if cfg.get("auth", {}).get("type") == "bearer":
        token = os.getenv(cfg["auth"]["token_env"], "")
        if token:
            headers["Authorization"] = f"Bearer {token}"

    body = cfg["body_template"](params)
    resp = requests.request(method, url, json=body, headers=headers, timeout=8)
    resp.raise_for_status()
    data = resp.json()
    return cfg["response_mapping"](data)
