# Evals

The golden set has 39 cases in `golden_set.jsonl`:

| type | cases | what it checks |
|---|---|---|
| lookup | 14 | one reported figure, e.g. MSFT FY2024 revenue |
| ratio | 11 | a calculated figure, e.g. AAPL FY2024 gross margin |
| comparison | 9 | several companies and metrics side by side |
| refusal | 5 | fake ticker, future year, pre XBRL year, a forecast, a mixed real and fake ticker |

Expected values come straight from the raw `companyfacts` XBRL facts in each company's latest 10-K, not from `core/`. Spot checks against the published 10-Ks agree, e.g. MSFT FY2024 revenue $245,122M, AAPL FY2024 net income $93,736M, NVDA FY2025 revenue $130,497M.

## Graders

A case passes only if every rule check passes:

- **numbers**: each expected value appears in the summary, within `tolerance` (0.5% relative for money, 0.1 points for percentages). A rounded figure like "$3.2 billion" for $3.236B also counts if it is the correctly rounded value and within 2%. For comparisons, a value that isn't in the summary may instead be found in the report table.
- **tools**: at least one of the case's acceptable tools was called
- **sources**: the report cites at least one source
- **unavailable**: refusal cases must say the data is unavailable

The **LLM judge** (`JUDGE_MODEL`, Haiku tier by default) reads the question, every tool call with its raw output, and the summary. It scores 1 to 5 for faithfulness, answering the question, and no invented numbers, and gives a one line reason. The judge score is reported alongside accuracy; it does not decide pass or fail.

## Running

```bash
python -m financial_research_agent.evals.run --model claude-sonnet-5-5
python -m financial_research_agent.evals.run --model claude-haiku-5-5 --ids lookup-amzn-capex-2024 --no-judge
python -m financial_research_agent.evals.compare financial_research_agent/evals/results/*.json   # markdown table
```

Each run writes `results/<timestamp>_<model>.json` and exits non zero when accuracy falls below `EVAL_MIN_ACCURACY` (default 0.8).

## Results

Run on 2026-12-16 against SEC data cached that day.

| run | model | accuracy | number accuracy | judge (1-5) | cost / query | latency |
|---|---|---|---|---|---|---|
| baseline | `claude-haiku-5-5` | 89.7% | 90.0% | 4.59 | $0.0015 | 5.87s |
| baseline | `claude-sonnet-5-5` | 87.2% | 88.0% | 4.59 | $0.0296 | 6.83s |
| improved | `claude-haiku-5-5` | **100.0%** | 100.0% | 4.49 | $0.0011 | 6.05s |
| improved | `claude-sonnet-5-5` | 89.7%* | 100.0% | 4.55 | $0.0208 | 7.03s |

\* The improved Sonnet run hit the account's usage limit partway through. 4 cases never ran and count as failures above. All 35 cases that ran passed. Rerun just those cases with `--ids compare-tsla-ko-gross-margin-2024 refuse-fake-ticker refuse-forecast refuse-partial-fake-company` to finish the run.

### Before and after

**Baseline failures**, the same on both models: Amazon and NVIDIA capex came back missing, so `lookup-amzn-capex-2024`, `lookup-nvda-capex-2025`, `ratio-amzn-fcf-2024` and the headline `compare-msft-googl-amzn` case all failed. Sonnet also failed `ratio-googl-gross-margin-2024`, because Alphabet doesn't report a `GrossProfit` tag. In each case the agent correctly said the data was unavailable instead of guessing, so judge scores stayed high while accuracy dropped.

**Improvement** (better XBRL tag fallbacks in `core/metrics.py` and `core/financials.py`):

- capex falls back to `PaymentsToAcquireProductiveAssets`, which Amazon and NVIDIA use
- gross profit is derived as revenue minus cost of revenue when `GrossProfit` isn't filed (Alphabet, Amazon, Meta, Walmart, Netflix); both source tags are cited
- extra fallbacks for revenue, net income, operating cash flow and equity

**Effect**: number accuracy went from 88 to 90% up to 100% on both models, and every baseline failure now passes.

### Model comparison

On this task Haiku 5.5 matches Sonnet 5.5 on accuracy at about 5% of the cost per query, with similar latency. The tools do the arithmetic, so the model mostly has to choose the right tool and report figures faithfully. Haiku is a sensible default for this workload. Sonnet's answers are a little more thorough in comparisons but not more accurate.
