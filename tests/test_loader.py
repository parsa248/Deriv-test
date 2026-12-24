from datetime import datetime, timezone
from decimal import Decimal
import pytest
from pathlib import Path
from config import load_config
from loader import load as _load

CFG = load_config(Path(__file__).parent.parent / "config.json")

def load(path):
    return _load(path, CFG)

HEAD = "txn_id,client_id,type,amount,currency,timestamp,note\n"

def one(tmp_path, *rows):
    p = tmp_path / "t.csv"
    p.write_text(HEAD + "\n".join(rows) + "\n", encoding="utf-8")
    return load(p)

def test_valid_row_and_timezone_normalised(tmp_path):
    t = one(tmp_path, "A,C,Deposit,300,usd,2026-12-21T23:30:00-05:00,x")[0]
    assert (t.type, t.currency, t.amount) == ("deposit", "USD", Decimal("300"))
    assert t.when == datetime(2026, 12, 22, 4, 30, tzinfo=timezone.utc)
    assert t.problems == []

@pytest.mark.parametrize("amount", ["", "abc", "NaN", "Infinity", "-5", "0"])
def test_bad_amount_is_a_problem_not_zero(tmp_path, amount):
    t = one(tmp_path, f"A,C,withdrawal,{amount},USD,2026-12-22T10:00:00Z,x")[0]
    assert t.amount is None and "amount" in t.problems[0]

@pytest.mark.parametrize("ts", ["", "yesterday", "2026-12-22T10:00:00"])
def test_bad_or_zoneless_timestamp(tmp_path, ts):
    t = one(tmp_path, f"A,C,deposit,5,USD,{ts},x")[0]
    assert t.when is None and t.problems

def test_unknown_type_and_missing_client(tmp_path):
    t = one(tmp_path, "A,,transfer,5,USD,2026-12-22T10:00:00Z,x")[0]
    assert len(t.problems) == 2

def test_identical_duplicate_collapses_but_is_recorded(tmp_path):
    r = "A,C,deposit,5,USD,2026-12-22T10:00:00Z,x"
    ts = one(tmp_path, r, r)
    assert len(ts) == 1 and ts[0].rows == [2, 3] and ts[0].problems == []

def test_conflicting_duplicate_keeps_both_with_problem(tmp_path):
    ts = one(tmp_path, "A,C,deposit,5,USD,2026-12-22T10:00:00Z,x",
             "A,C,deposit,6,USD,2026-12-22T10:00:00Z,x")
    assert len(ts) == 2 and all("different details" in t.problems[0] for t in ts)

def test_row_with_extra_or_missing_columns(tmp_path):
    ts = one(tmp_path, "A,C,deposit,5,USD,2026-12-22T10:00:00Z,paid by wife, thanks", "B,C,deposit")
    assert "columns" in ts[0].problems[0] and "thanks" in ts[0].note
    assert ts[1].problems

def test_missing_header_rejected(tmp_path):
    p = tmp_path / "t.csv"; p.write_text("a,b\n1,2\n")
    with pytest.raises(ValueError):
        load(p)

def test_size_limits(tmp_path):
    from dataclasses import replace
    r = "A,C,deposit,5,USD,2026-12-22T10:00:00Z,x"
    p = tmp_path / "t.csv"; p.write_text(HEAD + r + "\n" + r + "\n")
    for small in (replace(CFG, max_rows=1), replace(CFG, max_bytes=10)):
        with pytest.raises(ValueError):
            _load(p, small)
