# Financial Research Agent

An AI agent that pulls, analyzes and compares public company financials from SEC EDGAR. Ask a question in plain English and get back numbers, a short written analysis, a comparison table, charts and links to the filings behind them.

> Compare Microsoft, Google, and Amazon on revenue growth, profit margins, capital expenditures, and free cash flow over the past three years.

## Architecture

```
                 web/ (Next.js)            your Flask app          Claude Desktop / Code
                      │ HTTP                    │ import                 │ MCP (stdio)
                      ▼                         ▼                        │
                 api/ (FastAPI)  ──────►  agent/ run_research()          │
                                                │ Claude Agent SDK       │
                                                ▼                        ▼
                                          mcp_server/ (FastMCP, thin wrapper)
                                                │
                                                ▼
                                          core/ (pure Python + Pydantic)
                                                │
                                                ▼
                                SEC EDGAR companyfacts + submissions ──► data/cache/
```

All Python code lives in one package, `financial_research_agent/`:

| folder | role |
|---|---|
| `core/` | all financial logic: SEC client with disk cache, XBRL tag fallbacks, ratios, comparisons, chart data. No framework imports. Functions take and return Pydantic models. |
| `mcp_server/` | exposes the `core/` functions as MCP tools. No business logic. |
| `agent/` | the Claude Agent SDK agent. `run_research(prompt, model=None) -> ResearchReport` |
| `api/` | `POST /research` and `GET /health` |
| `evals/` | golden set, graders, LLM judge, runner and results ([evals/README.md](financial_research_agent/evals/README.md)) |
| `config.py` | every setting, loaded from env vars or `.env` |

Outside the package: `web/` (frontend), `tests/` (unit tests on trimmed fixture data), `data/cache/` (SEC responses, gitignored).

The project folder is named `financial-research-agent` in the spec, but Python can't import a name with hyphens, so the package is `financial_research_agent`.

### MCP tools

| tool | returns |
|---|---|
| `get_company_financials` | annual revenue, cost of revenue, gross profit, operating income, net income, diluted EPS, operating cash flow, capex, assets, liabilities, equity and cash, each with its tag, filing and date |
| `get_sec_filings` | recent 10-K and 10-Q filings with dates and links |
| `calculate_financial_ratios` | revenue growth, gross, operating and net margin, free cash flow (OCF minus capex), capex as % of revenue |
| `compare_companies` | side by side table of any of these metrics across tickers and fiscal years |
| `generate_chart_data` | chart-ready labels and series. The frontend draws the chart; the backend never renders images. |

Notes on the data:

- Tickers map to CIKs through SEC's `company_tickers.json`.
- Each metric tries a list of XBRL tags in priority order, year by year. Gross profit is derived from revenue minus cost of revenue when a company doesn't file it.
- A fiscal year is labeled by the calendar year in which it ends, so Microsoft's FY2024 ends June 2024 and NVIDIA's FY2025 ends January 2025. Values are the latest reported, so restatements in later 10-Ks win.
- Unknown tickers, unknown metrics and missing years come back as clear messages to the agent, not crashes.

## Setup

```bash
cp .env.example .env    # set SEC_USER_AGENT to your name and email, as SEC requires
```

Claude credentials: the Agent SDK uses `ANTHROPIC_API_KEY` if it is set, otherwise your local Claude Code login. Use an API key for anything shared or deployed. A Claude login draws on that account's usage limits.

### Run

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn --factory financial_research_agent.api:create_app --port 8000

cd web && npm install && npm run dev     # http://localhost:3000
```

From Python directly:

```python
from financial_research_agent.agent import run_research

report = run_research("What was NVIDIA's revenue growth in fiscal 2025?", model="claude-haiku-5-5")
print(report.summary, report.usage)
```

### Tests and checks

```bash
pytest -q                 # offline, uses tests/fixtures
ruff check . && ruff format --check . && mypy
cd web && npm run lint && npm run typecheck
```

## Connecting the MCP server to Claude

The server speaks MCP over stdio: `python -m financial_research_agent.mcp_server`.

**Claude Code**

```bash
claude mcp add sec-financials \
  -e SEC_USER_AGENT="Your Name you@example.com" \
  -e CACHE_DIR="$PWD/data/cache" \
  -- "$PWD/.venv/bin/python" -m financial_research_agent.mcp_server
```

**Claude Desktop** (`claude_desktop_config.json`)

```json
{
  "mcpServers": {
    "sec-financials": {
      "command": "/absolute/path/to/.venv/bin/python",
      "args": ["-m", "financial_research_agent.mcp_server"],
      "env": {
        "SEC_USER_AGENT": "Your Name you@example.com",
        "CACHE_DIR": "/absolute/path/to/data/cache",
        "PYTHONPATH": "/absolute/path/to/project"
      }
    }
  }
}
```

To try the tools by hand: `npx @modelcontextprotocol/inspector .venv/bin/python -m financial_research_agent.mcp_server`.

## Eval results

39 golden cases (lookups, ratios, comparisons, refusals), with rule-based graders plus a Haiku-tier LLM judge. Full details are in [evals/README.md](financial_research_agent/evals/README.md).

| run | model | accuracy | number accuracy | judge (1-5) | cost / query | latency |
|---|---|---|---|---|---|---|
| baseline | `claude-haiku-5-5` | 89.7% | 90.0% | 4.59 | $0.0015 | 5.87s |
| baseline | `claude-sonnet-5-5` | 87.2% | 88.0% | 4.59 | $0.0296 | 6.83s |
| improved | `claude-haiku-5-5` | **100.0%** | 100.0% | 4.49 | $0.0011 | 6.05s |
| improved | `claude-sonnet-5-5` | 89.7%* | 100.0% | 4.55 | $0.0208 | 7.03s |

**Before and after:** the baseline missed Amazon and NVIDIA capex, because they use `PaymentsToAcquireProductiveAssets`, and Alphabet's gross margin, because it files no `GrossProfit` tag. Adding XBRL tag fallbacks and a derived gross profit fixed every one of these failures. Number accuracy went from about 89% to 100% on both models.

\* 4 cases never ran because the account hit its usage limit. All 35 cases that ran passed.

```bash
python -m financial_research_agent.evals.run --model claude-sonnet-5-5
```

## Integrating into another project

Copy the `financial_research_agent/` folder into your project, add the dependencies from `pyproject.toml`, and set the env vars from `.env.example`. No code changes are needed: the package uses relative imports, keeps no global state, and reads all config in `config.py`.

**(a) Call `run_research` from a Flask route**

```python
from flask import Flask, jsonify, request

from financial_research_agent.agent import run_research

app = Flask(__name__)


@app.post("/research")
def research():
    report = run_research(request.json["prompt"])
    return jsonify(report.model_dump(mode="json"))
```

`run_research` is synchronous. Inside an async framework, call `await run_research_async(prompt)` instead.

Or skip the agent and use the data layer directly:

```python
from financial_research_agent.config import Settings
from financial_research_agent.core import CompareRequest, SecClient, compare_companies

settings = Settings()
sec = SecClient(settings.sec_user_agent, settings.cache_dir)
table = compare_companies(CompareRequest(tickers=["MSFT", "GOOGL"], metrics=["net_margin", "free_cash_flow"]), sec)
```

**(b) Connect your own Claude agent to the MCP server**

```python
import sys

from claude_agent_sdk import ClaudeAgentOptions, query

options = ClaudeAgentOptions(
    mcp_servers={
        "sec": {
            "type": "stdio",
            "command": sys.executable,
            "args": ["-m", "financial_research_agent.mcp_server"],
            "env": {"SEC_USER_AGENT": "Your Name you@example.com"},
        }
    },
    allowed_tools=[
        "mcp__sec__compare_companies",
        "mcp__sec__get_company_financials",
        "mcp__sec__calculate_financial_ratios",
        "mcp__sec__get_sec_filings",
        "mcp__sec__generate_chart_data",
    ],
)

async for message in query(prompt="How did Meta's capex change from fiscal 2023 to 2025?", options=options):
    print(message)
```

Any other MCP client can launch the same command.

## Configuration

| env var | default | purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | none | Claude credentials (otherwise the local Claude login is used) |
| `SEC_USER_AGENT` | none | required by SEC before any network fetch |
| `AGENT_MODEL` | `claude-opus-5-5` | model for `run_research` |
| `JUDGE_MODEL` | `claude-haiku-5-5` | model for the LLM judge |
| `CACHE_DIR` | `data/cache` | SEC response cache. Delete it to refresh the data. |
| `EVAL_MIN_ACCURACY` | `0.8` | eval runs, and the CI eval job, fail below this |
| `CORS_ORIGINS` | `["*"]` | allowed origins for the API |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | API base URL for the frontend |

## CI

`.github/workflows/ci.yml` runs on every push: ruff, mypy, pytest on fixture data (no API calls), then eslint and `tsc --noEmit` for the web app. A manual `workflow_dispatch` also runs the full eval suite. It uses the `ANTHROPIC_API_KEY` secret and the `SEC_USER_AGENT` repo variable, uploads the results as an artifact, and fails below `EVAL_MIN_ACCURACY`.
