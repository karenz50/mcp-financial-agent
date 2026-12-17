from fastapi.testclient import TestClient

from financial_research_agent.agent import ResearchReport, Usage
from financial_research_agent.api import create_app


async def fake_research(prompt: str, model: str | None) -> ResearchReport:
    usage = Usage(model=model or "default", input_tokens=1, output_tokens=1, cost_usd=0, latency_s=0)
    return ResearchReport(summary=prompt, table=[], charts=[], sources=[], tool_calls=[], usage=usage)


def test_endpoints():
    client = TestClient(create_app(research=fake_research))
    assert client.get("/health").json() == {"status": "ok"}
    resp = client.post("/research", json={"prompt": "hello there", "model": "m"})
    assert resp.status_code == 200
    assert resp.json()["summary"] == "hello there" and resp.json()["usage"]["model"] == "m"
    assert client.post("/research", json={"prompt": ""}).status_code == 422
