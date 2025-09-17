# app/schemas/assistant.py
from pydantic import BaseModel

class IngestRequest(BaseModel):
    org_id: str
    doc_id: str
    text: str

class AskRequest(BaseModel):
    user_id: str
    org_id: str
    question: str
    k: int = 4
