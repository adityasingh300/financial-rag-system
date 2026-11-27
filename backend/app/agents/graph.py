"""Standalone multi-agent graph interface with safe Langfuse tracing."""

from typing import Annotated, Sequence, TypedDict
import operator

from app.agents.financial_agent import financial_agent
from app.agents.research_agent import research_agent
from app.agents.summary_agent import summary_agent
from app.core.langfuse_config import get_langfuse


class AgentState(TypedDict):
    messages: Annotated[Sequence[str], operator.add]
    query: str
    agent_used: str
    response: str
    context: str


def route_query(state: AgentState) -> str:
    """Route the query to the appropriate agent based on keywords."""
    langfuse = get_langfuse()
    query = state["query"].lower()
    trace = None

    if langfuse:
        trace = langfuse.trace(name="query_routing", input={"query": query})

    agent = "research"
    if any(w in query for w in ("calculate", "compute", "ratio", "margin", "percentage", "growth rate")):
        agent = "financial"
    elif any(w in query for w in ("summarize", "summary", "overview", "key points")):
        agent = "summary"

    if langfuse and trace:
        trace.update(output={"selected_agent": agent})
    return agent


def run_agent_graph(query: str, context: str = "") -> AgentState:
    """Execute the multi-agent routing and invocation pipeline."""
    state: AgentState = {
        "messages": [query],
        "query": query,
        "agent_used": "",
        "response": "",
        "context": context,
    }
    selected = route_query(state)
    langfuse = get_langfuse()
    span = langfuse.span(name=f"{selected}_agent_execution", input={"query": query}) if langfuse else None

    if selected == "financial":
        result = financial_agent(query, context)
    elif selected == "summary":
        result = summary_agent(query, context)
    else:
        result = research_agent(query, context)

    state["agent_used"] = selected
    state["response"] = result
    if span:
        span.end(output={"response": result})
    return state
