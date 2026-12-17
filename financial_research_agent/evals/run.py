import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from ..agent import run_research_async
from ..config import Settings
from .graders import Case, grade, summarize
from .judge import judge

HERE = Path(__file__).parent


def load_cases(path: Path = HERE / "golden_set.jsonl") -> list[Case]:
    return [Case.model_validate_json(line) for line in path.read_text().splitlines() if line.strip()]


async def run_case(
    case: Case, model: str, settings: Settings, use_judge: bool, sem: asyncio.Semaphore
) -> dict[str, Any]:
    async with sem:
        row: dict[str, Any] = {"id": case.id, "type": case.type, "prompt": case.prompt}
        try:
            report = await run_research_async(case.prompt, model, settings)
            row |= {
                "summary": report.summary,
                "tool_calls": [t.model_dump(exclude={"output"}) for t in report.tool_calls],
                "usage": report.usage.model_dump(),
                "grade": grade(case, report).model_dump(),
            }
            if use_judge:
                row["judge"] = (await judge(case.prompt, report, settings.judge_model)).model_dump()
        except Exception as e:  # one failing case should not stop the run
            row["error"] = f"{type(e).__name__}: {e}"
        mark = "error" if "error" in row else "pass" if row["grade"]["passed"] else "FAIL"
        print(f"{mark:>5}  {case.id}", flush=True)
        return row


async def main(args: argparse.Namespace) -> int:
    settings = Settings()
    cases = [c for c in load_cases() if not args.ids or c.id in args.ids][: args.limit]
    sem = asyncio.Semaphore(args.concurrency)
    rows = await asyncio.gather(*(run_case(c, args.model, settings, not args.no_judge, sem) for c in cases))
    summary = summarize(rows)

    out = HERE / "results" / f"{datetime.now():%Y%m%d_%H%M%S}_{args.model}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "model": args.model,
                "judge_model": settings.judge_model,
                "label": args.label,
                "summary": summary,
                "cases": rows,
            },
            indent=2,
        )
    )
    print(
        f"\nmodel {args.model}  accuracy {summary['accuracy']:.1%}  numbers {summary['number_accuracy']:.1%}  "
        f"judge {summary['judge_score']}  cost ${summary['avg_cost_usd']}/query  latency {summary['avg_latency_s']}s"
    )
    print(f"wrote {out}")
    if summary["accuracy"] < settings.eval_min_accuracy:
        print(f"accuracy below threshold {settings.eval_min_accuracy:.0%}")
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="run the golden set against the agent")
    parser.add_argument("--model", default=Settings().agent_model)
    parser.add_argument("--ids", nargs="*", help="only run these case ids")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--no-judge", action="store_true")
    parser.add_argument("--label", default="", help="free text tag saved with the results, e.g. baseline")
    sys.exit(asyncio.run(main(parser.parse_args())))
