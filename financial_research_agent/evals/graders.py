import re
from typing import Any

from pydantic import BaseModel

from ..agent import ResearchReport
from ..core.metrics import unit_of

SCALE = {
    "t": 1e12,
    "trillion": 1e12,
    "tn": 1e12,
    "b": 1e9,
    "billion": 1e9,
    "bn": 1e9,
    "m": 1e6,
    "million": 1e6,
    "mn": 1e6,
    "k": 1e3,
    "thousand": 1e3,
}
NUMBER = re.compile(
    r"(?<![\w.])(-)?\$?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*(%|trillion|billion|million|thousand|tn|bn|mn|[tbmk])?(?!\w)",
    re.IGNORECASE,
)
UNAVAILABLE = re.compile(
    r"not (?:available|found|recogni[sz]ed|reported|on file|a valid|in sec)|unavailable|unknown ticker|"
    r"no (?:data|filings?|records?|sec|annual|such|xbrl|information|forecasts?)|"
    r"could(?:n't| not) (?:find|locate|retrieve)|does(?:n't| not) (?:exist|appear|have)|"
    r"(?:cannot|can't|unable to) (?:provide|predict|forecast|find|answer)|isn't (?:available|a valid)",
    re.IGNORECASE,
)


class Candidate(BaseModel):
    value: float
    half_unit: float
    pct: bool


class Expected(BaseModel):
    ticker: str
    metric: str
    year: int
    value: float


class Tolerance(BaseModel):
    rel: float = 0.005
    pct_points: float = 0.1


class Case(BaseModel):
    id: str
    type: str
    prompt: str
    expected: list[Expected]
    unavailable: bool
    tolerance: Tolerance
    tools: list[str]


class Grade(BaseModel):
    numbers_found: int
    numbers_total: int
    tools_ok: bool
    sources_ok: bool
    unavailable_ok: bool
    passed: bool


def candidates(text: str) -> list[Candidate]:
    out = []
    for sign, whole, frac, unit in NUMBER.findall(text.replace("−", "-")):
        value = float(whole.replace(",", "") + frac) * (-1 if sign else 1)
        half = 0.5 * 10 ** -(len(frac) - 1 if frac else 0)
        unit = unit.lower()
        if unit == "%":
            out.append(Candidate(value=value, half_unit=half, pct=True))
        elif unit:
            out.append(Candidate(value=value * SCALE[unit], half_unit=half * SCALE[unit], pct=False))
        else:
            out += [Candidate(value=value * s, half_unit=half * s, pct=False) for s in (1, 1e6, 1e9)]
    return out


def matches(c: Candidate, expected: float, pct: bool, tol: Tolerance) -> bool:
    err = abs(c.value - expected)
    if pct:
        return err <= tol.pct_points
    # a value printed at lower precision is fine if it is the rounded expected value, within 2%
    return not c.pct and (err <= tol.rel * abs(expected) or (err <= c.half_unit and err <= 0.02 * abs(expected)))


def in_table(report: ResearchReport, e: Expected, tol: Tolerance) -> bool:
    for row in report.table:
        if row.ticker == e.ticker and row.metric == e.metric and (v := row.values.get(e.year)) is not None:
            return matches(Candidate(value=v, half_unit=0, pct=row.unit == "%"), e.value, row.unit == "%", tol)
    return False


def grade(case: Case, report: ResearchReport) -> Grade:
    found_in_text = candidates(report.summary)
    found = 0
    for e in case.expected:
        pct = unit_of(e.metric) == "%"
        ok = any(matches(c, e.value, pct, case.tolerance) for c in found_in_text)
        # comparisons state a few headline numbers, the rest live in the table
        if not ok and case.type == "comparison":
            ok = in_table(report, e, case.tolerance)
        found += ok
    called = {t.name for t in report.tool_calls}
    tools_ok = not case.tools or bool(called & set(case.tools))
    sources_ok = not case.expected or bool(report.sources)
    unavailable_ok = not case.unavailable or bool(UNAVAILABLE.search(report.summary))
    return Grade(
        numbers_found=found,
        numbers_total=len(case.expected),
        tools_ok=tools_ok,
        sources_ok=sources_ok,
        unavailable_ok=unavailable_ok,
        passed=found == len(case.expected) and tools_ok and sources_ok and unavailable_ok,
    )


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    done = [r for r in rows if "grade" in r]
    scores = [r["judge"]["score"] for r in done if r.get("judge")]
    n = len(rows) or 1
    return {
        "cases": len(rows),
        "errors": len(rows) - len(done),
        "accuracy": round(sum(r["grade"]["passed"] for r in done) / n, 3),
        "number_accuracy": round(
            sum(r["grade"]["numbers_found"] for r in done) / max(1, sum(r["grade"]["numbers_total"] for r in done)), 3
        ),
        "judge_score": round(sum(scores) / len(scores), 2) if scores else None,
        "avg_cost_usd": round(sum(r["usage"]["cost_usd"] for r in done) / max(1, len(done)), 4),
        "avg_latency_s": round(sum(r["usage"]["latency_s"] for r in done) / max(1, len(done)), 2),
    }
