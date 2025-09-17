from app.utils.celery_config import celery_app
from .ingest_utils import chunk_text, add_documents

@celery_app.task(name="assistant.ingest_text_task", queue="assistant_queue")
def ingest_text_task(org_id: str, doc_id: str, text: str) -> int:
    docs = chunk_text(text, {"org_id": org_id, "doc_id": doc_id})
    return add_documents(docs)
