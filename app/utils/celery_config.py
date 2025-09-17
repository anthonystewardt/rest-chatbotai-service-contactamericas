
import os
from celery import Celery

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

celery_app = Celery(
    "whatsapp_sender",
    broker=REDIS_URL,
    backend=REDIS_URL
)

celery_app.conf.task_routes = {
    "tasks.send_message_task": {"queue": "whatsapp_queue"},
    "assistant.ingest_text_task": {"queue": "assistant_queue"},  # <- si usarás la tarea de ingesta RAG
}