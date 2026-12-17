from collections.abc import Callable
from typing import Literal

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from .. import core
from ..config import Settings


def _call[T](fn: Callable[[], T]) -> T:
    try:
        return fn()
    except core.DataError as e:
        raise ToolError(str(e)) from e


def create_server(settings: Settings | None = None) -> FastMCP:
    settings = settings or Settings()
    sec = core.SecClient(settings.sec_user_agent, settings.cache_dir)
    mcp = FastMCP("sec-financials")
    metrics = ", ".join(core.ALL_METRICS)

    @mcp.tool
    def get_company_financials(ticker: str, years: int = 3, end_year: int | None = None) -> core.CompanyFinancials:
        """annual income statement, balance sheet and cash flow items from sec 10-k xbrl data.
        end_year is a fiscal year, omit it for the latest years on file. values are raw usd."""
        return _call(
            lambda: core.get_company_financials(
                core.FinancialsRequest(ticker=ticker, years=years, end_year=end_year), sec
            )
        )

    @mcp.tool
    def get_sec_filings(ticker: str, forms: list[str] | None = None, limit: int = 10) -> core.Filings:
        """recent sec filings (default 10-K and 10-Q) with dates and links"""
        req = core.FilingsRequest(ticker=ticker, limit=limit, **({"forms": forms} if forms else {}))
        return _call(lambda: core.get_sec_filings(req, sec))

    @mcp.tool
    def calculate_financial_ratios(ticker: str, years: int = 3, end_year: int | None = None) -> core.Ratios:
        """revenue growth, gross/operating/net margin, free cash flow (ocf minus capex) and capex as % of revenue.
        percentages are in percent units, free cash flow in raw usd."""
        return _call(
            lambda: core.calculate_financial_ratios(
                core.FinancialsRequest(ticker=ticker, years=years, end_year=end_year), sec
            )
        )

    @mcp.tool(description=f"side by side table of metrics for several companies by fiscal year. metrics: {metrics}")
    def compare_companies(
        tickers: list[str], metrics: list[str], years: int = 3, end_year: int | None = None
    ) -> core.Comparison:
        return _call(
            lambda: core.compare_companies(
                core.CompareRequest(tickers=tickers, metrics=metrics, years=years, end_year=end_year), sec
            )
        )

    @mcp.tool(
        description=f"chart ready series for one metric across companies, drawn by the frontend. metrics: {metrics}"
    )
    def generate_chart_data(
        tickers: list[str],
        metric: str,
        years: int = 3,
        end_year: int | None = None,
        chart_type: Literal["line", "bar"] = "line",
    ) -> core.ChartData:
        return _call(
            lambda: core.generate_chart_data(
                core.ChartRequest(
                    tickers=tickers, metric=metric, years=years, end_year=end_year, chart_type=chart_type
                ),
                sec,
            )
        )

    return mcp
