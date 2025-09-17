# app/schemas/chat.py
from pydantic import BaseModel, Field
from typing import Optional, List, Dict
from datetime import datetime

class StartChatReq(BaseModel):
    org_id: str
    user_id: str
    title: Optional[str] = None

class SendMsgReq(BaseModel):
    conversation_id: str
    text: str
    k: int = 12
    allow_web: bool = True           # opcional
    history_window: int = 12         # opcional

class StartChatRes(BaseModel):
    conversation_id: str

class SendMsgRes(BaseModel):
    conversation_id: str
    answer: str
    sources: List[Dict] = Field(default_factory=list)
    used_web: bool = False
    local_hits: int = 0

class HistoryItem(BaseModel):
    role: str
    content: str
    created_at: datetime

class GetHistoryRes(BaseModel):
    conversation_id: str
    status: str
    messages: List[HistoryItem]
