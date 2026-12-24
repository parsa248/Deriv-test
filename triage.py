"""Step 4: combine the rules and AI readings into decisions and a report.

Usage: python3 triage.py [data/transactions.csv] [--out output]
"""
import argparse
import csv
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

from ai import AIError, gemini, load_key, read_notes, to_findings
from loader import load
from rules import Finding, check

PLAIN = {"R1": "large withdrawal", "R2": "withdrawal soon after a deposit",
         "R3": "payment method may belong to someone else",
         "DATA": "missing or uncheckable information", "AI": "note needs a human to read it"}

SUMMARY_PROMPT = """Write a summary for a non-technical payments team lead, in at most 80 words of plain prose.
Use only the facts supplied. Start with how many of the total transactions need review, as digits.
Then give the main reasons. A transaction can have several reasons, so do not add the reason counts together.
Do not say anyone has done something wrong, and do not add advice or use markdown."""


def _result(t, reading, ai_ok, everyone):
    found = check(t, everyone)
    found += to_findings(reading) if ai_ok else [
        Finding("AI", "AI note check unavailable, so payment ownership is unchecked")]
    reasons = [f.reason for f in found]
    codes = list(dict.fromkeys(f.code for f in found))
    if not found:
        codes, reasons = ["R4"], ["No review rule applies"]
    if ai_ok and reading and reading.owner == "not_stated":
        reasons.append("Info: the note does not say who owns the payment method")
    if len(t.rows) > 1:
        reasons.append(f"Info: identical row repeated in the file (lines {', '.join(map(str, t.rows))}); counted once")
    return {"txn_id": t.txn_id, "decision": "review" if found else "clear", "codes": codes, "reasons": reasons}


def _facts(results):
    review = [r for r in results if r["decision"] == "review"]
    reasons = Counter(PLAIN[c] for r in review for c in r["codes"])
    return {"total": len(results), "need_review": len(review),
            "clear": len(results) - len(review), "reasons": dict(reasons.most_common())}


def _plain_summary(f):
    text = f"{f['need_review']} of {f['total']} transactions need review and {f['clear']} are clear."
    if f["reasons"]:
        text += " Reasons (some transactions have more than one): " + "; ".join(
            f"{name} ({n})" for name, n in f["reasons"].items()) + "."
    return text


def _summary(facts, ask):
    """Use the AI's wording only if it opens with the right totals and has no unknown figures."""
    text = ask(SUMMARY_PROMPT, json.dumps(facts), None).strip()
    numbers = [int(n) for n in re.findall(r"\d+", text)]
    allowed = {facts["total"], facts["need_review"], facts["clear"], *facts["reasons"].values()}
    if numbers[:2] == [facts["need_review"], facts["total"]] and set(numbers) <= allowed:
        return text
    raise AIError("AI summary failed the figure check")


def run(path, ask):
    txns = load(path)
    readings, status = [None] * len(txns), "ok"
    if ask is None:
        status = "no API key found"
    elif txns:
        try:
            readings = read_notes([t.note for t in txns], ask)
        except AIError as e:
            status = str(e)
    notes_ok = status == "ok"
    results = [_result(t, r, notes_ok, txns) for t, r in zip(txns, readings)]
    facts = _facts(results)
    summary = _plain_summary(facts)
    if notes_ok and txns:
        try:
            summary = _summary(facts, ask)
        except AIError as e:
            status = f"notes ok; standard summary used ({e})"
    return {"summary": summary, "ai_status": status, "results": results}


def _cell(text):
    return html.escape(re.sub(r"\s+", " ", text), quote=False).replace("|", "\\|")


def markdown(report):
    lines = ["# Transaction review", "", html.escape(report["summary"], quote=False), "",
             f"AI status: {_cell(report['ai_status'])}", "",
             "| Transaction | Decision | Rule | Reason |", "|---|---|---|---|"]
    for r in report["results"]:
        lines.append(f"| {_cell(r['txn_id'])} | {r['decision'].upper()} | {', '.join(r['codes'])} | "
                     f"{_cell('. '.join(r['reasons']))} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Sort transactions into clear or review.")
    parser.add_argument("csv", nargs="?", default="data/transactions.csv")
    parser.add_argument("--out", default="output")
    args = parser.parse_args()
    key = load_key()
    try:
        report = run(args.csv, gemini(key) if key else None)
    except (OSError, ValueError, csv.Error) as e:
        sys.exit(f"Could not read {args.csv}: {e}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "report.md").write_text(markdown(report), encoding="utf-8")
    print(markdown(report))


if __name__ == "__main__":
    main()
