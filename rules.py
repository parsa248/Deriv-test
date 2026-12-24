"""Step 2: R1, R2 and data checks in plain code. No AI here."""
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

LIMIT_USD = Decimal("5000")
WINDOW = timedelta(hours=24)
RATES = {"USD": Decimal("1"), "EUR": Decimal("1.10"), "GBP": Decimal("1.25")}


@dataclass
class Finding:
    code: str  # R1, R2, R3, DATA or AI
    reason: str


def _large(t):
    if t.type != "withdrawal" or t.amount is None:
        return []
    rate = RATES.get(t.currency)
    if rate is None:
        return [Finding("DATA", f"No exchange rate supplied for {t.currency or 'blank currency'}, "
                                f"so {t.amount:,} cannot be checked against the 5,000 USD limit")]
    usd = t.amount * rate
    if usd <= LIMIT_USD:
        return []
    sum_text = f"{t.amount:,} USD" if t.currency == "USD" else f"{t.amount:,} {t.currency} x {rate} = {usd:,.2f} USD"
    return [Finding("R1", f"Withdrawal of {sum_text} is above the 5,000 USD limit")]


def _soon_after_deposit(t, everyone):
    if t.type != "withdrawal" or t.when is None or not t.client_id:
        return []
    found = []
    for d in everyone:
        if d.type != "deposit" or d.client_id != t.client_id:
            continue
        if d.when is None:
            found.append(Finding("DATA", f"Deposit {d.txn_id} by the same client has no usable time, "
                                         "so the 24-hour rule cannot be checked"))
        elif timedelta(0) <= t.when - d.when <= WINDOW:
            minutes = int((t.when - d.when).total_seconds() // 60)
            found.append(Finding("R2", f"Withdrawn {minutes // 60}h {minutes % 60:02d}m after deposit {d.txn_id} "
                                       f"({d.when:%Y-%m-%d %H:%M} to {t.when:%Y-%m-%d %H:%M} UTC)"))
    return found


def check(t, everyone):
    data = [Finding("DATA", p[0].upper() + p[1:]) for p in t.problems]
    return data + _large(t) + _soon_after_deposit(t, everyone)
