from fastapi import APIRouter, Query
from app.services.assistant.rag import get_vectorstore
import chromadb
import os


router = APIRouter()

CHROMA_DIR = os.getenv("CHROMA_DIR", ".chroma")

@router.get("/rag/search")
def debug_rag_search(q: str = Query(...), org_id: str = Query(...), k: int = 5):
    vs = get_vectorstore()
    retr = vs.as_retriever(search_kwargs={"k": k, "filter": {"org_id": org_id}})
    docs = retr.invoke(q)
    return [{
        "preview": d.page_content[:300],
        "metadata": d.metadata
    } for d in docs]


@router.get("/rag/list")
def debug_rag_list(org_id: str | None = None, k: int = 20):
    vs = get_vectorstore()
    retr = vs.as_retriever(search_kwargs={"k": k} if not org_id else {"k": k, "filter": {"org_id": org_id}})
    docs = retr.invoke("dummy")  # consulta tonta para traer algo
    seen = {}
    for d in docs:
        o = d.metadata.get("org_id")
        doc = d.metadata.get("doc_id")
        seen.setdefault(o, set()).add(doc)
    return {o: sorted(list(docs)) for o, docs in seen.items()}


@router.delete("/rag/clear")
def clear_chroma():
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    for c in client.list_collections():
        client.delete_collection(name=c.name)
    return {"status": "ok", "message": "Todas las colecciones de Chroma fueron eliminadas."}
