"""
extractor_tool.py
------------------
Takes a raw, unstructured customer email (subject + body) and extracts
structured fields from it using a Pydantic schema to constrain the LLM's
output shape. Returns the extracted fields as JSON -- it does NOT insert
anything into the database itself.

Why no input() here anymore: this used to call Python's input() to ask
"Insert this ticket? (yes/no)" on the terminal. That works fine when you
run the agent from a plain script, but Streamlit apps run on a server
with no terminal stdin attached, so that input() call just hangs/errors
forever.

The human-in-the-loop approval step still happens -- it just happens in
the Streamlit UI now: app.py shows the extracted JSON and a Yes/No
button, and only calls insert_ticket() (below) when the human clicks Yes.

Demonstrates: structured output / function-calling style extraction,
plus a "human in the loop" check that's implemented in the UI layer
instead of via a blocking terminal prompt.
"""

import json
import sqlite3
import uuid
from datetime import datetime, timezone

from langchain_groq import ChatGroq
from pydantic import BaseModel, Field
from langchain_core.output_parsers import PydanticOutputParser


class TicketFields(BaseModel):
    """The structured fields we want pulled out of a raw support email."""
    type: str = Field(description="One of: Incident, Request, Problem, Change")
    queue: str = Field(description="Which team should handle this, e.g. Technical Support, Billing and Payments")
    priority: str = Field(description="One of: low, medium, high")
    tags: list[str] = Field(description="1-3 short keyword tags summarizing the issue")
    summary: str = Field(description="One sentence plain-English summary of the customer's issue")


_parser = PydanticOutputParser(pydantic_object=TicketFields)

DB_PATH = "new_customer.db"
TABLE_NAME = "new_customer_tickets"


def _ensure_table(conn: sqlite3.Connection) -> None:
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
            ticket_id   TEXT PRIMARY KEY,
            created_at  TEXT,
            type        TEXT,
            queue       TEXT,
            priority    TEXT,
            tags        TEXT,
            summary     TEXT,
            raw_email   TEXT
        )
    """)


def _extract_fields(raw_email_text: str) -> TicketFields:
    """Calls the LLM and parses its output into a TicketFields object."""

    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)

    prompt = f"""Extract structured ticket fields from this raw customer support email.

Email:
{raw_email_text}

{_parser.get_format_instructions()}
"""

    response = llm.invoke(prompt).content
    return _parser.parse(response)


def insert_ticket(fields: dict, raw_email_text: str) -> str:
    """Inserts one approved ticket row into new_customer.db.

    `fields` is a plain dict with the same keys as TicketFields (type,
    queue, priority, tags, summary). This is what app.py calls when the
    human clicks the "Insert" button in the Streamlit UI. Returns the
    new ticket_id.
    """

    ticket_id = f"NEW-{uuid.uuid4().hex[:8].upper()}"
    created_at = datetime.now(timezone.utc).isoformat()

    tags = fields.get("tags", [])
    tags_str = ", ".join(tags) if isinstance(tags, list) else str(tags)

    conn = sqlite3.connect(DB_PATH)
    _ensure_table(conn)
    conn.execute(
        f"""INSERT INTO {TABLE_NAME}
            (ticket_id, created_at, type, queue, priority, tags, summary, raw_email)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            ticket_id,
            created_at,
            fields.get("type"),
            fields.get("queue"),
            fields.get("priority"),
            tags_str,
            fields.get("summary"),
            raw_email_text,
        ),
    )
    conn.commit()
    conn.close()
    return ticket_id


def extract_ticket_fields(raw_email_text: str) -> str:
    """Takes raw email text (subject + body) and extracts structured
    ticket fields (type, queue, priority, tags, summary). Returns ONLY
    the extracted fields as a JSON string -- nothing is written to the
    database here. A human reviews the JSON and approves the insert
    separately (e.g. via a button in the Streamlit UI, which then calls
    insert_ticket() above)."""

    try:
        parsed = _extract_fields(raw_email_text)
    except Exception as e:
        # If parsing fails, return a message instead of crashing.
        return json.dumps({"error": f"Could not parse structured output cleanly: {e}"})

    return parsed.model_dump_json(indent=2)