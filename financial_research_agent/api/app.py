from collections.abc import Awaitable, Callable

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from ..agent import AgentError, ResearchReport, run_research_async
from ..config import Settings

Research = Callable[[str, str | None], Awaitable[ResearchReport]]


class ResearchRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=2000)
    model: str | None = None


def create_app(research: Research | None = None, settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    run = research or (lambda prompt, model: run_research_async(prompt, model, settings))
    app = FastAPI(title="Financial Research Agent")
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/research")
    async def research_endpoint(req: ResearchRequest) -> ResearchReport:
        try:
            return await run(req.prompt, req.model)
        except AgentError as e:
            raise HTTPException(502, f"agent failed: {e}") from e

    return app
