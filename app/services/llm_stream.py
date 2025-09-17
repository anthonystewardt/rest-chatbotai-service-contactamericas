# app/services/llm_stream.py
from typing import AsyncIterator, List
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.schema import BaseMessage

SYSTEM_PROMPT = (
    "Eres un asistente útil. Prioriza el CONTEXTO LOCAL de la empresa. "
    "Si no hay suficiente info local, usa el CONTEXTO WEB. "
    "Responde de forma concisa y cita doc_id o URL para hechos clave.\n\n"
    "CONTEXTO:\n{context}"
)

async def stream_answer(context: str, history: List[BaseMessage], question: str) -> AsyncIterator[str]:
    """
    Emite tokens de salida en tiempo real. Compatible con versiones nuevas de LangChain.
    """
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        MessagesPlaceholder("history"),
        ("human", "{question}"),
    ])

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0, streaming=True)

    chain = prompt | llm

    # --- Opción A: usar astream_events con el nombre de evento correcto ---
    async for event in chain.astream_events(
        {"context": context, "history": history, "question": question},
        version="v1",
    ):
        # En LangChain 0.2+ el evento correcto suele ser "on_chat_model_stream"
        if event["event"] in ("on_chat_model_stream", "on_llm_stream"):
            chunk = event["data"].get("chunk")
            if not chunk:
                continue
            token = getattr(chunk, "content", None)
            if token:
                yield token

    # --- Opción B (comentada): astream del LLM directamente ---
    # msgs = await prompt.ainvoke({"context": context, "history": history, "question": question})
    # async for chunk in llm.astream(msgs.to_messages()):
    #     if chunk and chunk.content:
    #         yield chunk.content
