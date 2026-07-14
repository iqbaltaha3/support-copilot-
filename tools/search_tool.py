"""
search_tool.py
---------------
Searches the live internet for current information the agent could not
know from its training data or local data stores (e.g. "is AWS having
an outage right now?").

Demonstrates: grounding an LLM agent with real-time external data.

Uses Tavily, a search API built specifically for LLM agents (returns
clean, LLM-ready summaries instead of raw HTML like a typical search API).
Needs a free API key from https://tavily.com -> set TAVILY_API_KEY in .env
"""

from tavily import TavilyClient
import os

_client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])


def search_internet(query: str) -> str:
    """Takes a search query, returns a summarized answer from live web search results."""

    response = _client.search(query=query, max_results=3, include_answer=True)

    # Tavily can directly return a synthesized answer, which is the most
    # useful single piece of text to hand back to the agent.
    answer = response.get("answer", "")
    sources = "\n".join(
        f"- {r['title']}: {r['url']}" for r in response.get("results", [])
    )

    return f"Answer: {answer}\n\nSources:\n{sources}"
