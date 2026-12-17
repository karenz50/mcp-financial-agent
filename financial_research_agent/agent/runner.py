import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
    query,
)

from ..config import Settings
from ..core import ChartData, Comparison, ComparisonRow, Source
from .prompts import SYSTEM_PROMPT
from .report import ResearchReport, ToolCall, Usage

SERVER = "sec"
TOOLS = [
    "get_company_financials",
    "get_sec_filings",
    "calculate_financial_ratios",
    "compare_companies",
    "generate_chart_data",
]
PACKAGE = __package__.rsplit(".", 1)[0]
# directory that must be on sys.path for the mcp server subprocess to import this package
IMPORT_ROOT = Path(__file__).resolve().parents[len(__package__.split("."))]


class AgentError(Exception):
    pass


def _options(settings: Settings, model: str) -> ClaudeAgentOptions:
    server = {
        "type": "stdio",
        "command": sys.executable,
        "args": ["-m", f"{PACKAGE}.mcp_server"],
        "env": {
            "PYTHONPATH": str(IMPORT_ROOT),
            "SEC_USER_AGENT": settings.sec_user_agent,
            "CACHE_DIR": str(settings.cache_dir.resolve()),
        },
    }
    return ClaudeAgentOptions(
        model=model,
        system_prompt=SYSTEM_PROMPT,
        mcp_servers={SERVER: server},  # type: ignore[dict-item]
        tools=[],
        allowed_tools=[f"mcp__{SERVER}__{t}" for t in TOOLS],
        permission_mode="dontAsk",
        setting_sources=[],
        skills=[],
        max_turns=settings.agent_max_turns,
    )


def _text(content: str | list[dict[str, Any]] | None) -> str:
    return content if isinstance(content, str) else "".join(c.get("text", "") for c in content or [])


def _parse(text: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


class _Collector:
    """turns tool results into the report table, charts and sources"""

    def __init__(self) -> None:
        self.rows: dict[tuple[str, str], ComparisonRow] = {}
        self.charts: list[ChartData] = []
        self.sources: dict[str, Source] = {}

    def add_row(self, row: ComparisonRow) -> None:
        key = (row.ticker, row.metric)
        if key in self.rows:
            self.rows[key].values.update({y: v for y, v in row.values.items() if v is not None})
        else:
            self.rows[key] = row

    def add(self, tool: str, data: dict[str, Any]) -> None:
        for s in data.get("sources", []):
            self.sources.setdefault(s["url"], Source.model_validate(s))
        if tool == "compare_companies":
            for row in Comparison.model_validate(data).rows:
                self.add_row(row)
        elif tool == "generate_chart_data":
            self.charts.append(ChartData.model_validate(data))
        elif tool in ("get_company_financials", "calculate_financial_ratios"):
            for item in data.get("facts", data.get("ratios", [])):
                self.add_row(
                    ComparisonRow(
                        ticker=data["ticker"],
                        metric=item["metric"],
                        unit=item["unit"],
                        values={item["fiscal_year"]: item["value"]},
                    )
                )
        elif tool == "get_sec_filings":
            for f in data["filings"]:
                self.sources.setdefault(
                    f["url"], Source(title=f"{data['ticker']} {f['form']} filed {f['filing_date']}", url=f["url"])
                )


async def run_research_async(prompt: str, model: str | None = None, settings: Settings | None = None) -> ResearchReport:
    settings = settings or Settings()
    model = model or settings.agent_model
    start = time.perf_counter()
    calls: dict[str, ToolCall] = {}
    collector = _Collector()
    result: ResultMessage | None = None

    async for msg in query(prompt=prompt, options=_options(settings, model)):
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, ToolUseBlock):
                    calls[block.id] = ToolCall(name=block.name.removeprefix(f"mcp__{SERVER}__"), input=block.input)
        elif isinstance(msg, UserMessage) and isinstance(msg.content, list):
            for block in msg.content:
                if isinstance(block, ToolResultBlock) and block.tool_use_id in calls:
                    call = calls[block.tool_use_id]
                    call.is_error = bool(block.is_error)
                    call.output = _text(block.content)
                    data = _parse(call.output)
                    if not call.is_error and isinstance(data, dict):
                        collector.add(call.name, data)
        elif isinstance(msg, ResultMessage):
            result = msg

    if result is None or result.is_error:
        raise AgentError(result.result if result else "agent returned no result")
    usage = result.usage or {}
    return ResearchReport(
        summary=result.result or "",
        table=list(collector.rows.values()),
        charts=collector.charts,
        sources=list(collector.sources.values()),
        tool_calls=list(calls.values()),
        usage=Usage(
            model=model,
            input_tokens=sum(
                usage.get(k, 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
            ),
            output_tokens=usage.get("output_tokens", 0),
            cost_usd=result.total_cost_usd or 0.0,
            latency_s=round(time.perf_counter() - start, 2),
        ),
    )


def run_research(prompt: str, model: str | None = None) -> ResearchReport:
    return asyncio.run(run_research_async(prompt, model))
