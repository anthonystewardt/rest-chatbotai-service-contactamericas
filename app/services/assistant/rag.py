import os
from langchain_openai import OpenAIEmbeddings
# usar el paquete nuevo para evitar el warning
from langchain_chroma import Chroma

CHROMA_DIR = os.getenv("CHROMA_DIR", ".chroma")
_embeddings = OpenAIEmbeddings(model="text-embedding-3-small")

# nombre válido (>=3 chars). Puedes dejarlo fijo o por organización.
COLLECTION_NAME = "company_kb"  # antes: "kb"

def get_vectorstore():
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=_embeddings,
        persist_directory=CHROMA_DIR,
    )

def get_retriever(k: int = 4):
    return get_vectorstore().as_retriever(search_kwargs={"k": k})
