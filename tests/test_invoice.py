"""Checkout tax fixture in examples/live_fixture/invoice.py."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples" / "live_fixture"))

from invoice import total  # noqa: E402


def test_home_state_exempt() -> None:
    assert total(100, reseller=True, home_state="CA", ship_state="CA") == 100
    assert total(100, reseller=True, home_state="NY", ship_state="CA") == 108.0