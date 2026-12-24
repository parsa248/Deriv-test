from datetime import datetime, timedelta, timezone
from decimal import Decimal
import pytest
from loader import Txn
from pathlib import Path
from dataclasses import replace
from config import load_config
from rules import check as _check

CFG = load_config(Path(__file__).parent.parent / "config.json")

def check(t, everyone, cfg=CFG):
    return _check(t, everyone, cfg)

T0 = datetime(2026, 12, 21, 9, tzinfo=timezone.utc)

def txn(id="W", type="withdrawal", amount="100", cur="USD", when=T0, client="C", problems=()):
    return Txn(id, client, type, Decimal(amount) if amount else None, cur, when, "", [2], list(problems))

def codes(t, *others):
    return [f.code for f in check(t, [t, *others])]

@pytest.mark.parametrize("amount,cur,hit", [
    ("5000", "USD", False), ("5000.01", "USD", True),
    ("4000", "GBP", False), ("4000.01", "GBP", True),
    ("4600", "EUR", True), ("4545.45", "EUR", False)])
def test_r1_limit(amount, cur, hit):
    assert codes(txn(amount=amount, cur=cur)) == (["R1"] if hit else [])

def test_r1_ignores_deposits():
    assert codes(txn(type="deposit", amount="99999", cur="JPY")) == []

def test_missing_rate_is_not_guessed():
    assert codes(txn(amount="600000", cur="JPY")) == ["DATA"]

def test_r1_reason_shows_the_sum():
    assert "4,600 EUR x 1.10 = 5,060.00 USD" in check(txn(amount="4600", cur="EUR"), [])[0].reason

@pytest.mark.parametrize("delta,hit", [
    (timedelta(0), True), (timedelta(hours=24), True),
    (timedelta(hours=24, seconds=1), False), (timedelta(seconds=-1), False)])
def test_r2_window(delta, hit):
    d = txn("D", "deposit")
    assert codes(txn(when=T0 + delta), d) == (["R2"] if hit else [])

def test_r2_only_same_client():
    assert codes(txn(), txn("D", "deposit", client="OTHER")) == []

def test_r2_unreadable_deposit_time_cannot_be_ruled_out():
    assert codes(txn(), txn("D", "deposit", when=None)) == ["DATA"]

def test_data_problem_and_multiple_reasons_are_all_reported():
    t = txn(amount="6000", problems=["bad thing"])
    assert codes(t, txn("D", "deposit")) == ["DATA", "R1", "R2"]

def test_rules_and_reasons_follow_config():
    c = replace(CFG, limit=Decimal("50"), window=timedelta(hours=2))
    found = check(txn(when=T0 + timedelta(hours=3)), [txn("D", "deposit")], c)
    assert [f.code for f in found] == ["R1"] and "50 USD limit" in found[0].reason
