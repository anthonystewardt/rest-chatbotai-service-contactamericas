# app/services/intents.py
INTENTS = {
  "consulta_saldo": {
     "utterances": ["saldo", "consultar saldo", "mi deuda", "debo algo"],
     "required_slots": ["dni"],
     "service_key": "consulta_saldo",
     "description": "Consulta el saldo por DNI"
  }
}

def match_intent(text: str) -> str | None:
    t = text.lower()
    if "saldo" in t or "pagar" in t:
        return "consulta_saldo"
    # agrega más reglas o un clasificador ML
    return None
