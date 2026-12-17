from pydantic import BaseModel


class MetricSpec(BaseModel):
    tags: list[str]
    unit: str = "USD"
    instant: bool = False


# xbrl tags in priority order, first tag with a value for a given year wins
BASE_METRICS: dict[str, MetricSpec] = {
    "revenue": MetricSpec(
        tags=[
            "Revenues",
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "SalesRevenueNet",
            "RevenueFromContractWithCustomerIncludingAssessedTax",
        ]
    ),
    "cost_of_revenue": MetricSpec(tags=["CostOfRevenue", "CostOfGoodsAndServicesSold"]),
    "gross_profit": MetricSpec(tags=["GrossProfit"]),
    "operating_income": MetricSpec(tags=["OperatingIncomeLoss"]),
    "net_income": MetricSpec(tags=["NetIncomeLoss", "ProfitLoss"]),
    "eps_diluted": MetricSpec(tags=["EarningsPerShareDiluted"], unit="USD/shares"),
    "operating_cash_flow": MetricSpec(
        tags=[
            "NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
        ]
    ),
    "capex": MetricSpec(tags=["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"]),
    "total_assets": MetricSpec(tags=["Assets"], instant=True),
    "total_liabilities": MetricSpec(tags=["Liabilities"], instant=True),
    "stockholders_equity": MetricSpec(
        tags=["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
        instant=True,
    ),
    "cash": MetricSpec(tags=["CashAndCashEquivalentsAtCarryingValue"], instant=True),
}

RATIO_METRICS: dict[str, str] = {
    "revenue_growth": "%",
    "gross_margin": "%",
    "operating_margin": "%",
    "net_margin": "%",
    "free_cash_flow": "USD",
    "capex_pct_revenue": "%",
}

ALL_METRICS = [*BASE_METRICS, *RATIO_METRICS]


def unit_of(metric: str) -> str:
    return BASE_METRICS[metric].unit if metric in BASE_METRICS else RATIO_METRICS[metric]
