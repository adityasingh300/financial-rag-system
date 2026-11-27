"""Chat endpoint routes with real telemetry and Langfuse tracing."""

import time
from typing import Optional
from pydantic import ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.agents.orchestrator import OrchestratorAgent
from app.core.langfuse_config import get_langfuse
from app.models.database import get_store
from app.models.schemas import ChatRequest, ChatResponse

_orchestrator: Optional[OrchestratorAgent] = None


def get_orchestrator() -> OrchestratorAgent:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = OrchestratorAgent()
    return _orchestrator


def reset_orchestrator() -> None:
    global _orchestrator
    _orchestrator = None


async def chat_endpoint(request: Request) -> JSONResponse:
    langfuse = get_langfuse()
    trace = None
    start_time = time.perf_counter()

    try:
        payload = await request.json()
        chat_req = ChatRequest(**payload)
    except (ValueError, ValidationError) as exc:
        return JSONResponse({"detail": str(exc)}, status_code=422)

    try:
        if langfuse:
            trace = langfuse.trace(
                name="chat_interaction",
                input={"message": chat_req.message, "session_id": chat_req.session_id},
                metadata={"session_id": chat_req.session_id},
            )

        result = get_orchestrator().process(chat_req.message)
        agent_used = result.get("agent_used", "research")
        response_text = result.get("response", "I couldn't process your request.")
        elapsed = time.perf_counter() - start_time

        in_tokens = max(1, len(chat_req.message.split()) * 2)
        out_tokens = max(1, len(response_text.split()) * 2)
        est_cost = (in_tokens * 0.00015 + out_tokens * 0.0006) / 1000.0

        store = get_store()
        session_id = chat_req.session_id or "default"
        store.add_conversation(
            session_id=session_id,
            user_message=chat_req.message,
            agent_used=agent_used,
            agent_response=response_text,
        )
        store.record_query_metric(
            agent_used=agent_used,
            latency_sec=elapsed,
            input_tokens=in_tokens,
            output_tokens=out_tokens,
            cost_usd=est_cost,
            success=True,
        )

        body = ChatResponse(
            response=response_text,
            session_id=session_id,
            agent_used=agent_used,
            sources=[f"Agent used: {agent_used}"],
        )

        if langfuse and trace:
            trace.update(
                output={"response": response_text, "agent_used": agent_used},
                metadata={"agent": agent_used, "session_id": session_id},
            )

        return JSONResponse(body.model_dump())
    except Exception as exc:
        if langfuse and trace:
            trace.update(output={"error": str(exc)}, level="ERROR")
        return JSONResponse({"detail": str(exc)}, status_code=500)


async def chat_health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


routes = [
    Route("/chat/", chat_endpoint, methods=["POST"]),
    Route("/chat", chat_endpoint, methods=["POST"]),
    Route("/chat/health", chat_health, methods=["GET"]),
]
