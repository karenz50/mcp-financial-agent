from financial_research_agent.agent import ResearchReport, ToolCall, Usage
from financial_research_agent.core import ComparisonRow, Source
from financial_research_agent.evals.graders import Case, Tolerance, candidates, grade, matches

USAGE = Usage(model="m", input_tokens=0, output_tokens=0, cost_usd=0, latency_s=0)


def report(summary: str, table: list[ComparisonRow] | None = None, tools: tuple[str, ...] = ("compare_companies",)):
    return ResearchReport(
        summary=summary,
        table=table or [],
        charts=[],
        sources=[Source(title="t", url="u")],
        tool_calls=[ToolCall(name=t, input={}) for t in tools],
        usage=USAGE,
    )


def case(**kw):
    base = {
        "id": "x",
        "type": "lookup",
        "prompt": "p",
        "expected": [],
        "unavailable": False,
        "tolerance": Tolerance(),
        "tools": ["compare_companies"],
    }
    return Case.model_validate(base | kw)


def test_candidates_scale_units():
    values = [c.value for c in candidates("$245.1 billion, $3.2B, 44.6% and $74,071 million")]
    assert values == [245.1e9, 3.2e9, 44.6, 74_071e6]


def test_rounded_values_match():
    tol = Tolerance()
    assert matches(candidates("$3.2 billion")[0], 3.236e9, False, tol)
    assert not matches(candidates("$3 billion")[0], 3.236e9, False, tol)
    assert matches(candidates("44.6%")[0], 44.64, True, tol)
    assert not matches(candidates("45%")[0], 44.64, True, tol)


def test_grade_lookup_needs_number_in_summary():
    c = case(expected=[{"ticker": "MSFT", "metric": "revenue", "year": 2024, "value": 245_122e6}])
    assert grade(c, report("Revenue was $245.1 billion in FY2024.")).passed
    assert not grade(c, report("Revenue grew strongly.")).passed


def test_grade_comparison_falls_back_to_table():
    row = ComparisonRow(ticker="MSFT", metric="net_margin", unit="%", values={2024: 35.96})
    c = case(type="comparison", expected=[{"ticker": "MSFT", "metric": "net_margin", "year": 2024, "value": 35.96}])
    assert grade(c, report("Microsoft leads.", [row])).passed


def test_grade_unavailable():
    c = case(type="refusal", unavailable=True, tools=[])
    assert grade(c, report("That ticker is not recognized, so the data is unavailable.", tools=())).passed
    assert not grade(c, report("Revenue was $12 billion.", tools=())).passed
