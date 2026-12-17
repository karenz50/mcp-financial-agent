from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class DataError(Exception):
    """raised for unknown tickers, bad metrics or unreachable data"""


class FinancialsRequest(BaseModel):
    ticker: str
    years: int = Field(3, ge=1, le=10)
    end_year: int | None = None


class FilingsRequest(BaseModel):
    ticker: str
    forms: list[str] = ["10-K", "10-Q"]
    limit: int = Field(10, ge=1, le=50)


class CompareRequest(BaseModel):
    tickers: list[str] = Field(min_length=1, max_length=10)
    metrics: list[str] = Field(min_length=1)
    years: int = Field(3, ge=1, le=10)
    end_year: int | None = None


class ChartRequest(BaseModel):
    tickers: list[str] = Field(min_length=1, max_length=10)
    metric: str
    years: int = Field(3, ge=1, le=10)
    end_year: int | None = None
    chart_type: Literal["line", "bar"] = "line"


class Source(BaseModel):
    title: str
    url: str


class Fact(BaseModel):
    metric: str
    fiscal_year: int
    value: float
    unit: str
    tag: str
    period_end: date
    form: str
    accession: str
    filed: date


class MetricValue(BaseModel):
    metric: str
    fiscal_year: int
    value: float | None
    unit: str


class CompanyFinancials(BaseModel):
    ticker: str
    cik: str
    name: str
    fiscal_years: list[int]
    latest_fiscal_year: int | None
    facts: list[Fact]
    missing: list[str] = []
    sources: list[Source] = []

    def get(self, metric: str, year: int) -> float | None:
        return next((f.value for f in self.facts if f.metric == metric and f.fiscal_year == year), None)


class Ratios(BaseModel):
    ticker: str
    fiscal_years: list[int]
    ratios: list[MetricValue]
    missing: list[str] = []
    sources: list[Source] = []


class Filing(BaseModel):
    form: str
    filing_date: date
    report_date: date | None
    accession: str
    url: str


class Filings(BaseModel):
    ticker: str
    cik: str
    name: str
    filings: list[Filing]


class ComparisonRow(BaseModel):
    ticker: str
    metric: str
    unit: str
    values: dict[int, float | None]


class Comparison(BaseModel):
    metrics: list[str]
    rows: list[ComparisonRow]
    missing: list[str] = []
    sources: list[Source] = []


class Series(BaseModel):
    name: str
    data: list[float | None]


class ChartData(BaseModel):
    title: str
    chart_type: Literal["line", "bar"]
    metric: str
    unit: str
    labels: list[str]
    series: list[Series]
