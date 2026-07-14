# SaaS Support Copilot — Tool-Calling ReAct Agent

A support assistant that uses a **ReAct agent** to decide, per user query, which
of 4 tools to call — each tool demonstrating a different core AI-engineering
pattern.

## Architecture

```
User query
    │
    ▼
agent.py (ReAct orchestrator — reasons about intent, picks a tool)
    │
    ├── SQL Tool          → text-to-SQL over a local tickets database
    ├── RAG Tool          → embeddings + vector search over past incidents
    ├── Internet Search    → live web search via Tavily
    └── Structured Extractor → unstructured text → structured JSON
```

The agent doesn't hardcode "if X then use tool Y" — it reads each tool's
description and reasons about which one fits the query, calls it, looks at
the result, and decides whether it has enough to answer or needs another
tool call. This Reason → Act → Observe loop is what "ReAct" means.

## Tools

| Tool | Pattern it demonstrates | Data source |
|---|---|---|
| `sql_tool.py` | Text-to-SQL, structured data reasoning | `data/tickets.csv` |
| `rag_tool.py` | Embeddings + vector search (RAG) | `data/incidents.csv` |
| `search_tool.py` | Grounding an agent with live external data | Tavily API |
| `extractor_tool.py` | Structured output extraction (Pydantic schema) | `data/raw_emails.csv` (example inputs) |

Each tool file is short (~30-50 lines), self-contained, and has a docstring
explaining what it does and why.

## Setup

1. **Clone/unzip and install dependencies**
   ```bash
   cd saas-support-agent
   python -m venv venv
   source venv/bin/activate   # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Add your API keys**
   ```bash
   cp .env.example .env
   ```
   Then edit `.env` and add:
   - `GROQ_API_KEY` — free key from https://console.groq.com
   - `TAVILY_API_KEY` — free key from https://tavily.com

3. **Build the local data stores** (run once)
   ```bash
   python setup/build_tickets_db.py
   python setup/build_vector_store.py
   ```
   This creates `tickets.db` (SQLite) and `vector_store/` (FAISS index)
   from the CSVs in `data/`.

4. **Run the agent**
   ```bash
   python main.py
   ```

## Example queries to try

- "How many critical priority tickets are unresolved for DataDash?"
- "Why do users keep getting locked out after a password reset?"
- "Is there any current AWS outage happening right now?"
- Paste in a raw customer email and ask: "Extract the ticket fields from this email: [paste email]"

## Notes on the sample data

The CSVs in `data/` are small hand-built samples (10-50 rows each) shaped
like real Kaggle datasets, so the project runs immediately without any
large downloads. To use full real datasets, replace:
- `data/tickets.csv` with a support-ticket dataset (needs the same columns)
- `data/incidents.csv` with an incident corpus (needs `incident_id`, `title`, `root_cause`)
- `data/raw_emails.csv` with example raw support emails to test the extractor on

Then re-run the two setup scripts.

## Tech stack

- **LangChain** (ReAct agent + tool orchestration)
- **Groq** (LLM inference — fast, free tier)
- **FAISS** + **sentence-transformers** (local embeddings + vector search, no API key needed)
- **Tavily** (live web search API built for LLM agents)
- **SQLite** (local structured data store)
