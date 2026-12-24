"""Step 2: R1, R2 and data checks in plain code. No AI here."""
from dataclasses import dataclass
from datetime import timedelta


@dataclass
class Finding:
    code: str  # R1, R2, R3, DATA, PRIVACY or AI
    reason: str


def _large(t, cfg):
    base, limit = cfg.base_currency, f"{cfg.limit:,} {cfg.base_currency} limit"
    if t.type != "withdrawal" or t.amount is None:
        return []
    rate = cfg.rates.get(t.currency)
    if rate is None:
        return [Finding("DATA", f"No exchange rate supplied for {t.currency or 'blank currency'}, "
                                f"so {t.amount:,} cannot be checked against the {limit}")]
    value = t.amount * rate
    if value <= cfg.limit:
        return []
    sum_text = f"{t.amount:,} {base}" if t.currency == base else (
        f"{t.amount:,} {t.currency} x {rate} = {value:,.2f} {base}")
    return [Finding("R1", f"Withdrawal of {sum_text} is above the {limit}")]


def _soon_after_deposit(t, everyone, cfg):
    if t.type != "withdrawal" or t.when is None or not t.client_id:
        return []
    found = []
    for d in everyone:
        if d.type != "deposit" or d.client_id != t.client_id:
            continue
        if d.when is None:
            found.append(Finding("DATA", f"Deposit {d.txn_id} by the same client has no usable time, "
                                         "so the time rule cannot be checked"))
        elif timedelta(0) <= t.when - d.when <= cfg.window:
            minutes = int((t.when - d.when).total_seconds() // 60)
            found.append(Finding("R2", f"Withdrawn {minutes // 60}h {minutes % 60:02d}m after deposit {d.txn_id} "
                                       f"({d.when:%Y-%m-%d %H:%M} to {t.when:%Y-%m-%d %H:%M} UTC)"))
    return found


def check(t, everyone, cfg):
    data = [Finding("DATA", p[0].upper() + p[1:]) for p in t.problems]
    return data + _large(t, cfg) + _soon_after_deposit(t, everyone, cfg)
