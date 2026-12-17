from .models import Filing, Filings, FilingsRequest
from .sec import SecClient, filing_url


def get_sec_filings(req: FilingsRequest, sec: SecClient) -> Filings:
    cik, name = sec.company(req.ticker)
    recent = sec.submissions(cik)["filings"]["recent"]
    forms = {f.upper() for f in req.forms}
    filings = [
        Filing(form=form, filing_date=filed, report_date=report or None, accession=acc, url=filing_url(cik, acc))
        for form, filed, report, acc in zip(
            recent["form"], recent["filingDate"], recent["reportDate"], recent["accessionNumber"], strict=True
        )
        if form.upper() in forms
    ]
    return Filings(ticker=req.ticker.upper(), cik=cik, name=name, filings=filings[: req.limit])
