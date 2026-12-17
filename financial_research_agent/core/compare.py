from .financials import absent_note, future_note, get_company_financials, sources_for
from .metrics import ALL_METRICS, BASE_METRICS, unit_of
from .models import (
    ChartData,
    ChartRequest,
    CompareRequest,
    Comparison,
    ComparisonRow,
    DataError,
    FinancialsRequest,
    Series,
)
from .ratios import ratios_from_financials
from .sec import SecClient


def compare_companies(req: CompareRequest, sec: SecClient) -> Comparison:
    unknown = [m for m in req.metrics if m not in ALL_METRICS]
    if unknown:
        raise DataError(f"unknown metrics {unknown}, choose from {ALL_METRICS}")

    rows, missing, sources = [], [], []
    for ticker in req.tickers:
        try:
            fin = get_company_financials(
                FinancialsRequest(ticker=ticker, years=req.years + 1, end_year=req.end_year), sec
            )
        except DataError as e:
            missing.append(str(e))
            continue
        ratios = {(r.metric, r.fiscal_year): r.value for r in ratios_from_financials(fin).ratios}
        years = fin.fiscal_years[1:]
        latest = fin.latest_fiscal_year or 0
        if years and years[-1] > latest:
            missing.append(future_note(fin.ticker, latest, years[-1]))
        for m in req.metrics:
            values = {y: fin.get(m, y) if m in BASE_METRICS else ratios.get((m, y)) for y in years}
            rows.append(ComparisonRow(ticker=fin.ticker, metric=m, unit=unit_of(m), values=values))
            if absent := [y for y, v in values.items() if v is None and y <= latest]:
                missing.append(absent_note(fin.ticker, m, absent))
        sources += sources_for(fin.cik, fin.ticker, [f for f in fin.facts if f.fiscal_year in years])
    return Comparison(metrics=req.metrics, rows=rows, missing=missing, sources=sources)


def generate_chart_data(req: ChartRequest, sec: SecClient) -> ChartData:
    comp = compare_companies(
        CompareRequest(tickers=req.tickers, metrics=[req.metric], years=req.years, end_year=req.end_year), sec
    )
    years = sorted({y for row in comp.rows for y in row.values})
    return ChartData(
        title=f"{req.metric.replace('_', ' ')} by fiscal year",
        chart_type=req.chart_type,
        metric=req.metric,
        unit=unit_of(req.metric),
        labels=[f"FY{y}" for y in years],
        series=[Series(name=row.ticker, data=[row.values.get(y) for y in years]) for row in comp.rows],
    )
