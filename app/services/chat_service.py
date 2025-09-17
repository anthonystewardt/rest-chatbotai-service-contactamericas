from sqlmodel import Session, select
from typing import List
from app.models.chat import Conversation, MessageLog
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, AIMessage, SystemMessage

# modelo de ia (ajusta si quieres otro)
_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.2)

def create_conversation(db: Session, org_id: str, user_id: str, title: str | None = None) -> Conversation:
    conv = Conversation(org_id=org_id, user_id=user_id, status="active")
    if title:
        # solo si añadiste un campo title; si no lo tienes, quita esto.
        try:
            setattr(conv, "title", title)
        except Exception:
            pass
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv

def append_message(db: Session, conversation_id: str, role: str, content: str) -> MessageLog:
    msg = MessageLog(conversation_id=conversation_id, role=role, content=content)
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg

def _load_history(db: Session, conversation_id: str, limit: int) -> List[MessageLog]:
    q = (select(MessageLog)
         .where(MessageLog.conversation_id == conversation_id)
         .order_by(MessageLog.created_at.desc())
         .limit(limit))
    rows = list(reversed(db.exec(q).all()))
    return rows

def _to_langchain_messages(rows: List[MessageLog]):
    msgs = []
    for r in rows:
        if r.role == "user":
            msgs.append(HumanMessage(content=r.content))
        elif r.role == "assistant":
            msgs.append(AIMessage(content=r.content))
        else:
            msgs.append(SystemMessage(content=r.content))
    return msgs

def generate_answer_with_memory(db: Session, conversation_id: str, user_text: str, k: int = 12) -> str:
    """
    1) Carga últimos k mensajes como contexto.
    2) Invoca al LLM con historial + mensaje actual.
    3) Retorna la respuesta.
    """
    history_rows = _load_history(db, conversation_id, limit=k)
    lc_history = _to_langchain_messages(history_rows)
    lc_history.append(HumanMessage(content=user_text))

    answer = _llm.invoke(lc_history).content
    return answer
