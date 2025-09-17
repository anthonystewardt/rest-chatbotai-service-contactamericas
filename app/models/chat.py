# app/models/chat.py
from sqlmodel import SQLModel, Field, Relationship
from typing import Optional, List, Dict, Any
from datetime import datetime
import uuid

# 👇 añade estos imports
from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import JSONB  # si NO usas Postgres, usa: from sqlalchemy.types import JSON

class Conversation(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    org_id: str
    user_id: str
    status: str = "active"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # 👇 NUEVO: estado del diálogo (intent y slots)
    dialog_state: Optional[Dict[str, Any]] = Field(
        default=None,
        sa_column=Column(JSONB)  # si no es Postgres, cambia a Column(JSON)
    )

    messages: List["MessageLog"] = Relationship(back_populates="conversation")


class MessageLog(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    conversation_id: str = Field(foreign_key="conversation.id")
    role: str  # "user" | "assistant" | "system"
    content: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

    conversation: Conversation = Relationship(back_populates="messages")


class UserProfile(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    org_id: str
    user_id: str
    full_name: Optional[str] = None
    dni: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    updated_at: datetime = Field(default_factory=datetime.utcnow)
