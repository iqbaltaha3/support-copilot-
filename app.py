"""
app.py
------
Very simple Streamlit chat UI for the SaaS Support Copilot agent.

Run with:
    streamlit run app.py
"""

import json

import streamlit as st
from dotenv import load_dotenv

load_dotenv()  # loads GROQ_API_KEY and TAVILY_API_KEY from .env

from agent import run_agent
from tools.extractor_tool import insert_ticket

st.set_page_config(page_title="SaaS Support Copilot")
st.title("SaaS Support Copilot")
st.caption(
    "Ask about tickets, past incidents, live web info, or paste a raw "
    "customer email to extract structured fields from it."
)

# Chat history lives in session_state so it survives Streamlit's reruns.
if "messages" not in st.session_state:
    st.session_state.messages = []

def _render_extraction_card(msg_index: int, pending: dict) -> None:
    """Shows the extracted JSON plus Insert/Discard buttons for one message."""
    status = pending.get("status", "pending")
    st.json(json.loads(pending["fields_json"]))

    if status == "pending":
        col1, col2 = st.columns(2)
        if col1.button("✅ Insert into database", key=f"insert_{msg_index}"):
            fields = json.loads(pending["fields_json"])
            ticket_id = insert_ticket(fields, pending["raw_email"])
            pending["status"] = "inserted"
            pending["ticket_id"] = ticket_id
            st.rerun()
        if col2.button("🗑️ Discard", key=f"discard_{msg_index}"):
            pending["status"] = "discarded"
            st.rerun()
    elif status == "inserted":
        st.success(f"Inserted as ticket {pending['ticket_id']} into new_customer.db")
    elif status == "discarded":
        st.info("Discarded -- nothing was written to the database.")


# Re-draw the whole conversation so far, including any pending
# extraction card (waiting on human approval) or a resolved one
# (already inserted / discarded).
for i, message in enumerate(st.session_state.messages):
    with st.chat_message(message["role"]):
        st.write(message["content"])
        pending = message.get("pending_extraction")
        if pending:
            _render_extraction_card(i, pending)


# New message from the user.
user_input = st.chat_input("Type your question or paste an email...")

if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.write(user_input)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            result = run_agent(user_input)

        answer = result["output"]
        st.write(answer)

        pending_extraction = None
        if result.get("extracted_fields"):
            # Only show the approval card if extraction actually succeeded
            # (i.e. it's valid JSON without an "error" key).
            try:
                parsed = json.loads(result["extracted_fields"])
            except (TypeError, ValueError):
                parsed = {"error": "could not parse extractor output"}

            if "error" not in parsed:
                pending_extraction = {
                    "status": "pending",
                    "fields_json": result["extracted_fields"],
                    "raw_email": result["raw_email"],
                }
                st.write("Review the extracted fields below and choose to insert or discard:")
                _render_extraction_card(len(st.session_state.messages), pending_extraction)

    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": answer,
            "pending_extraction": pending_extraction,
        }
    )