# -*- coding: utf-8 -*-
from typing import Tuple, Optional
import logging
from sqlmodel import select, Session
from app.models.chat import Conversation
from app.models.service import Service
from app.services.intents import INTENTS, match_intent
from app.services.service_caller import execute_service

log = logging.getLogger("dialog")

def _norm_status(v) -> str:
    if v is None: return "disabled"
    s = str(v).strip().lower()
    if s in ("active", "1", "true", "enabled"): return "active"
    return "disabled"

def start_or_update_dialog_state(conv: Conversation, intent_key: str) -> None:
    cfg = INTENTS[intent_key]
    conv.dialog_state = {
        "intent": intent_key,
        "required_slots": cfg["required_slots"],
        "filled": {s: None for s in cfg["required_slots"]},
        "next_slot": cfg["required_slots"][0] if cfg["required_slots"] else None,
    }

def pending_slot(conv: Conversation) -> Optional[str]:
    ds = conv.dialog_state or {}
    return ds.get("next_slot")

def fill_slot(conv: Conversation, slot_name: str, value: str) -> None:
    ds = conv.dialog_state or {}
    filled = ds.get("filled", {})
    if slot_name in filled:
        filled[slot_name] = value
    required = ds.get("required_slots", [])
    remaining = [s for s in required if not filled.get(s)]
    ds["next_slot"] = remaining[0] if remaining else None
    conv.dialog_state = ds

def all_slots_filled(conv: Conversation) -> bool:
    ds = conv.dialog_state or {}
    filled = ds.get("filled", {})
    return all(filled.get(s) for s in ds.get("required_slots", []))

def clear_dialog(conv: Conversation) -> None:
    conv.dialog_state = None

async def try_handle_business_flow(
    db: Session,
    conv: Conversation,
    user_text: str
) -> Tuple[bool, str]:
    """Sin org_id. Devuelve (handled, answer)."""
    if conv.dialog_state and conv.dialog_state.get("intent"):
        slot = pending_slot(conv)
        if slot:
            val = user_text.strip()
            if slot == "dni":
                digits = "".join(ch for ch in val if ch.isdigit())
                if len(digits) != 8:
                    return True, "Necesito tu DNI (8 dígitos). ¿Me lo compartes por favor?"
                val = digits
            fill_slot(conv, slot, val)

        slot = pending_slot(conv)
        if slot:
            prompts = {
                "dni": "Para consultar tu saldo necesito tu DNI (8 dígitos). ¿Cuál es?"
            }
            return True, prompts.get(slot, f"Necesito el dato '{slot}'. ¿Podrías compartirlo?")

        if all_slots_filled(conv):
            intent_key = conv.dialog_state["intent"]
            params = conv.dialog_state["filled"]

            try:
                data = await execute_service(db, INTENTS[intent_key]["service_key"], params)
            except Exception as e:
                clear_dialog(conv)
                return True, f"Ocurrió un error al consultar tu información. Intenta más tarde. Detalle: {e}"

            if data and not data.get("error"):
                if intent_key == "consulta_saldo":
                    saldo = (
                        data.get("saldo")
                        or data.get("data", {}).get("saldo")
                        or data.get("response", {}).get("saldo")
                    )
                    moneda = (
                        data.get("moneda")
                        or data.get("data", {}).get("moneda")
                        or data.get("response", {}).get("moneda")
                        or "PEN"
                    )
                    clear_dialog(conv)
                    if saldo is None:
                        return True, "No pude obtener tu saldo en este momento."
                    return True, f"Tu saldo pendiente es {saldo} {moneda}. ¿En qué más puedo ayudarte?"

                clear_dialog(conv)
                return True, "Operación completada. ¿En qué más puedo ayudarte?"

            clear_dialog(conv)
            err = data.get("error") if isinstance(data, dict) else "unknown"
            return True, f"No se pudo completar la operación ({err})."

    key = match_intent(user_text)
    if key:
        start_or_update_dialog_state(conv, key)
        slot = pending_slot(conv)
        if slot == "dni":
            return True, "Para ayudarte con tu saldo, necesito tu DNI (8 dígitos). ¿Cuál es?"
        return True, f"Necesito el dato '{slot}'. ¿Podrías compartirlo?"

    return False, ""