"""Step 1: read the CSV. Bad data is recorded as a problem, never guessed."""
import csv
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

COLUMNS = ["txn_id", "client_id", "type", "amount", "currency", "timestamp", "note"]


@dataclass
class Txn:
    txn_id: str
    client_id: str
    type: str
    amount: Decimal | None
    currency: str
    when: datetime | None
    note: str
    rows: list[int]
    problems: list[str] = field(default_factory=list)


def _amount(text, cfg):
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    return value if value.is_finite() and cfg.min_amount <= value <= cfg.max_amount else None


def _when(text):
    try:
        value = datetime.fromisoformat(text)
        return value.astimezone(timezone.utc) if value.tzinfo else None
    except (ValueError, OverflowError):
        return None


def _parse(raw, line, cfg):
    problems = []
    extra = raw.get(None) or []
    if extra or any(raw[c] is None for c in COLUMNS):
        problems.append("row has the wrong number of columns")
    v = {c: (raw[c] or "").strip() for c in COLUMNS}
    if extra:
        v["note"] = ",".join([v["note"], *extra])
    amount, when = _amount(v["amount"], cfg), _when(v["timestamp"])
    if not v["txn_id"]:
        problems.append("transaction ID is missing")
    if not v["client_id"]:
        problems.append("client ID is missing")
    if v["type"].lower() not in ("deposit", "withdrawal"):
        problems.append("type is not deposit or withdrawal")
    if amount is None:
        problems.append("amount is missing or invalid")
    if when is None:
        problems.append("timestamp is missing, invalid or has no time zone")
    return Txn(v["txn_id"], v["client_id"], v["type"].lower(), amount,
               v["currency"].upper(), when, v["note"], [line], problems)


def load(path, cfg):
    if Path(path).stat().st_size > cfg.max_bytes:
        raise ValueError("file is larger than the configured limit")
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"CSV header must be: {','.join(COLUMNS)}")
        parsed = []
        for raw in reader:
            if len(parsed) == cfg.max_rows:
                raise ValueError("file has more rows than the configured limit")
            parsed.append(_parse(raw, reader.line_num, cfg))

    def content(t):
        return (t.txn_id, t.client_id, t.type, t.amount, t.currency, t.when, t.note)

    unique = {}
    for t in parsed:
        if content(t) in unique:
            unique[content(t)].rows += t.rows
        else:
            unique[content(t)] = t
    result = list(unique.values())
    ids = Counter(t.txn_id for t in result)
    for t in result:
        if t.txn_id and ids[t.txn_id] > 1:
            t.problems.insert(0, "same transaction ID appears with different details")
    return result
