"""
agent.py
--------
Builds the ReAct agent: registers all 4 tools and wires them to a Groq LLM.

This is the ONLY file responsible for orchestration. It does not contain
any tool logic itself -- each tool's actual work lives in tools/*.py.
This file just decides, given a user query, which tool to call and in
what order (that decision-making is what "ReAct" means: the LLM
Reasons about what to do, Acts by calling a tool, observes the result,
and repeats until it can answer).

Usage:
    from agent import run_agent
    answer = run_agent("How many critical tickets are open for DataDash?")
"""

from langchain_groq import ChatGroq
from langchain.agents import create_react_agent, AgentExecutor
from langchain_core.tools import Tool
from langchain_core.prompts import PromptTemplate

from tools.sql_tool import query_tickets_db
from tools.rag_tool import search_incident_knowledge_base
from tools.search_tool import search_internet
from tools.extractor_tool import extract_ticket_fields

# --- 1. Define the tools the agent can choose between -----------------
# The `name` and `description` are what the LLM reads to decide WHICH
# tool fits a given query, so the descriptions matter a lot here.

tools = [
    Tool(
        name="TicketDatabaseQuery",
        func=query_tickets_db,
        description=(
            "Use this to answer questions about support ticket statistics or records, "
            "e.g. counts, filters, or breakdowns by priority, status, product, category, "
            "channel, or sentiment. Input should be a plain English question."
        ),
    ),
    Tool(
        name="IncidentKnowledgeSearch",
        func=search_incident_knowledge_base,
        description=(
            "Use this to answer 'how do I fix / why does this happen' style questions "
            "by searching past resolved incidents and their root causes. "
            "Input should be a plain English question describing the problem."
        ),
    ),
    Tool(
        name="InternetSearch",
        func=search_internet,
        description=(
            "Use this for questions about current events, or anything external "
            "(e.g. third-party service status, general knowledge) not covered by "
            "our internal ticket data or incident history. Input should be a search query."
        ),
    ),
    Tool(
        name="ExtractTicketFields",
        func=extract_ticket_fields,
        description=(
            "Use this when the user gives you a raw, unstructured customer email "
            "and asks you to extract or structure it into ticket fields (type, queue, "
            "priority, tags, summary). This ONLY returns the extracted fields as JSON -- "
            "it does NOT write anything to the database. The human reviews the JSON and "
            "approves the insert separately in the UI. Input should be the raw email text."
        ),
        # return_direct=True tells the agent to stop right after this tool
        # runs and use its JSON output as the final answer, instead of
        # looping back to the LLM -- which is what was causing it to
        # sometimes call this tool a second time on the same email.
        return_direct=True,
    ),
]

# --- 2. Build the ReAct agent -------------------------------------------

llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)

# This is LangChain's standard ReAct prompt template (Reason -> Act ->
# Observe loop), with one important change from the stock
# "hwchase17/react" hub prompt: that prompt implicitly nudges the model
# to always reach for a tool. For plain greetings / small talk ("hey",
# "how can you help me?") none of our 4 tools are a good fit, so the
# model would keep trying different tools, never produce a "Final
# Answer", and eventually hit max_iterations -- which showed up in the
# UI as a generic "Agent stopped due to iteration limit" ("limit
# reached") message.
#
# The fix is the explicit paragraph below telling the model it's allowed
# -- expected, even -- to skip straight to "Final Answer:" for greetings,
# small talk, or questions about its own capabilities.
REACT_TEMPLATE = """You are a helpful SaaS support assistant. Answer the following questions as best you can. You have access to the following tools:

{tools}

Not every message needs a tool. If the input is a greeting, small talk, or a
question about what you can do (e.g. "hey", "hello", "how can you help me?",
"what can you do?"), skip straight to a "Final Answer" that greets the user
back and briefly explains you can look up ticket stats, search past
incidents, search the web, or extract fields from a raw customer email --
do NOT call a tool for these.

Use the following format:

Question: the input question you must answer
Thought: you should always think about what to do. If no tool is needed, say so and go straight to the Final Answer.
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Begin!

Question: {input}
Thought:{agent_scratchpad}"""

react_prompt = PromptTemplate.from_template(REACT_TEMPLATE)

agent = create_react_agent(llm=llm, tools=tools, prompt=react_prompt)

agent_executor = AgentExecutor(
    agent=agent,
    tools=tools,
    verbose=True,        # prints the agent's reasoning steps -- useful for demos
    handle_parsing_errors=True,
    max_iterations=5,
    return_intermediate_steps=True,  # lets us see which tool ran + its raw output
)


def run_agent(query: str) -> dict:
    """Takes a user query, routes it through the ReAct agent.

    Returns a dict:
        {
            "output": str,                  # the text to show in chat
            "extracted_fields": str | None,  # raw JSON string if ExtractTicketFields ran
            "raw_email": str | None,         # the email text that was extracted from
        }

    Splitting out extracted_fields/raw_email lets app.py render a
    Yes/No button and only write to the database when the human clicks
    it, instead of the tool inserting straight away.
    """
    result = agent_executor.invoke({"input": query})

    extracted_fields = None
    raw_email = None
    for action, observation in result.get("intermediate_steps", []):
        if getattr(action, "tool", None) == "ExtractTicketFields":
            extracted_fields = observation
            raw_email = action.tool_input  # keep the last call if it ran more than once

    return {
        "output": result["output"],
        "extracted_fields": extracted_fields,
        "raw_email": raw_email,
    }