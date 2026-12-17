from typing import Any

from pydantic import BaseModel

from ..core import ChartData, ComparisonRow, Source


class ToolCall(BaseModel):
    name: str
    input: dict[str, Any]
    output: str = ""
    is_error: bool = False


class Usage(BaseModel):
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_s: float


class ResearchReport(BaseModel):
    summary: str
    table: list[ComparisonRow]
    charts: list[ChartData]
    sources: list[Source]
    tool_calls: list[ToolCall]
    usage: Usage
