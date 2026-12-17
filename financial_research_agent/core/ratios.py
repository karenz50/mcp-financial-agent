from .financials import get_company_financials
from .metrics import RATIO_METRICS
from .models import CompanyFinancials, FinancialsRequest, MetricValue, Ratios
from .sec import SecClient


def _pct(num: float | None, den: float | None) -> float | None:
    if num is None or not den:
        return None
    return round(num / den * 100, 2)


def ratios_from_financials(fin: CompanyFinancials) -> Ratios:
    """growth needs the prior year, so the first year in fin has no revenue_growth"""
    out = []
    for y in fin.fiscal_years:
        rev, prev = fin.get("revenue", y), fin.get("revenue", y - 1)
        ocf, capex = fin.get("operating_cash_flow", y), fin.get("capex", y)
        values = {
            "revenue_growth": _pct(rev - prev, prev) if rev is not None and prev is not None else None,
            "gross_margin": _pct(fin.get("gross_profit", y), rev),
            "operating_margin": _pct(fin.get("operating_income", y), rev),
            "net_margin": _pct(fin.get("net_income", y), rev),
            "free_cash_flow": ocf - capex if ocf is not None and capex is not None else None,
            "capex_pct_revenue": _pct(capex, rev),
        }
        out += [MetricValue(metric=m, fiscal_year=y, value=v, unit=RATIO_METRICS[m]) for m, v in values.items()]
    return Ratios(
        ticker=fin.ticker, fiscal_years=fin.fiscal_years, ratios=out, missing=fin.missing, sources=fin.sources
    )


def calculate_financial_ratios(req: FinancialsRequest, sec: SecClient) -> Ratios:
    fin = get_company_financials(req.model_copy(update={"years": req.years + 1}), sec)
    ratios = ratios_from_financials(fin)
    keep = fin.fiscal_years[1:]
    return ratios.model_copy(
        update={"fiscal_years": keep, "ratios": [r for r in ratios.ratios if r.fiscal_year in keep]}
    )
