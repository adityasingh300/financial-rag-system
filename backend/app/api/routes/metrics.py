"""System metrics summary route backed by SQLite telemetry."""

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.models.database import get_store


async def get_metrics_summary(request: Request) -> JSONResponse:
    """Return real persisted document, chunk, query, and agent metrics."""
    summary = get_store().get_metrics_summary()
    return JSONResponse(summary)


routes = [
    Route("/metrics/summary", get_metrics_summary, methods=["GET"]),
]
