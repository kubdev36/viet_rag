"""Điểm khởi động API. Tài liệu API tự sinh tại /docs."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import settings
from app.core.logging import setup_logging
from app.llm import LLMUnavailable
from app.storage import get_storage


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    get_storage().ensure_ready()
    yield


async def _llm_unavailable(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content={"detail": str(exc)})


def create_app() -> FastAPI:
    app = FastAPI(title="RAG Studio API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_exception_handler(LLMUnavailable, _llm_unavailable)
    app.include_router(api_router, prefix="/api")
    return app


app = create_app()
