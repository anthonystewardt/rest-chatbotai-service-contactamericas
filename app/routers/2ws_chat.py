# app/routers/ws_chat.py
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlmodel import Session, select
from typing import List, Dict, Any
import json
import asyncio

from app.database import get_session
from app.models.chat import Conversation, MessageLog
from app.schemas.chat import HistoryItem

# Streaming real de tokens del LLM
from app.services.llm_stream import stream_answer
# Solo prepara el contexto (RAG + fallback web) sin invocar al LLM
from app.services.chat_orchestrator import prepare_context
from fastapi.encoders import jsonable_encoder

from langchain.schema import HumanMessage, AIMessage, SystemMessage, BaseMessage

router = APIRouter()


# ----------------------
# Helpers
# ----------------------
async def ws_send(ws: WebSocket, payload: Dict[str, Any]) -> None:
    """Enviar JSON con soporte para datetime y otros tipos."""
    await ws.send_text(json.dumps(jsonable_encoder(payload), ensure_ascii=False))


def load_history(db: Session, conversation_id: str, limit: int) -> List[HistoryItem]:
    """Carga historial completo ordenado; limita a los N más recientes si se pide."""
    rows = db.exec(
        select(MessageLog)
        .where(MessageLog.conversation_id == conversation_id)
        .order_by(MessageLog.created_at.asc())
    ).all()
    if limit:
        rows = rows[-limit:]
    return [HistoryItem(role=r.role, content=r.content, created_at=r.created_at) for r in rows]


def to_lc_messages(items: List[HistoryItem]) -> List[BaseMessage]:
    """Convierte historial a mensajes LangChain."""
    lc: List[BaseMessage] = []
    for h in items:
        if h.role == "user":
            lc.append(HumanMessage(content=h.content))
        elif h.role == "assistant":
            lc.append(AIMessage(content=h.content))
        else:
            lc.append(SystemMessage(content=h.content))
    return lc


# ----------------------
# WebSocket: chat en vivo
# ----------------------
@router.websocket("/ws/chat")
async def ws_chat(ws: WebSocket):
    await ws.accept()

    db: Session | None = None
    conversation_id: str | None = None
    org_id: str | None = None
    history_window: int = 12

    try:
        # 1) Primer mensaje debe ser JOIN
        raw = await ws.receive_text()
        join = json.loads(raw)

        if join.get("type") != "join":
            await ws_send(ws, {"type": "error", "message": "First message must be type=join"})
            await ws.close()
            return

        conversation_id = join.get("conversation_id")
        org_id = join.get("org_id")
        history_window = int(join.get("history_window", 12))

        if not conversation_id or not org_id:
            await ws_send(ws, {"type": "error", "message": "conversation_id and org_id are required"})
            await ws.close()
            return

        # 2) Abre sesión DB y valida conversación
        db = next(get_session())
        conv = db.get(Conversation, conversation_id)
        if not conv:
            await ws_send(ws, {"type": "error", "message": "Conversation not found"})
            await ws.close()
            return
        if conv.status != "active":
            await ws_send(ws, {"type": "error", "message": "Conversation is not active"})
            await ws.close()
            return

        # 3) Enviar historial inicial (ventana)
        hist = load_history(db, conversation_id, history_window)
        await ws_send(ws, {"type": "history", "messages": [h.dict() for h in hist]})

        # 4) Loop principal
        while True:
            incoming = await ws.receive_text()
            msg = json.loads(incoming)
            mtype = msg.get("type")

            if mtype != "user_message":
                await ws_send(ws, {"type": "error", "message": f"Unknown type '{mtype}'"})
                continue

            text = (msg.get("text") or "").strip()
            if not text:
                await ws_send(ws, {"type": "error", "message": "Empty text"})
                continue

            # 4.1) Persistir turno de usuario
            db.add(MessageLog(conversation_id=conversation_id, role="user", content=text))
            db.commit()

            # 4.2) Señal de typing
            await ws_send(ws, {"type": "typing_start"})

            # 4.3) Cargar historial actualizado y convertir a mensajes LC
            hist_items = load_history(db, conversation_id, history_window)
            lc_history = to_lc_messages(hist_items)

            # 4.4) Preparar contexto (RAG local + fallback web)
            context_str, sources, used_web, local_hits = prepare_context(org_id, text, k=6)

            # Si no hay contexto, evita alucinaciones
            if not context_str.strip():
                answer = ("No encontré información relevante en los documentos de la organización "
                          "ni en la web para esta consulta.")
                db.add(MessageLog(conversation_id=conversation_id, role="assistant", content=answer))
                db.commit()
                await ws_send(ws, {
                    "type": "assistant_done",
                    "answer": answer,
                    "sources": sources,
                    "used_web": used_web,
                    "local_hits": local_hits
                })
                await ws_send(ws, {"type": "typing_stop"})
                continue

            # 4.5) STREAMING REAL de tokens desde el LLM
            answer_parts: List[str] = []
            async for token in stream_answer(context_str, lc_history, text):
                if token:
                    answer_parts.append(token)
                    await ws_send(ws, {"type": "assistant_token", "token": token})
                    await asyncio.sleep(0)  # ceder el loop

            answer = "".join(answer_parts).strip()

            # 4.6) Persistir respuesta del asistente y cerrar turno
            db.add(MessageLog(conversation_id=conversation_id, role="assistant", content=answer))
            db.commit()

            await ws_send(ws, {
                "type": "assistant_done",
                "answer": answer,
                "sources": sources,
                "used_web": used_web,
                "local_hits": local_hits
            })
            await ws_send(ws, {"type": "typing_stop"})

    except WebSocketDisconnect:
        # Cliente cerró la conexión
        pass
    except Exception as e:
        try:
            await ws_send(ws, {"type": "error", "message": str(e)})
        except Exception:
            pass
    finally:
        if db:
            db.close()
        try:
            await ws.close()
        except Exception:
            pass
