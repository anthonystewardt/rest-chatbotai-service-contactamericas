# app/routers/chat.py
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from typing import List, Dict, Any

from app.database import get_session
from app.models.chat import Conversation, MessageLog
from app.schemas.chat import (
    StartChatReq, StartChatRes,
    SendMsgReq, SendMsgRes,
    GetHistoryRes, HistoryItem,
)

import logging
log = logging.getLogger("chat")
logging.basicConfig(level=logging.INFO)

# IA / RAG
from app.services.llm_simple import llm_answer
from app.services.chat_orchestrator import prepare_context

# Flujos de negocio (intents / slots / servicios)
from app.services.dialog_manager import try_handle_business_flow

router = APIRouter()


def load_history(db: Session, conversation_id: str, limit: int) -> List[HistoryItem]:
    rows = db.exec(
        select(MessageLog)
        .where(MessageLog.conversation_id == conversation_id)
        .order_by(MessageLog.created_at.asc())
    ).all()
    if limit:
        rows = rows[-limit:]
    return [HistoryItem(role=r.role, content=r.content, created_at=r.created_at) for r in rows]


@router.post("/start", response_model=StartChatRes)
def start_chat(req: StartChatReq, db: Session = Depends(get_session)):
    conv = Conversation(org_id=req.org_id, user_id=(req.user_id or ""), status="active")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return StartChatRes(conversation_id=conv.id)


# @router.post("/send", response_model=SendMsgRes)
# async def send_message(req: SendMsgReq, db: Session = Depends(get_session)):
#     conv = db.get(Conversation, req.conversation_id)
#     if not conv:
#         raise HTTPException(status_code=404, detail="Conversation not found")
#     if conv.status != "active":
#         raise HTTPException(status_code=400, detail="Conversation is not active")

#     org_id = conv.org_id
#     text = (req.text or "").strip()
#     if not text:
#         raise HTTPException(status_code=400, detail="Empty text")

#     # 1) Persist user turn
#     db.add(MessageLog(conversation_id=conv.id, role="user", content=text))
#     db.commit()

#     # 2) Business flow (intents/slots/services)
#     handled, business_answer = await try_handle_business_flow(db, conv, org_id, text)
#     db.add(conv)  # por si dialog_state cambió
#     db.commit()

#     if handled:
#         # Guardar respuesta de negocio
#         db.add(MessageLog(conversation_id=conv.id, role="assistant", content=business_answer))
#         db.commit()
#         return SendMsgRes(
#             conversation_id=conv.id,
#             answer=business_answer,
#             sources=[],           # viene de servicio, no de RAG
#             used_web=False,
#             local_hits=0,
#         )

#     # 3) RAG (local + web opcional)
#     allow_web = getattr(req, "allow_web", True)
#     context_str, sources, used_web, local_hits = prepare_context(
#         org_id=org_id,
#         user_text=text,       # <--- clave correcta
#         k=getattr(req, "k", 12),
#         allow_web=allow_web,
#     )

#     if not context_str.strip():
#         answer = "No encontré información en tus documentos ni en la web para esta consulta."
#         db.add(MessageLog(conversation_id=conv.id, role="assistant", content=answer))
#         db.commit()
#         return SendMsgRes(
#             conversation_id=conv.id,
#             answer=answer,
#             sources=sources,
#             used_web=used_web,
#             local_hits=local_hits,
#         )

#     # # 4) LLM (no streaming)
#     # history_items = load_history(db, conv.id, getattr(req, "history_window", 12))
#     # answer = llm_answer(context_str, history_items, text).strip()

#     # >>> NUEVO: cargar historial (p.ej. últimos 12)
#     history_window = getattr(req, "history_window", 12)
#     history_items = load_history(db, conv.id, limit=history_window)

#     # 4) LLM (no streaming) -- AHORA sí pasamos historial real
#     answer = llm_answer(context_str, history_items, text).strip()
#     if answer:
#         answer = f"{answer}\n\n¿En qué más puedo ayudarte?"

#     # 5) Persist assistant turn
#     db.add(MessageLog(conversation_id=conv.id, role="assistant", content=answer))
#     db.commit()

#     return SendMsgRes(
#         conversation_id=conv.id,
#         answer=answer,
#         sources=sources,
#         used_web=used_web,
#         local_hits=local_hits,
#     )

@router.post("/send", response_model=SendMsgRes)
async def send_message(req: SendMsgReq, db: Session = Depends(get_session)):
    conv = db.get(Conversation, req.conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv.status != "active":
        raise HTTPException(status_code=400, detail="Conversation is not active")

    text = (req.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty text")

    # 1) Persist user turn
    db.add(MessageLog(conversation_id=conv.id, role="user", content=text))
    db.commit()

    # 2) Business flow (sin org_id)
    handled, business_answer = await try_handle_business_flow(db, conv, text)
    db.add(conv); db.commit()

    if handled:
        db.add(MessageLog(conversation_id=conv.id, role="assistant", content=business_answer))
        db.commit()
        return SendMsgRes(conversation_id=conv.id, answer=business_answer, sources=[], used_web=False, local_hits=0)

    # 3) RAG sin org_id
    allow_web = getattr(req, "allow_web", True)
    context_str, sources, used_web, local_hits = prepare_context(
        user_text=text,
        k=getattr(req, "k", 12),
        allow_web=allow_web,
    )

    if not context_str.strip():
        answer = "No encontré información en tus documentos ni en la web para esta consulta."
        db.add(MessageLog(conversation_id=conv.id, role="assistant", content=answer)); db.commit()
        return SendMsgRes(conversation_id=conv.id, answer=answer, sources=sources, used_web=used_web, local_hits=local_hits)

    history_window = getattr(req, "history_window", 12)
    history_items = load_history(db, conv.id, limit=history_window)

    answer = llm_answer(context_str, history_items, text).strip()
    if answer:
        answer = f"{answer}\n\n¿En qué más puedo ayudarte?"

    db.add(MessageLog(conversation_id=conv.id, role="assistant", content=answer)); db.commit()

    return SendMsgRes(conversation_id=conv.id, answer=answer, sources=sources, used_web=used_web, local_hits=local_hits)
    

@router.get("/history/{conversation_id}", response_model=GetHistoryRes)
def get_history(conversation_id: str, db: Session = Depends(get_session)):
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversación no encontrada")

    rows = db.exec(
        select(MessageLog)
        .where(MessageLog.conversation_id == conversation_id)
        .order_by(MessageLog.created_at.asc())
    ).all()

    return GetHistoryRes(
        conversation_id=conv.id,
        status=conv.status,
        messages=[HistoryItem(role=r.role, content=r.content, created_at=r.created_at) for r in rows],
    )
