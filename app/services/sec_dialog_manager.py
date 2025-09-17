from typing import Tuple, Dict, Any, Optional
from app.services.intents import INTENTS, match_intent
from app.models.chat import Conversation
from app.services.sec_external_services import call_service

def start_or_update_dialog_state(conv: Conversation, intent_key: str) -> None:
    cfg = INTENTS[intent_key]
    if not conv.dialog_state or conv.dialog_state.get("intent") != intent_key:
        conv.dialog_state = {
            "intent": intent_key,
            "required_slots": cfg["required_slots"],
            "filled": {s: None for s in cfg["required_slots"]},
            "next_slot": cfg["required_slots"][0] if cfg["required_slots"] else None
        }

def fill_slot(conv: Conversation, slot_name: str, value: str) -> None:
    ds = conv.dialog_state or {}
    filled = ds.get("filled", {})
    if slot_name in filled:
        filled[slot_name] = value
    # determinar siguiente slot
    required = ds.get("required_slots", [])
    remaining = [s for s in required if not filled.get(s)]
    ds["next_slot"] = remaining[0] if remaining else None
    conv.dialog_state = ds

def pending_slot(conv: Conversation) -> Optional[str]:
    ds = conv.dialog_state or {}
    return ds.get("next_slot")

def all_slots_filled(conv: Conversation) -> bool:
    ds = conv.dialog_state or {}
    filled = ds.get("filled", {})
    return all(filled.get(s) for s in ds.get("required_slots", []))

def clear_dialog(conv: Conversation) -> None:
    conv.dialog_state = None

def try_handle_business_flow(conv: Conversation, user_text: str) -> Tuple[bool, str]:
    """
    Devuelve (handled, answer).
    handled=True si ya respondimos (pregunta de slot o respuesta del servicio).
    """
    # Si ya hay intent en curso:
    if conv.dialog_state and conv.dialog_state.get("intent"):
        slot = pending_slot(conv)
        if slot:
            # Extrae el valor del texto de usuario (a lo simple; luego puedes usar LLM o regex)
            value = user_text.strip()
            # validación sencilla para DNI (8 dígitos)
            if slot == "dni":
                digits = "".join(ch for ch in value if ch.isdigit())
                if len(digits) != 8:
                    return True, "Necesito tu DNI (8 dígitos). ¿Me lo compartes por favor?"
                value = digits

            fill_slot(conv, slot, value)
        
        # Si todavía faltan slots → preguntar el siguiente
        slot = pending_slot(conv)
        if slot:
            prompts = {
                "dni": "Para consultar tu saldo necesito tu DNI (8 dígitos). ¿Cuál es?"
            }
            return True, prompts.get(slot, f"Necesito el dato '{slot}'. ¿Podrías compartirlo?")
        
        # Si ya tenemos todo → invocar el servicio
        if all_slots_filled(conv):
            intent_key = conv.dialog_state["intent"]
            params = conv.dialog_state["filled"]
            try:
                data = call_service(INTENTS[intent_key]["service_key"], params)
            except Exception as e:
                clear_dialog(conv)
                return True, f"Ocurrió un error al consultar tu información. Intenta en unos minutos. Detalle: {e}"

            # Construir respuesta natural + follow-up
            if intent_key == "consulta_saldo":
                saldo = data.get("saldo")
                moneda = data.get("moneda", "PEN")
                clear_dialog(conv)
                return True, f"Tu saldo pendiente es {saldo} {moneda}. ¿En qué más puedo ayudarte?"

            # otros intents...
            clear_dialog(conv)
            return True, "Operación completada. ¿En qué más puedo ayudarte?"

    # No hay intent en curso: detectar si el texto sugiere iniciar uno
    key = match_intent(user_text)
    if key:
        start_or_update_dialog_state(conv, key)
        slot = pending_slot(conv)
        if slot == "dni":
            return True, "Para ayudarte con tu saldo, necesito tu DNI (8 dígitos). ¿Cuál es?"
        return True, f"Necesito el dato '{slot}'. ¿Podrías compartirlo?"
    
    return False, ""  # no handled, que lo atienda RAG
