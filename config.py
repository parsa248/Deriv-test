"""Load config.json and refuse unsafe or missing settings."""
import json
import re
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Config:
    base_currency: str
    limit: Decimal
    window: timedelta
    rates: dict
    csv: str
    max_bytes: int
    max_rows: int
    min_amount: Decimal
    max_amount: Decimal
    output_dir: str
    audit_log: str
    base_url: str
    model: str
    timeout: int
    attempts: int
    summary_max_words: int
    safe_words: frozenset


def _need(ok, name):
    if not ok:
        raise ValueError(f"config setting '{name}' is missing or not allowed")


def _decimal(value, name):
    try:
        number = Decimal(value) if isinstance(value, str) else None
    except InvalidOperation:
        number = None
    _need(number is not None and number.is_finite() and number > 0, name)
    return number


def _whole(value, name):
    _need(type(value) is int and value > 0, name)
    return value


def _text(value, name):
    _need(isinstance(value, str) and value, name)
    return value


def load_config(path):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    try:
        rules, inp, out, ai = raw["rules"], raw["input"], raw["output"], raw["ai"]
        base, words = _text(rules["base_currency"], "base_currency"), raw["privacy"]["safe_words"]
        rates = {k: _decimal(v, f"rates.{k}") for k, v in rules["rates"].items()}
        _need(rates.get(base) == 1, "rates (base currency must be 1)")
        url = urlsplit(_text(ai["base_url"], "base_url"))
        _need(url.scheme == "https" and url.hostname and "@" not in url.netloc and not url.query, "base_url")
        _need(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", _text(ai["model"], "model")), "model")
        _need(isinstance(words, list) and all(isinstance(w, str) and re.fullmatch(r"[a-z'-]+", w) for w in words),
              "safe_words")
        log = _text(out["audit_log"], "audit_log")
        _need(Path(log).name == log, "audit_log")
        return Config(
            base, _decimal(rules["limit"], "limit"),
            timedelta(hours=_whole(rules["window_hours"], "window_hours")), rates,
            _text(inp["csv"], "csv"), _whole(inp["max_bytes"], "max_bytes"), _whole(inp["max_rows"], "max_rows"),
            _decimal(inp["min_amount"], "min_amount"), _decimal(inp["max_amount"], "max_amount"),
            _text(out["dir"], "dir"), log, ai["base_url"].rstrip("/"), ai["model"],
            _whole(ai["timeout_seconds"], "timeout_seconds"), _whole(ai["attempts"], "attempts"),
            _whole(ai["summary_max_words"], "summary_max_words"), frozenset(words))
    except (KeyError, TypeError, AttributeError, OverflowError) as e:
        raise ValueError(f"config is incomplete or malformed: {e}") from None
