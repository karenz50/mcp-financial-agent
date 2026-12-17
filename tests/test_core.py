import pytest

from financial_research_agent.core import (
    ChartRequest,
    CompanyFinancials,
    CompareRequest,
    DataError,
    FilingsRequest,
    FinancialsRequest,
    SecClient,
    calculate_financial_ratios,
    compare_companies,
    generate_chart_data,
    get_company_financials,
    get_sec_filings,
    ratios_from_financials,
)
from financial_research_agent.core.models import Fact


def test_msft_financials(sec):
    fin = get_company_financials(FinancialsRequest(ticker="msft", years=3, end_year=2024), sec)
    assert fin.ticker == "MSFT" and fin.fiscal_years == [2022, 2023, 2024]
    assert fin.get("revenue", 2024) == 245_122_000_000
    assert fin.get("net_income", 2024) == 88_136_000_000
    assert fin.get("capex", 2024) == 44_477_000_000
    assert fin.get("total_assets", 2024) == 512_163_000_000
    assert any("Archives/edgar/data/789019" in s.url for s in fin.sources)


def test_latest_years_by_default(sec):
    fin = get_company_financials(FinancialsRequest(ticker="GOOGL", years=2), sec)
    assert fin.fiscal_years == [fin.latest_fiscal_year - 1, fin.latest_fiscal_year]


def test_future_year_is_reported_missing(sec):
    fin = get_company_financials(FinancialsRequest(ticker="MSFT", years=1, end_year=2032), sec)
    assert fin.facts == []
    assert "no data for FY" in fin.missing[0]


def test_unknown_ticker(sec):
    with pytest.raises(DataError, match="unknown ticker"):
        get_company_financials(FinancialsRequest(ticker="ZZZQ"), sec)


def test_offline_without_cache(tmp_path):
    with pytest.raises(DataError, match="no cached SEC data"):
        SecClient("", tmp_path, offline=True).company("MSFT")


def test_ratios(sec):
    ratios = calculate_financial_ratios(FinancialsRequest(ticker="MSFT", years=2, end_year=2024), sec)
    values = {(r.metric, r.fiscal_year): r.value for r in ratios.ratios}
    assert ratios.fiscal_years == [2023, 2024]
    assert values[("operating_margin", 2024)] == 44.64
    assert values[("revenue_growth", 2024)] == 15.67
    assert values[("free_cash_flow", 2024)] == 118_548_000_000 - 44_477_000_000
    assert values[("capex_pct_revenue", 2024)] == 18.14


def test_ratios_handle_gaps():
    fact = Fact(
        metric="revenue",
        fiscal_year=2024,
        value=100.0,
        unit="USD",
        tag="Revenues",
        period_end="2024-12-31",
        form="10-K",
        accession="x",
        filed="2025-02-01",
    )
    fin = CompanyFinancials(ticker="X", cik="1", name="X", fiscal_years=[2024], latest_fiscal_year=2024, facts=[fact])
    values = {r.metric: r.value for r in ratios_from_financials(fin).ratios}
    assert values["revenue_growth"] is None and values["net_margin"] is None and values["free_cash_flow"] is None


def test_compare(sec):
    comp = compare_companies(
        CompareRequest(tickers=["MSFT", "GOOGL", "ZZZQ"], metrics=["revenue", "net_margin"], years=2, end_year=2024),
        sec,
    )
    assert [(r.ticker, r.metric) for r in comp.rows] == [
        ("MSFT", "revenue"),
        ("MSFT", "net_margin"),
        ("GOOGL", "revenue"),
        ("GOOGL", "net_margin"),
    ]
    assert comp.rows[2].values == {2023: 307_394_000_000, 2024: 350_018_000_000}
    assert any("ZZZQ" in m for m in comp.missing)
    assert comp.sources


def test_compare_rejects_unknown_metric(sec):
    with pytest.raises(DataError, match="unknown metrics"):
        compare_companies(CompareRequest(tickers=["MSFT"], metrics=["vibes"]), sec)


def test_chart(sec):
    chart = generate_chart_data(
        ChartRequest(tickers=["MSFT", "GOOGL"], metric="revenue", years=2, end_year=2024, chart_type="bar"), sec
    )
    assert chart.labels == ["FY2023", "FY2024"]
    assert [s.name for s in chart.series] == ["MSFT", "GOOGL"]
    assert all(len(s.data) == len(chart.labels) for s in chart.series)


def test_filings(sec):
    filings = get_sec_filings(FilingsRequest(ticker="MSFT", forms=["10-K"], limit=2), sec)
    assert len(filings.filings) == 2
    assert all(f.form == "10-K" for f in filings.filings)
    assert filings.filings[0].url.endswith("-index.htm")


def test_capex_tag_fallback(sec):
    amzn = get_company_financials(FinancialsRequest(ticker="AMZN", years=1, end_year=2024), sec)
    nvda = get_company_financials(FinancialsRequest(ticker="NVDA", years=1, end_year=2025), sec)
    assert amzn.get("capex", 2024) == 82_999_000_000
    assert nvda.get("capex", 2025) == 3_236_000_000


def test_gross_profit_derived_when_not_reported(sec):
    fin = get_company_financials(FinancialsRequest(ticker="GOOGL", years=1, end_year=2024), sec)
    gp = next(f for f in fin.facts if f.metric == "gross_profit")
    assert gp.value == 350_018_000_000 - 146_306_000_000
    assert gp.tag == "Revenues - CostOfRevenue"
    assert any(s.title.endswith("us-gaap:CostOfRevenue") for s in fin.sources)
