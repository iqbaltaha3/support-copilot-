"""
rag_tool.py
-----------
Searches a local knowledge base of past incident root causes using
semantic (vector) search, and returns the most relevant matches.

Demonstrates: embeddings, vector search, retrieval-augmented generation (RAG).

How it works (2 steps):
  1. Load the FAISS index built by setup/build_vector_store.py.
  2. Embed the user's question and find the most similar past incidents.

Note: we return raw retrieved text here. The ReAct agent's own LLM call
is what turns these retrieved snippets into a natural-language answer --
that's the "generation" half of RAG.
"""

from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings

VECTOR_STORE_DIR = "vector_store"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"  # must match build_vector_store.py

# Loaded once at import time so repeated tool calls don't reload the index.
_embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
_vector_store = FAISS.load_local(
    VECTOR_STORE_DIR, _embeddings, allow_dangerous_deserialization=True
)


def search_incident_knowledge_base(question: str) -> str:
    """Takes a natural language question, returns similar past incidents and their root causes."""

    results = _vector_store.similarity_search(question, k=3)

    if not results:
        return "No relevant past incidents found."

    formatted = []
    for doc in results:
        incident_id = doc.metadata.get("incident_id", "unknown")
        title = doc.metadata.get("title", "unknown")
        formatted.append(f"[{incident_id}] {title}\nRoot cause: {doc.page_content}")

    return "\n\n".join(formatted)
