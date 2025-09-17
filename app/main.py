from fastapi import FastAPI, Depends, UploadFile, File, Form, HTTPException
from sqlmodel import SQLModel, Session
from typing import List, Optional
from app.database import engine, DATABASE_URL, get_session
# from app.models.message import Message
from app.utils.wait_for_db import wait_for_db_connection
from app.schemas.message import MessageCreate
from app.adapters.message_repository import MessageRepository
from app.services.message_service import MessageService
from app.services.assistant.rag import get_retriever, get_vectorstore
from app.tasks.send_message import send_whatsapp_message
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from app.schemas.assistant import IngestRequest, AskRequest
import os
from app.services.assistant import rag, ingest_utils, memory, prompt
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableParallel, RunnablePassthrough, RunnableWithMessageHistory
from langchain_core.output_parsers import StrOutputParser
from langchain.schema import HumanMessage, AIMessage
import chromadb
from langchain_community.tools.tavily_search import TavilySearchResults
# from app.services.assistant.pdf_to_text import pdf_to_text
from io import BytesIO
from pypdf import PdfReader
from app.routers import chat
from app.services.qa import run_ask 
from app.routers import debug_rag, ws_chat, saldos, services


app = FastAPI()

llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.2, streaming=True)
_prompt = ChatPromptTemplate.from_template(prompt.TEMPLATE)
CHROMA_DIR = os.getenv("CHROMA_DIR", ".chroma")
web_search = TavilySearchResults(k=3)  # trae 3 snippe

tavily = TavilySearchResults(
    api_key=os.getenv("TAVILY_API_KEY"),
    max_results=5  # ajusta si quieres más/menos snippets
)

# CORS config
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # O reemplaza "*" por ["http://localhost:3000"]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(chat.router, prefix="/chat", tags=["chat"])
app.include_router(debug_rag.router, prefix="/debug", tags=["debug"])
app.include_router(ws_chat.router, tags=["ws"])
app.include_router(saldos.router, prefix="/saldos", tags=["saldos"])
app.include_router(services.router, prefix="/services", tags=["services"])
@app.on_event("startup")
def on_startup():
    wait_for_db_connection(DATABASE_URL)
    SQLModel.metadata.create_all(engine)

@app.post("/messages/bulk")
def create_bulk_messages(
    messages: List[MessageCreate],
    session: Session = Depends(get_session)
):
    repository = MessageRepository(session)
    service = MessageService(repository)
    count = service.bulk_insert(messages)
    return {"inserted": count}


@app.post("/messages/send-pending")
def send_pending_messages(session: Session = Depends(get_session)):
    repository = MessageRepository(session)
    pending_messages = repository.get_pending_messages()

    results = []
    for msg in pending_messages:
        status, response = send_whatsapp_message(msg.phone_number, msg.content)

        if status == 200:
            msg.status = "sent"
        else:
            msg.status = "failed"

        session.add(msg)
        results.append({
            "id": msg.id,
            "status": msg.status,
            "response": response
        })

    session.commit()
    return {"results": results}


def format_docs(docs):
    return "\n---\n".join(
        f"{d.page_content}\n(doc: {d.metadata.get('doc_id','desconocido')})"
        for d in docs
    )

def build_chain(k: int):
    retriever = rag.get_retriever(k=k)
    rag_chain = RunnableParallel(
        context=retriever | format_docs,
        question=RunnablePassthrough()
    )
    return rag_chain | _prompt | llm | StrOutputParser()

@app.post("/ingest")
async def ingest(req: IngestRequest):
    docs = ingest_utils.chunk_text(req.text, {"org_id": req.org_id, "doc_id": req.doc_id})
    ingest_utils.add_documents(docs)
    return {"status": "ok", "chunks": len(docs)}


def _enough_context(docs, min_chars: int = 200) -> bool:
    """Heurística simple: si la suma de textos supera cierto umbral, lo consideramos suficiente."""
    if not docs:
        return False
    total = sum(len(getattr(d, "page_content", "") or "") for d in docs)
    return total >= min_chars

def _format_web_results(results: list[dict]) -> str:
    # Tavily devuelve típicamente [{"title":..., "url":..., "content":...}, ...]
    lines = []
    for r in results:
        content = r.get("content") or ""
        url = r.get("url") or ""
        title = r.get("title") or ""
        lines.append(f"{title}\n{content}\nFuente: {url}")
    return "\n---\n".join(lines)

# @app.post("/ask")
# async def ask(req: AskRequest):
#     # retriever filtrado por organización
#     vs = get_vectorstore()
#     retriever = vs.as_retriever(search_kwargs={
#         "k": req.k,
#         "filter": {"org_id": req.org_id}  # importante para aislar datos por org
#     })

#     prompt = ChatPromptTemplate.from_messages([
#         ("system",
#          "Eres un asistente útil. Responde SOLO con la información del contexto.\n"
#          "Si no está en el contexto, di que no lo sabes.\n\nContexto:\n{context}"),
#         ("human", "{question}")
#     ])

#     llm_local = ChatOpenAI(model="gpt-4o-mini", temperature=0)

#     chain = (
#         {"context": retriever | format_docs, "question": RunnablePassthrough()}
#         | prompt
#         | llm_local
#         | StrOutputParser()
#     )

#     answer = chain.invoke(req.question)
#     return {"answer": answer}


# @app.post("/ask")
# async def ask(req: AskRequest):
#     # 1) RAG local filtrado por organización
#     vs = get_vectorstore()
#     retriever = vs.as_retriever(
#     search_type="similarity_score_threshold",  # clave
#     search_kwargs={
#         "k": req.k,
#         "score_threshold": 0.2,                # ajusta: 0.2–0.4 típico
#         "filter": {"org_id": req.org_id}
#     },
# )

#     local_docs = retriever.get_relevant_documents(req.question)

#     # 2) ¿Tenemos contexto local suficiente? Si no, buscamos en la web
#     if _enough_context(local_docs):
#         context_str = format_docs(local_docs)
#         sources = [
#             {"type": "chroma", "doc_id": d.metadata.get("doc_id"), "org_id": d.metadata.get("org_id")}
#             for d in local_docs
#         ]
#     else:
#         web_results = tavily.run(req.question)  # usa TAVILY_API_KEY
#         if not web_results:
#             # Ni RAG ni web -> responde que no hay info
#             return {"answer": "No encontré información en la base ni en la web.", "sources": []}
#         context_str = _format_web_results(web_results)
#         sources = [
#             {"type": "web", "title": r.get("title"), "url": r.get("url")}
#             for r in web_results
#         ]

#     # 3) Prompt y LLM
#     prompt = ChatPromptTemplate.from_messages([
#         ("system",
#          "Eres un asistente útil. Responde de forma concisa y basada SOLO en el contexto.\n"
#          "Si algo importante no está en el contexto, dilo explícitamente.\n\n"
#          "Contexto:\n{context}"),
#         ("human", "{question}")
#     ])
#     llm_local = ChatOpenAI(model="gpt-4o-mini", temperature=0)

#     chain = (
#         {"context": lambda x: context_str, "question": RunnablePassthrough()}
#         | prompt
#         | llm_local
#         | StrOutputParser()
#     )

#     answer = chain.invoke(req.question)
#     return {"answer": answer, "sources": sources}


# @app.post("/ask")
# async def ask(req: AskRequest):
#     # 1) RAG local con umbral de similitud + filtro por organización
#     vs = get_vectorstore()
#     retriever = vs.as_retriever(
#         search_type="similarity_score_threshold",
#         search_kwargs={
#             "k": req.k,
#             "score_threshold": 0.30,     # ajusta 0.20–0.40 según calidad de embeddings
#             "filter": {"org_id": req.org_id},
#         },
#     )

#     local_docs = retriever.get_relevant_documents(req.question)

#     used_web = False
#     if local_docs:  # hay contexto local suficientemente relevante
#         context_str = format_docs(local_docs)
#         sources = [
#             {
#                 "type": "chroma",
#                 "doc_id": d.metadata.get("doc_id"),
#                 "org_id": d.metadata.get("org_id"),
#             }
#             for d in local_docs
#         ]
#     else:
#         # 2) Fallback web con Tavily (requiere TAVILY_API_KEY en el entorno)
#         if not os.getenv("TAVILY_API_KEY"):
#             return {
#                 "answer": "No encontré información en la base y no está configurada TAVILY_API_KEY para buscar en la web.",
#                 "sources": [],
#                 "used_web": False,
#             }

#         try:
#             web_results = tavily.invoke({"query": req.question})  # [{title,url,content}, ...]
#         except Exception as e:
#             web_results = []
#         if not web_results:
#             return {
#                 "answer": "No encontré información en la base ni en la web.",
#                 "sources": [],
#                 "used_web": True,
#             }

#         used_web = True
#         context_str = _format_web_results(web_results)
#         sources = [
#             {"type": "web", "title": r.get("title"), "url": r.get("url")}
#             for r in web_results
#         ]

#     # 3) Prompt + LLM (responder SOLO con el contexto construido)
#     prompt = ChatPromptTemplate.from_messages([
#         ("system",
#          "Eres un asistente útil. Responde de forma concisa y basada SOLO en el contexto.\n"
#          "Si algo importante no está en el contexto, dilo explícitamente.\n\n"
#          "Contexto:\n{context}"),
#         ("human", "{question}")
#     ])
#     llm_local = ChatOpenAI(model="gpt-4o-mini", temperature=0)

#     chain = (
#         {"context": lambda _: context_str, "question": RunnablePassthrough()}
#         | prompt
#         | llm_local
#         | StrOutputParser()
#     )

#     answer = chain.invoke(req.question)
#     return {"answer": answer, "sources": sources, "used_web": used_web}


@app.post("/ask")
async def ask(req: AskRequest):
    return await run_ask(req)


def _pdf_to_text(pdf_bytes: bytes) -> str:
    """Extrae texto de un PDF en memoria."""
    reader = PdfReader(BytesIO(pdf_bytes))
    pages = []
    for i, page in enumerate(reader.pages):
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    return "\n\n".join(pages).strip()

@app.post("/ingest/pdf")
async def ingest_pdf(
    org_id: str = Form(...),
    doc_id_prefix: Optional[str] = Form(None),  # opcional para etiquetar
    files: List[UploadFile] = File(...),
):
    if not files:
        raise HTTPException(status_code=400, detail="No se recibió ningún archivo PDF.")
    
    total_chunks = 0
    processed = []
    errors = []

    for f in files:
        if not f.filename.lower().endswith(".pdf"):
            errors.append({"file": f.filename, "error": "Debe ser un .pdf"})
            continue

        data = await f.read()
        if not data:
            errors.append({"file": f.filename, "error": "Archivo vacío"})
            continue

        try:
            text = _pdf_to_text(data)
            if not text:
                errors.append({"file": f.filename, "error": "No se pudo extraer texto"})
                continue

            # arma metadatos
            doc_id = f"{doc_id_prefix or 'pdf'}:{f.filename}"
            # crea chunks con tus utilidades (agregas org_id y doc_id)
            docs = ingest_utils.chunk_text(text, {"org_id": org_id, "doc_id": doc_id})

            # persiste en Chroma
            ingest_utils.add_documents(docs)

            total_chunks += len(docs)
            processed.append({"file": f.filename, "chunks": len(docs)})

        except Exception as e:
            errors.append({"file": f.filename, "error": str(e)})

    status = "ok" if processed else "error"
    return {
        "status": status,
        "org_id": org_id,
        "processed": processed,
        "errors": errors,
        "total_chunks": total_chunks,
    }

# chroma
@app.get("/debug/chroma")
def chroma_overview():
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    cols = []
    for c in client.list_collections():
        col = client.get_collection(c.name)
        # trae pocos para no explotar la memoria
        docs = col.get(limit=5)
        cols.append({
            "name": c.name,
            "count": col.count(),
            "sample_ids": docs.get("ids", []),
            "sample_metadatas": docs.get("metadatas", []),
            "sample_documents": docs.get("documents", []),
        })
    return {"path": CHROMA_DIR, "collections": cols}

@app.post("/ask-hybrid")
async def ask_hybrid(req: AskRequest):
    # 1) retriever filtrado por organización
    vs = get_vectorstore()
    retriever = vs.as_retriever(search_kwargs={
        "k": req.k,
        "filter": {"org_id": req.org_id}
    })

    # 2) Traer contexto local
    local_docs = retriever.get_relevant_documents(req.question)
    local_context = format_docs(local_docs) if local_docs else ""

    # 3) Si no hay contexto local, o es muy corto → buscar web
    use_web = (not local_context) or (len(local_context) < 200)
    web_context = ""
    if use_web:
        web_results = web_search.invoke({"query": req.question})
        # Tavily devuelve lista de dicts con 'content' y 'url'
        web_context = "\n---\n".join(
            f"{r.get('content','')}\n(source: {r.get('url','')})" for r in web_results
        )

    # 4) Unir contextos (local primero, luego web si hubo)
    combined_context = (
        (f"[LOCAL]\n{local_context}\n\n" if local_context else "") +
        (f"[WEB]\n{web_context}" if web_context else "")
    ).strip()

    if not combined_context:
        return {"answer": "No encontré información relevante en la base ni en la web."}

    # 5) Prompt y LLM
    hybrid_prompt = ChatPromptTemplate.from_messages([
        ("system",
         "Eres un asistente. Prioriza el contexto LOCAL. "
         "Si no hay suficiente info local, usa el contexto WEB. "
         "Cita de dónde sale cada dato (doc_id o URL).\n\nContexto:\n{context}"),
        ("human", "{question}")
    ])
    llm_h = ChatOpenAI(model="gpt-4o-mini", temperature=0)

    chain = (
        {"context": RunnablePassthrough(), "question": RunnablePassthrough()}
        | hybrid_prompt
        | llm_h
        | StrOutputParser()
    )

    answer = chain.invoke({"context": combined_context, "question": req.question})
    return {"answer": answer, "used_web": use_web, "local_hits": len(local_docs)}
