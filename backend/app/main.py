"""Financial RAG System ASGI entrypoint (Starlette + Uvicorn compatible)."""

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.api.routes import chat, documents, metrics


async def root(request: Request) -> JSONResponse:
    return JSONResponse(
        {
            "message": "Financial RAG System API",
            "version": "1.1.0",
            "status": "running",
        }
    )


async def health_check(request: Request) -> JSONResponse:
    return JSONResponse({"status": "healthy"})


routes = [
    Route("/", root, methods=["GET"]),
    Route("/health", health_check, methods=["GET"]),
    *documents.routes,
    *chat.routes,
    *metrics.routes,
]

middleware = [
    Middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
]

app = Starlette(debug=False, routes=routes, middleware=middleware)
