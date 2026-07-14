"""
build_vector_store.py
----------------------
One-time setup script. Reads data/incidents.csv, embeds the `root_cause`
text of each incident using a local sentence-transformers model, and
saves a FAISS vector index to vector_store/.

We use a *local* embedding model (not Groq) because Groq only serves LLM
inference, not embeddings. sentence-transformers runs on CPU, is free,
and needs no API key.

The RAG tool (tools/rag_tool.py) loads this saved index at runtime.

Run this once before starting the agent:
    python setup/build_vector_store.py
"""

import os
import pandas as pd
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from langchain.docstore.document import Document

DATA_PATH = "data/incidents.csv"
VECTOR_STORE_DIR = "vector_store"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"  # small, fast, good enough for demo


def main():
    if not os.path.exists(DATA_PATH):
        raise FileNotFoundError(f"Could not find {DATA_PATH}. Run this script from the project root.")

    df = pd.read_csv(DATA_PATH)

    # Each row becomes one Document. We embed the root_cause text (this is
    # the PII-free "golden" field in the source dataset), and keep the
    # incident_id + title as metadata so results are traceable.
    documents = [
        Document(
            page_content=row["root_cause"],
            metadata={"incident_id": row["incident_id"], "title": row["title"]},
        )
        for _, row in df.iterrows()
    ]

    print(f"Embedding {len(documents)} incident records using {EMBEDDING_MODEL} ...")
    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)

    vector_store = FAISS.from_documents(documents, embeddings)
    vector_store.save_local(VECTOR_STORE_DIR)

    print(f"Saved FAISS index to {VECTOR_STORE_DIR}/")


if __name__ == "__main__":
    main()
