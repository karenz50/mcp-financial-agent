import json

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query
from pydantic import BaseModel, Field

from ..agent import ResearchReport

RUBRIC = """You grade answers from a financial research agent. Score the answer from 1 to 5:
5: faithful to the tool data, answers the question fully, no invented numbers
4: faithful and answers the question, minor omissions or awkward wording
3: mostly faithful but misses part of the question or has a small numeric slip
2: notable errors, unsupported claims or misses the main question
1: wrong, invented numbers, or claims data exists when the tools said it does not

Every number in the answer must be supported by the tool data. When the tools report missing data, a good \
answer says so instead of guessing. Give a one line reason."""


class Judgment(BaseModel):
    score: int = Field(ge=1, le=5)
    reason: str


async def judge(prompt: str, report: ResearchReport, model: str) -> Judgment:
    evidence = json.dumps([c.model_dump() for c in report.tool_calls])
    message = f"Question:\n{prompt}\n\nTool calls and results:\n{evidence}\n\nAnswer:\n{report.summary}"
    options = ClaudeAgentOptions(
        model=model,
        system_prompt=RUBRIC,
        tools=[],
        setting_sources=[],
        skills=[],
        output_format={"type": "json_schema", "schema": Judgment.model_json_schema()},
    )
    async for msg in query(prompt=message, options=options):
        if isinstance(msg, ResultMessage):
            if msg.structured_output:
                return Judgment.model_validate(msg.structured_output)
            raise RuntimeError(f"judge returned no structured output: {msg.result}")
    raise RuntimeError("judge returned no result")
