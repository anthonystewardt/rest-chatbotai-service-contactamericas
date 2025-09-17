import os
from langchain_community.chat_message_histories import RedisChatMessageHistory

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

def get_history(session_id: str):
    return RedisChatMessageHistory(
        url=REDIS_URL,
        ttl=60*60*24*7,
        session_id=session_id
    )
