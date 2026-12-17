import asyncio

from fastmcp import Client

from financial_research_agent.config import Settings
from financial_research_agent.mcp_server import create_server

from .conftest import FIXTURES


def test_tools_and_errors():
    server = create_server(Settings(cache_dir=FIXTURES, sec_user_agent=""))

    async def run():
        async with Client(server) as client:
            names = {t.name for t in await client.list_tools()}
            ok = await client.call_tool("compare_companies", {"tickers": ["MSFT"], "metrics": ["revenue"], "years": 1})
            bad = await client.call_tool("get_company_financials", {"ticker": "ZZZQ"}, raise_on_error=False)
            return names, ok, bad

    names, ok, bad = asyncio.run(run())
    assert names == {
        "get_company_financials",
        "get_sec_filings",
        "calculate_financial_ratios",
        "compare_companies",
        "generate_chart_data",
    }
    assert ok.structured_content["rows"][0]["ticker"] == "MSFT"
    assert bad.is_error and "unknown ticker" in bad.content[0].text
