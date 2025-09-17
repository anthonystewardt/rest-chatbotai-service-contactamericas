from typing import Dict, Any, List, Iterable
from langchain.text_splitter import RecursiveCharacterTextSplitter
# 👇 usa el Document moderno (langchain_core) para evitar compat issues
from langchain_core.documents import Document
from .rag import get_vectorstore

splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000, chunk_overlap=150, separators=["\n\n", "\n", ".", " "]
)

def chunk_text(text: str, metadata: Dict[str, Any]) -> List[Document]:
    """
    Crea chunks asegurando que CADA chunk tenga org_id y doc_id,
    y metadatos independientes (copia) con chunk_index.
    """
    parts = splitter.split_text(text)
    org = str(metadata.get("org_id", "unknown"))
    doc = str(metadata.get("doc_id", "unknown"))

    docs: List[Document] = []
    for i, p in enumerate(parts):
        m = dict(metadata)  # copia!
        m["org_id"] = org
        m["doc_id"] = doc
        m["chunk_index"] = i
        docs.append(Document(page_content=p, metadata=m))
    return docs

def add_documents(docs: Iterable[Document]) -> int:
    """
    Inserta con IDs estables por (doc_id, chunk_index) para evitar duplicados raros.
    """
    docs = list(docs)
    vs = get_vectorstore()
    ids = [
        f"{d.metadata.get('doc_id','doc')}#{d.metadata.get('chunk_index', idx)}"
        for idx, d in enumerate(docs)
    ]
    vs.add_documents(docs, ids=ids)
    return len(docs)
