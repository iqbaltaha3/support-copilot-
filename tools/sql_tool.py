"""
sql_tool.py
-----------
Converts a natural language question into a SQL query, runs it against
tickets.db, and returns the result as plain text.

Demonstrates: text-to-SQL, structured data reasoning.

How it works (3 steps):
  1. Send the user's question + the table schema to the LLM, ask for SQL only.
  2. Run that SQL against tickets.db.
  3. Return the raw query result as a string (the ReAct agent will phrase
     the final answer to the user).
"""

import sqlite3
from langchain_groq import ChatGroq

DB_PATH = "tickets.db"

# Giving the LLM the schema up front is what lets it write correct SQL
# without needing to inspect the database itself.
TABLE_SCHEMA = """
Table: tickets
Columns:
  ticket_id     TEXT   -- e.g. TKT-00001
  created_at    TEXT   -- timestamp ticket was created
  resolved_at   TEXT   -- timestamp ticket was resolved, empty if unresolved
  channel       TEXT   -- e.g. email, chat, phone, whatsapp
  category      TEXT   -- e.g. Billing, Technical Issue, Account Access
  subcategory   TEXT   -- more specific issue type
  priority      TEXT   -- Low, Medium, High, Critical
  status        TEXT   -- Open, In Progress, Resolved, Closed, Escalated
  sentiment     TEXT   -- Very Negative, Negative, Neutral, Positive
  product       TEXT   -- which SaaS product the ticket is about
"""


def query_tickets_db(question: str) -> str:
    """Takes a natural language question, returns an answer from the tickets database."""

    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)

    prompt = f"""You are a SQL expert. Given this table schema:
{TABLE_SCHEMA}

Write a single SQLite query that answers this question:
"{question}"

Rules:
- Return ONLY the raw SQL query, no explanation, no markdown formatting, no backticks.
- Use the exact column and table names given above.
"""

    sql_query = llm.invoke(prompt).content.strip()

    # Guard against the model wrapping the query in markdown fences anyway.
    sql_query = sql_query.replace("```sql", "").replace("```", "").strip()

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(sql_query)
        rows = cursor.fetchall()
        columns = [description[0] for description in cursor.description]
        conn.close()
    except Exception as e:
        return f"SQL execution failed. Query was: {sql_query}\nError: {e}"

    if not rows:
        return f"Query returned no results. Query used: {sql_query}"

    # Format as a simple readable table for the LLM to summarize.
    result_lines = [", ".join(columns)]
    for row in rows[:20]:  # cap output so we don't flood the agent's context
        result_lines.append(", ".join(str(v) for v in row))

    return f"Query used: {sql_query}\n\nResults:\n" + "\n".join(result_lines)
