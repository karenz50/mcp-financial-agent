import json
import sys
from pathlib import Path


def table(paths: list[str]) -> str:
    lines = [
        "| run | model | accuracy | number accuracy | judge (1-5) | cost / query | latency |",
        "|---|---|---|---|---|---|---|",
    ]
    for p in paths:
        data = json.loads(Path(p).read_text())
        s = data["summary"]
        lines.append(
            f"| {data.get('label') or Path(p).stem} | `{data['model']}` | {s['accuracy']:.1%} | "
            f"{s['number_accuracy']:.1%} | {s['judge_score']} | ${s['avg_cost_usd']:.4f} | {s['avg_latency_s']}s |"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    print(table(sys.argv[1:]))
