"""Multi-agent orchestrator routing financial queries via LangGraph or local StateGraph."""

from typing import Any, Callable, Dict, Optional, TypedDict

from app.agents.financial_agent import FinancialAgent
from app.agents.research_agent import ResearchAgent
from app.agents.summary_agent import SummaryAgent
from app.core.config import get_settings
from app.rag.vector_store import LocalVectorStore, get_vector_store

try:
    from langgraph.graph import END, StateGraph  # type: ignore
except ImportError:
    END = "__end__"

    class _CompiledFallbackGraph:
        def __init__(
            self,
            nodes: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]],
            edges: Dict[str, str],
            entry: str,
        ) -> None:
            self.nodes = nodes
            self.edges = edges
            self.entry = entry

        def invoke(self, state: Dict[str, Any]) -> Dict[str, Any]:
            current = self.entry
            current_state = dict(state)
            while current != END:
                current_state = self.nodes[current](current_state)
                current = self.edges.get(current, END)
            return current_state

    class StateGraph:  # type: ignore
        """Minimal local StateGraph fallback when langgraph is not installed."""

        def __init__(self, _state_schema: Any) -> None:
            self._nodes: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {}
            self._edges: Dict[str, str] = {}
            self._entry: str = ""

        def add_node(self, name: str, fn: Callable[[Dict[str, Any]], Dict[str, Any]]) -> None:
            self._nodes[name] = fn

        def set_entry_point(self, name: str) -> None:
            self._entry = name

        def add_edge(self, src: str, dst: str) -> None:
            self._edges[src] = dst

        def compile(self) -> _CompiledFallbackGraph:
            return _CompiledFallbackGraph(self._nodes, self._edges, self._entry)


class AgentState(TypedDict):
    question: str
    agent_type: str
    response: str
    context: str


class OrchestratorAgent:
    """Routes user questions to Research, Financial, or Summary specialized agents."""

    _FINANCIAL_KEYWORDS = (
        "calculate", "compute", "ratio", "margin", "percentage", "growth rate",
        "profit", "ebitda", "roi", "eps", "valuation", "yoy", "qoq", "divide",
    )
    _SUMMARY_KEYWORDS = (
        "summarize", "summary", "summarise", "overview", "key points",
        "highlights", "brief", "tldr", "executive",
    )

    def __init__(self, vector_store: Optional[LocalVectorStore] = None) -> None:
        self.vector_store = vector_store or get_vector_store()
        self.research_agent = ResearchAgent(vector_store=self.vector_store)
        self.financial_agent = FinancialAgent(vector_store=self.vector_store)
        self.summary_agent = SummaryAgent(vector_store=self.vector_store)
        self.graph = self._build_graph()

    def _classify_intent(self, question: str) -> str:
        settings = get_settings()
        if settings.OPENAI_API_KEY.strip():
            try:
                from openai import OpenAI

                client = OpenAI(api_key=settings.OPENAI_API_KEY.strip())
                prompt = (
                    "Classify which agent should handle this question: "
                    "research, financial, or summary.\n"
                    "Respond with ONLY one word (research, financial, or summary).\n\n"
                    f"Question: {question}"
                )
                resp = client.chat.completions.create(
                    model=settings.OPENAI_MODEL,
                    temperature=0,
                    messages=[{"role": "user", "content": prompt}],
                )
                choice = (resp.choices[0].message.content or "").strip().lower()
                if choice in ("research", "financial", "summary"):
                    return choice
            except Exception:
                pass

        q_lower = question.lower()
        if any(kw in q_lower for kw in self._FINANCIAL_KEYWORDS):
            return "financial"
        if any(kw in q_lower for kw in self._SUMMARY_KEYWORDS):
            return "summary"
        return "research"

    def _route_question(self, state: AgentState) -> AgentState:
        state["agent_type"] = self._classify_intent(state["question"])
        return state

    def _call_agent(self, state: AgentState) -> AgentState:
        question = state["question"]
        agent_type = state["agent_type"]
        if agent_type == "financial":
            response = self.financial_agent.analyze(question)
        elif agent_type == "summary":
            response = self.summary_agent.summarize(question)
        else:
            response = self.research_agent.ask(question)
        state["response"] = response
        return state

    def _build_graph(self):
        workflow = StateGraph(AgentState)
        workflow.add_node("router", self._route_question)
        workflow.add_node("agent", self._call_agent)
        workflow.set_entry_point("router")
        workflow.add_edge("router", "agent")
        workflow.add_edge("agent", END)
        return workflow.compile()

    def process(self, question: str) -> Dict[str, str]:
        """Process a user question through the multi-agent workflow."""
        initial_state: AgentState = {
            "question": question,
            "agent_type": "",
            "response": "",
            "context": "",
        }
        result = self.graph.invoke(initial_state)
        return {
            "question": result["question"],
            "agent_used": result["agent_type"],
            "response": result["response"],
        }
