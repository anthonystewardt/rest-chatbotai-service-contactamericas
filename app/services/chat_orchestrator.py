from sqlmodel import Session, select
from typing import Tuple, List, Dict, Any
import os

from langchain.schema import HumanMessage, AIMessage, SystemMessage  # 👈 necesarios
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import StrOutputParser
from langchain_community.tools.tavily_search import TavilySearchResults

from app.services.assistant.rag import get_vectorstore
from app.models.chat import MessageLog


MIN_RELEVANCE = 0.25   # 👈 ajusta 0.20–0.35 según tus embeddings
MAX_CTX_CHARS = 12000  # para no pasar de tokens


# ---- helpers ----
def format_docs(docs):
    return "\n---\n".join(
        f"{d.page_content}\n(doc: {d.metadata.get('doc_id','desconocido')})"
        for d in docs or []
    )

def _truncate(s: str, n: int) -> str:
    return s if len(s) <= n else s[:n] + "\n... [truncated]"

def _enough_context(docs, min_chars: int = 200) -> bool:
    if not docs:
        return False
    total = sum(len(getattr(d, "page_content", "") or "") for d in docs)
    return total >= min_chars

def _format_web_results(results: list[dict]) -> str:
    lines = []
    for r in results or []:
        content = r.get("content") or ""
        url = r.get("url") or ""
        title = r.get("title") or ""
        lines.append(f"{title}\n{content}\nFuente: {url}")
    return "\n---\n".join(lines)

def _load_history(db: Session, conversation_id: str, limit: int) -> List[MessageLog]:
    q = (
        select(MessageLog)
        .where(MessageLog.conversation_id == conversation_id)
        .order_by(MessageLog.created_at.desc())
        .limit(limit)
    )
    return list(reversed(db.exec(q).all()))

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

# ---- core turn ----
# def run_chat_turn(
#     db: Session,
#     conversation_id: str,
#     org_id: str,
#     user_text: str,
#     k: int = 4,
#     history_window: int = 12,
# ) -> Tuple[str, bool, int, List[dict]]:
#     """
#     Memoria (Conversation/MessageLog) + RAG por org + fallback web (Tavily).
#     Retorna: (answer, used_web, local_hits, sources)
#     """
#     # 1) memoria
#     history_rows = _load_history(db, conversation_id, limit=history_window)
#     lc_history = _to_langchain_messages(history_rows)

#     # 2) RAG local por org
#     vs = get_vectorstore()
#     retriever = vs.as_retriever(
#     search_type="similarity",
#     search_kwargs={
#         "k": max(6, k),
#         "filter": {"org_id": org_id},
#     },
# )
#     local_docs = retriever.invoke(user_text)

#     # Fallback opcional si no hay nada
#     if not local_docs:
#         retriever = vs.as_retriever(search_type="similarity", search_kwargs={"k": 8})
#         local_docs = retriever.invoke(user_text)
#     local_hits = len(local_docs)

#     # 3) contexto: local o web
#     used_web = False
#     sources: List[dict]
#     if _enough_context(local_docs):
#         context_str = _format_docs(local_docs)
#         sources = [
#             {"type": "chroma", "doc_id": d.metadata.get("doc_id"), "org_id": d.metadata.get("org_id")}
#             for d in local_docs
#         ]
#     else:
#         tavily = TavilySearchResults(api_key=os.getenv("TAVILY_API_KEY"), max_results=5)
#         try:
#             web_results = tavily.invoke({"query": user_text})
#         except Exception:
#             web_results = []
#         context_str = _format_web_results(web_results)
#         used_web = True
#         sources = [{"type": "web", "title": r.get("title"), "url": r.get("url")} for r in (web_results or [])]

#     # 4) prompt con memoria + contexto
#     SYSTEM = (
#         "Eres un asistente útil. Prioriza el contexto LOCAL (documentos de la empresa). "
#         "Si no hay info local suficiente, usa contexto WEB. "
#         "Sé conciso y cita (doc_id o URL) cuando afirmes datos clave.\n\nContexto:\n{context}"
#     )
#     prompt = ChatPromptTemplate.from_messages([
#         ("system", SYSTEM),
#         MessagesPlaceholder("history"),
#         ("human", "{question}")
#     ])
#     llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
#     chain = prompt | llm | StrOutputParser()

#     answer = chain.invoke({
#         "context": context_str,   # str
#         "history": lc_history,    # List[BaseMessage]
#         "question": user_text     # str
#     })
#     return answer, used_web, local_hits, sources


def run_chat_turn(
    db: Session,
    conversation_id: str,
    org_id: str,
    user_text: str,
    k: int = 4,
    history_window: int = 12,
    allow_web: bool = True,     # 👈 si no usas schema, pásalo True desde el router
) -> Tuple[str, bool, int, List[dict]]:
    # 1) memoria
    history_rows = _load_history(db, conversation_id, limit=history_window)
    lc_history = _to_langchain_messages(history_rows)

    # 2) RAG local con scores
    vs = get_vectorstore()
    # Devuelve [(Document, score)]
    local_hits_scored = vs.similarity_search_with_relevance_scores(
        query=user_text,
        k=max(6, k),   # trae un poco más
        filter={"org_id": org_id},
    )

    # Filtra por umbral
    filtered = [(d, s) for (d, s) in local_hits_scored if (s or 0) >= MIN_RELEVANCE]
    local_docs = [d for (d, _) in filtered]
    local_hits = len(local_docs)

    used_web = False
    sources: List[dict] = []

    if local_hits > 0:
        context_str = _format_docs(local_docs)
        sources = [{"type": "chroma",
                    "doc_id": d.metadata.get("doc_id"),
                    "org_id": d.metadata.get("org_id")} for d in local_docs]
    else:
        # 3) Fallback WEB si está permitido
        if allow_web and os.getenv("TAVILY_API_KEY"):
            tavily = TavilySearchResults(api_key=os.getenv("TAVILY_API_KEY"), max_results=5)
            try:
                web_results = tavily.invoke({"query": user_text}) or []
            except Exception:
                web_results = []
            if web_results:
                used_web = True
                context_str = _format_web_results(web_results)
                sources = [{"type":"web", "title": r.get("title"), "url": r.get("url")} for r in web_results]
            else:
                context_str = ""
        else:
            context_str = ""

    # Si no hay ningún contexto, responde “no encontré” explícitamente para no alucinar
    if not context_str.strip():
        answer = ("No encontré información en los documentos de la organización "
                  "y no tengo resultados en la web para esta consulta.")
        return answer, used_web, local_hits, sources

    context_str = _truncate(context_str, MAX_CTX_CHARS)

    # 4) Prompt con memoria + contexto
    SYSTEM = (
        "Eres un asistente útil. Prioriza el contexto LOCAL (documentos de la empresa). "
        "Si no hay info local suficiente, usa contexto WEB. "
        "Responde solo con lo que está en el contexto y cita (doc_id o URL) los datos clave.\n\n"
        "Contexto:\n{context}"
    )
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM),
        MessagesPlaceholder("history"),
        ("human", "{question}")
    ])

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    chain = prompt | llm | StrOutputParser()

    answer = chain.invoke({
        "context": context_str,
        "history": lc_history,
        "question": user_text
    })

    return answer, used_web, local_hits, sources

def prepare_context(
    user_text: str | None = None,
    k: int = 6,
    allow_web: bool = True,
    **kwargs,
) -> Tuple[str, List[Dict[str, Any]], bool, int]:
    """
    Sin org_id: busca en toda la base vectorial.
    """
    vs = get_vectorstore()
    retriever = vs.as_retriever(
        search_type="similarity_score_threshold",
        search_kwargs={
            "k": k,
            "score_threshold": 0.30,
            # SIN filter por org
        },
    )

    try:
        local_docs = retriever.get_relevant_documents(user_text)
    except Exception:
        try:
            local_docs = retriever.invoke(user_text)
        except Exception:
            local_docs = []

    if local_docs:
        context_str = format_docs(local_docs)
        sources = [
            {"type": "chroma", "doc_id": d.metadata.get("doc_id"), "org_id": d.metadata.get("org_id")}
            for d in local_docs
        ]
        return context_str, sources, False, len(local_docs)

    if allow_web and os.getenv("TAVILY_API_KEY"):
        tavily = TavilySearchResults(api_key=os.getenv("TAVILY_API_KEY"), max_results=5)
        try:
            web_results = tavily.invoke({"query": user_text}) or []
        except Exception:
            web_results = []
        if web_results:
            return _format_web_results(web_results), [
                {"type": "web", "title": r.get("title"), "url": r.get("url")} for r in web_results
            ], True, 0

    return "", [], False, 0





   