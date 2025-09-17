# app/services/qa.py
import os
from typing import List, Dict
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from langchain_community.tools.tavily_search import TavilySearchResults

from app.schemas.assistant import AskRequest
from app.services.assistant.rag import get_vectorstore

def format_docs(docs) -> str:
    return "\n---\n".join(
        f"{d.page_content}\n(doc: {d.metadata.get('doc_id','desconocido')})"
        for d in docs
    )

def _format_web_results(results: List[Dict]) -> str:
    lines = []
    for r in results:
        content = r.get("content") or ""
        url = r.get("url") or ""
        title = r.get("title") or ""
        lines.append(f"{title}\n{content}\nFuente: {url}")
    return "\n---\n".join(lines)

async def run_ask(req: AskRequest):
    # 1) RAG local con umbral y filtro por org
    vs = get_vectorstore()
    retriever = vs.as_retriever(
        search_type="similarity_score_threshold",
        search_kwargs={
            "k": req.k,
            "score_threshold": 0.30,
            "filter": {"org_id": req.org_id},
        },
    )
    local_docs = retriever.get_relevant_documents(req.question)

    used_web = False
    if local_docs and len(local_docs) > 0:
        context_str = format_docs(local_docs)
        sources = [
            {
                "type": "chroma",
                "doc_id": d.metadata.get("doc_id"),
                "org_id": d.metadata.get("org_id"),
            }
            for d in local_docs
        ]
    else:
        # 2) Fallback web (Tavily)
        api_key = os.getenv("TAVILY_API_KEY")
        if not api_key:
            return {
                "answer": "No encontré información en la base y no está configurada TAVILY_API_KEY para buscar en la web.",
                "sources": [],
                "used_web": False,
            }
        tavily = TavilySearchResults(api_key=api_key, max_results=5)
        try:
            web_results = tavily.invoke({"query": req.question})
        except Exception:
            web_results = []
        if not web_results:
            return {
                "answer": "No encontré información en la base ni en la web.",
                "sources": [],
                "used_web": True,
            }
        used_web = True
        context_str = _format_web_results(web_results)
        sources = [
            {"type": "web", "title": r.get("title"), "url": r.get("url")}
            for r in web_results
        ]

    # 3) Prompt + LLM
    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "Eres un asistente útil. Responde de forma concisa y basada SOLO en el contexto.\n"
         "Si algo importante no está en el contexto, dilo explícitamente.\n\n"
         "Contexto:\n{context}"),
        ("human", "{question}")
    ])
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

    chain = (
        {"context": lambda _: context_str, "question": RunnablePassthrough()}
        | prompt
        | llm
        | StrOutputParser()
    )
    answer = chain.invoke(req.question)
    return {"answer": answer, "sources": sources, "used_web": used_web}
