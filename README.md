# How Support Agent Was Built

*A simple report on planning, design, code, and how it all runs.*

---

## 1. What is Support Agent?

Support Agent is a chat app for a SaaS support team. A person can type a
question, and the app will:

- Look up facts and numbers from the ticket database (counts, priorities, etc.)
- Search past incidents to find "how do I fix this" type answers
- Search the live internet for things it does not know locally
- Read a raw customer email and turn it into a clean, structured ticket

It is built with **Streamlit** (for the chat screen you see) and
**LangChain** (for the "brain" that decides what to do), using **Groq**
to run a fast, free LLM (Llama 3.3 70B).

---

## 2. The Big Idea: One Brain, Four Tools

Instead of writing separate code paths for "if the user asks about
tickets, do X, if they ask about incidents, do Y," the app uses a
pattern called **ReAct** (Reason + Act).

Think of it like a smart assistant with four different "helpers" on
speed dial. When you ask a question, the assistant thinks for a moment,
picks the right helper, gets the answer, and reports back to you. If no
helper is needed (like a simple "hello"), it just answers directly.

```
                     ┌─────────────────────────┐
                     │        You (User)        │
                     │  "How many tickets are    │
                     │   critical this week?"    │
                     └────────────┬─────────────┘
                                  │
                                  ▼
                     ┌─────────────────────────┐
                     │   ReAct Agent (the brain) │
                     │   Powered by Groq LLM      │
                     └────────────┬─────────────┘
                                  │  picks ONE tool
              ┌───────────┬───────┴───────┬───────────────┐
              ▼           ▼               ▼                ▼
     ┌────────────┐ ┌────────────┐ ┌────────────┐  ┌────────────────┐
     │  Ticket DB  │ │  Incident   │ │  Internet   │  │  Email Field    │
     │  Query Tool │ │  Search Tool│ │  Search Tool│  │  Extractor Tool │
     └────────────┘ └────────────┘ └────────────┘  └────────────────┘
              │           │               │                │
              ▼           ▼               ▼                ▼
         tickets.db   vector_store    Tavily API      new_customer.db
         (SQLite)     (FAISS index)   (live web)       (after approval)
```

---

## 3. Planning: Why We Chose Each Piece

Every technical choice was made to keep things simple, cheap, and
reliable for a demo/small-team tool. Here is the reasoning:

| Decision | Why |
|---|---|
| **Groq (Llama 3.3 70B)** instead of OpenAI | Fast and free to use for a demo. Good enough quality for support-style questions. |
| **LangChain's ReAct agent** | Well-tested pattern for "let the LLM decide which tool to use," instead of hand-writing if/else logic for every kind of question. |
| **SQLite** for tickets | No server to set up. A ticket database is just a single file. Perfect for a small support team's data. |
| **FAISS + sentence-transformers** for incident search | Free, runs on your own computer (no API key needed), and is a standard way to do "search by meaning" instead of "search by exact words." |
| **Tavily** for internet search | Built specifically for AI agents — it returns clean summaries instead of messy raw web pages. |
| **Streamlit** for the UI | Turns a Python script into a working chat website in minutes, no separate frontend code needed. |
| **Pydantic** for email extraction | Forces the LLM's output into a strict shape (type, queue, priority, tags, summary) so it can't return junk or missing fields. |

---

## 4. The Four Tools, Explained Simply

### Tool 1 — Ticket Database Query
**File:** `tools/sql_tool.py`

This tool answers questions like *"How many high-priority tickets are
open?"*

How it works:
1. It shows the LLM the shape of the tickets table (column names only,
   never the actual private data).
2. It asks the LLM to write one SQL query that answers the question.
3. It runs that SQL query on `tickets.db` and returns the results as
   plain text.

```
Question  →  LLM writes SQL  →  Run SQL on tickets.db  →  Return rows
```

### Tool 2 — Incident Knowledge Search (RAG)
**File:** `tools/rag_tool.py`

This tool answers *"how do I fix X"* type questions by searching past,
already-solved incidents.

This uses a technique called **RAG** (Retrieval-Augmented Generation):

1. **Retrieval** — every past incident's root cause was turned into a
   list of numbers (an "embedding") ahead of time, using a free local
   model. These are stored in a FAISS index (`vector_store/`). When you
   ask a question, it is also turned into numbers, and the tool finds
   the 3 most similar past incidents.
2. **Generation** — the raw matches are handed back to the agent's LLM,
   which turns them into a friendly, readable answer.

```
Your question → turned into numbers → compared to past incidents
   → top 3 closest matches → LLM writes a clear answer
```

### Tool 3 — Internet Search
**File:** `tools/search_tool.py`

Used for anything outside the local data, like *"is AWS having an
outage right now?"* It calls the Tavily search API, which returns a
short, ready-made summary plus source links.

### Tool 4 — Email Field Extractor
**File:** `tools/extractor_tool.py`

This is the most interesting tool. A support agent can paste a raw,
messy customer email, and this tool turns it into clean structured
data:

- **type** (Incident / Request / Problem / Change)
- **queue** (which team should handle it)
- **priority** (low / medium / high)
- **tags** (1-3 keywords)
- **summary** (one sentence)

Important design choice: **this tool never inserts data by itself.**
It only returns the extracted fields as JSON. A human must approve it
in the app before anything is saved to the database. This is called
"human-in-the-loop" — the AI proposes, a person decides.

```
Raw email  →  LLM extracts fields  →  Shown to human  →  Human clicks
                                                          Insert / Discard
                                                                 │
                                                                 ▼
                                                     new_customer.db (only
                                                     if approved)
```

---

## 5. How the Chat Screen Works (Streamlit)

The `app.py` file is a simple chat interface:

1. It keeps chat history in memory so it doesn't disappear when the
   page refreshes.
2. When you type a message, it sends it to the agent and shows the
   reply.
3. **If** the agent used the Email Extractor tool, the app also shows a
   small card with the extracted JSON and two buttons:
   **✅ Insert into database** and **🗑️ Discard**.
4. Nothing is written to the database until a human clicks the button.

```
┌─────────────────────────────────────────────┐
│  SaaS Support Copilot                         │
├─────────────────────────────────────────────┤
│  You: [pastes a raw customer email]            │
│                                                │
│  Agent: Here are the extracted fields:         │
│  { "type": "Incident", "priority": "high", ... }│
│                                                │
│      [ ✅ Insert into database ]  [ 🗑️ Discard ] │
└─────────────────────────────────────────────┘
```

---

## 6. Two Real Problems We Fixed

While testing, two issues came up. Both are good examples of the gap
between "works on paper" and "works for real users."

### Problem 1 — Simple greetings broke the app

Saying "hey" or "how can you help me?" made the app fail with a
generic "limit reached" error.

**Why it happened:** The agent's instructions (a standard template
pulled from an online library) quietly pushed the LLM to *always* pick
one of the four tools. But none of the tools fit a plain greeting. So
the LLM kept trying different tools over and over, never reached a
final answer, and hit its safety limit (5 tries) — which showed up as
an error.

**The fix:** We rewrote the agent's instructions to clearly say:
*"If it's a greeting or small talk, just answer directly — you don't
need a tool for that."* Now greetings get an instant, friendly reply.

### Problem 2 — The "yes/no" approval step didn't work in the app

The Email Extractor was originally written to ask a **yes/no** question
in the terminal (using Python's `input()`). That works fine when
running the app from a command line, but Streamlit apps run on a web
server — there is no terminal to type "yes" into. The app would just
hang or crash.

**The fix:** We removed the terminal question entirely. Now:
- The tool only returns the extracted JSON.
- The web app shows real, clickable **Insert** / **Discard** buttons.
- Clicking Insert calls a separate function that writes to the
  database — cleanly, and only through the actual UI.

---

## 7. Folder Structure

```
saas-support-agent/
├── app.py                  ← Streamlit chat app (what users see)
├── agent.py                ← The ReAct "brain" that wires tools together
├── main.py                 ← Command-line version (for quick testing)
├── requirements.txt        ← List of Python packages needed
├── tickets.db               ← SQLite database of support tickets
├── new_customer.db          ← SQLite database of new extracted tickets
├── data/
│   ├── tickets.csv          ← Raw ticket data
│   ├── incidents.csv        ← Raw incident data
│   └── raw_emails.csv       ← Example raw emails for testing
├── vector_store/            ← Saved FAISS index for incident search
├── setup/
│   ├── build_tickets_db.py  ← One-time script: CSV → tickets.db
│   └── build_vector_store.py← One-time script: CSV → FAISS index
└── tools/
    ├── sql_tool.py           ← Tool 1: ticket database Q&A
    ├── rag_tool.py            ← Tool 2: past incident search
    ├── search_tool.py         ← Tool 3: live internet search
    └── extractor_tool.py      ← Tool 4: email → structured ticket
```

---

## 8. How It's Run

**One-time setup (only needs to be done once, or when data changes):**
```
python setup/build_tickets_db.py       # loads tickets.csv into tickets.db
python setup/build_vector_store.py     # builds the FAISS search index
```

**To chat from the terminal:**
```
python main.py
```

**To use the full web app:**
```
streamlit run app.py
```

---

## 9. Summary

Support Agent shows a clean, simple pattern for building AI tools that
are actually safe to use:

- **One brain, many tools** — the LLM decides what to do, instead of
  rigid hardcoded rules.
- **Local data stays local** — tickets and incidents are searched on
  your own database and index, not sent off to train anyone else's model.
- **Humans stay in control** — nothing gets written to a database
  without a person clicking a button to approve it.
- **Small, focused files** — each tool does exactly one job, which
  makes the whole app easy to understand, test, and fix.