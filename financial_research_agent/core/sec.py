import json
from pathlib import Path
from typing import Any

import httpx

from .models import DataError

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"


def filing_url(cik: str, accession: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{accession}-index.htm"


def concept_url(cik: str, tag: str) -> str:
    return f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{tag}.json"


class SecClient:
    """sec edgar client with a disk cache, offline mode reads only from cache"""

    def __init__(self, user_agent: str, cache_dir: Path, offline: bool = False):
        self.user_agent = user_agent
        self.cache_dir = Path(cache_dir)
        self.offline = offline

    def _get(self, url: str, name: str) -> Any:
        path = self.cache_dir / f"{name}.json"
        if path.exists():
            return json.loads(path.read_text())
        if self.offline:
            raise DataError(f"no cached SEC data for {name}")
        if not self.user_agent:
            raise DataError("SEC_USER_AGENT is not set, SEC requires a descriptive User-Agent")
        try:
            resp = httpx.get(url, headers={"User-Agent": self.user_agent}, timeout=30, follow_redirects=True)
        except httpx.HTTPError as e:
            raise DataError(f"could not reach SEC EDGAR: {e}") from e
        if resp.status_code == 404:
            raise DataError(f"SEC has no data at {url}")
        if resp.status_code != 200:
            raise DataError(f"SEC EDGAR returned HTTP {resp.status_code} for {url}")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(resp.text)
        return resp.json()

    def company(self, ticker: str) -> tuple[str, str]:
        """ticker to (cik, company name)"""
        wanted = ticker.strip().upper().replace(".", "-")
        for row in self._get(TICKERS_URL, "company_tickers").values():
            if row["ticker"] == wanted:
                return f"{row['cik_str']:010d}", row["title"]
        raise DataError(f"unknown ticker '{ticker}', no SEC registrant found")

    def companyfacts(self, cik: str) -> Any:
        return self._get(FACTS_URL.format(cik=cik), f"companyfacts_{cik}")

    def submissions(self, cik: str) -> Any:
        return self._get(SUBMISSIONS_URL.format(cik=cik), f"submissions_{cik}")
