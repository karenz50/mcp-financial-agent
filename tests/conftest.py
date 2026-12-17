from pathlib import Path

import pytest

from financial_research_agent.core import SecClient

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def sec() -> SecClient:
    return SecClient("", FIXTURES, offline=True)
