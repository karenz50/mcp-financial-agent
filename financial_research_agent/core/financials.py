from typing import Any

import pandas as pd

from .metrics import BASE_METRICS, MetricSpec
from .models import CompanyFinancials, Fact, FinancialsRequest, Source
from .sec import SecClient, concept_url, filing_url

ANNUAL_FORMS = {"10-K", "10-K/A"}
DERIVED_SEP = " - "


def _annual_facts(gaap: dict[str, Any], metric: str, spec: MetricSpec) -> pd.DataFrame:
    frames = []
    for priority, tag in enumerate(spec.tags):
        points = gaap.get(tag, {}).get("units", {}).get(spec.unit)
        if points:
            frames.append(pd.DataFrame(points).assign(tag=tag, priority=priority))
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df = df[df["form"].isin(ANNUAL_FORMS)].copy()
    df["end"] = pd.to_datetime(df["end"])
    if not spec.instant:
        days = (df["end"] - pd.to_datetime(df["start"])).dt.days
        df = df[days.between(350, 380)]
    df["fiscal_year"] = df["end"].dt.year
    df = df.sort_values(["fiscal_year", "priority", "filed"], ascending=[True, True, False])
    return df.drop_duplicates("fiscal_year").assign(metric=metric)


def _derive_gross_profit(facts: list[Fact]) -> list[Fact]:
    """many filers skip GrossProfit, derive it as revenue minus cost of revenue"""
    by_key = {(f.metric, f.fiscal_year): f for f in facts}
    derived = []
    for (metric, year), rev in by_key.items():
        cost = by_key.get(("cost_of_revenue", year))
        if metric == "revenue" and cost and ("gross_profit", year) not in by_key:
            derived.append(
                rev.model_copy(
                    update={
                        "metric": "gross_profit",
                        "value": rev.value - cost.value,
                        "tag": f"{rev.tag}{DERIVED_SEP}{cost.tag}",
                    }
                )
            )
    return derived


def get_company_financials(req: FinancialsRequest, sec: SecClient) -> CompanyFinancials:
    cik, name = sec.company(req.ticker)
    gaap = sec.companyfacts(cik).get("facts", {}).get("us-gaap", {})
    frames = [f for m, spec in BASE_METRICS.items() if not (f := _annual_facts(gaap, m, spec)).empty]
    ticker = req.ticker.upper()
    if not frames:
        return CompanyFinancials(
            ticker=ticker,
            cik=cik,
            name=name,
            fiscal_years=[],
            latest_fiscal_year=None,
            facts=[],
            missing=[f"{ticker} has no annual us-gaap XBRL data in SEC filings"],
        )

    df = pd.concat(frames, ignore_index=True)
    latest = int(df["fiscal_year"].max())
    end_year = req.end_year or latest
    years = list(range(end_year - req.years + 1, end_year + 1))
    df = df[df["fiscal_year"].isin(years)]

    facts = [
        Fact(
            metric=r["metric"],
            fiscal_year=r["fiscal_year"],
            value=r["val"],
            unit=BASE_METRICS[r["metric"]].unit,
            tag=r["tag"],
            period_end=r["end"].date(),
            form=r["form"],
            accession=r["accn"],
            filed=r["filed"],
        )
        for r in df.to_dict("records")
    ]
    facts += _derive_gross_profit(facts)
    missing = [future_note(ticker, latest, end_year)] if end_year > latest else []
    for m in BASE_METRICS:
        absent = [y for y in years if y <= latest and not any(f.metric == m and f.fiscal_year == y for f in facts)]
        if absent:
            missing.append(absent_note(ticker, m, absent))

    return CompanyFinancials(
        ticker=ticker,
        cik=cik,
        name=name,
        fiscal_years=years,
        latest_fiscal_year=latest,
        facts=facts,
        missing=missing,
        sources=sources_for(cik, ticker, facts),
    )


def future_note(ticker: str, latest: int, end_year: int) -> str:
    return f"{ticker}: latest annual report on file is FY{latest}, no data for FY{latest + 1}-FY{end_year}"


def absent_note(ticker: str, metric: str, years: list[int]) -> str:
    return f"{ticker}: {metric} not available for FY{', FY'.join(map(str, years))}"


def sources_for(cik: str, ticker: str, facts: list[Fact]) -> list[Source]:
    filings = {(f.accession, f.form, f.filed) for f in facts}
    tags = sorted({t for f in facts for t in f.tag.split(DERIVED_SEP)})
    return [
        *(
            Source(title=f"{ticker} {form} filed {filed}", url=filing_url(cik, acc))
            for acc, form, filed in sorted(filings, key=lambda x: x[2], reverse=True)
        ),
        *(Source(title=f"{ticker} XBRL us-gaap:{tag}", url=concept_url(cik, tag)) for tag in tags),
    ]
