"""Step 4: combine the rules and AI readings into decisions and a report.

Usage: python3 triage.py [file.csv] [--out folder] [--config config.json]
"""
import argparse
import csv
import hashlib
import html
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from ai import AIError, gemini, load_key, read_notes, to_findings
from config import load_config
from loader import load
from privacy import safe_to_send
from rules import Finding, check

CONFIG_PATH = Path(__file__).parent / "config.json"

PLAIN = {"R1": "large withdrawal", "R2": "withdrawal soon after a deposit",
         "R3": "payment method may belong to someone else",
         "DATA": "missing or uncheckable information", "PRIVACY": "note may contain personal data, so a person must read it",
         "AI": "note needs a human to read it"}

SUMMARY_PROMPT = """Write a summary for a non-technical payments team lead, in at most {words} words of plain prose.
Use only the facts supplied. Start with how many of the total transactions need review, as digits.
Then give the main reasons. A transaction can have several reasons, so do not add the reason counts together.
Do not say anyone has done something wrong, and do not add advice or use markdown."""


def _note_findings(reading, sendable, ai_ok):
    if not sendable:
        return [Finding("PRIVACY", "Note may contain personal data, so it was not sent to the AI; "
                                   "a person must check who owns the payment method")]
    if not ai_ok:
        return [Finding("AI", "AI note check unavailable, so payment ownership is unchecked")]
    return to_findings(reading)


def _result(t, reading, sendable, ai_ok, everyone, cfg):
    found = check(t, everyone, cfg) + _note_findings(reading, sendable, ai_ok)
    reasons = [f.reason for f in found]
    codes = list(dict.fromkeys(f.code for f in found))
    if not found:
        codes, reasons = ["R4"], ["No review rule applies"]
    if reading and reading.owner == "not_stated":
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


def _summary(facts, ask, cfg):
    """Use the AI's wording only if it opens with the right totals and has no unknown figures."""
    text = ask(SUMMARY_PROMPT.format(words=cfg.summary_max_words), json.dumps(facts), None).strip()
    numbers = [int(n) for n in re.findall(r"\d+", text)]
    allowed = {facts["total"], facts["need_review"], facts["clear"], *facts["reasons"].values()}
    if numbers[:2] == [facts["need_review"], facts["total"]] and set(numbers) <= allowed:
        return text
    raise AIError("AI summary failed the figure check")


def run(path, ask, cfg):
    txns = load(path, cfg)
    sendable = [safe_to_send(t.note, cfg) for t in txns]
    to_send = [i for i, ok in enumerate(sendable) if ok]
    readings, status = [None] * len(txns), "ok"
    if ask is None:
        status = "no API key found"
    elif to_send:
        try:
            for i, reading in zip(to_send, read_notes([txns[i].note for i in to_send], ask)):
                readings[i] = reading
        except AIError as e:
            status = str(e)
    notes_ok = status == "ok"
    results = [_result(t, r, s, notes_ok, txns, cfg) for t, r, s in zip(txns, readings, sendable)]
    facts = _facts(results)
    summary = _plain_summary(facts)
    if notes_ok and txns:
        try:
            summary = _summary(facts, ask, cfg)
        except AIError as e:
            status = f"notes ok; standard summary used ({e})"
    return {"summary": summary, "ai_status": status, "notes_withheld": len(txns) - len(to_send),
            "results": results}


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


def _write(path, text, append=False):
    flags = os.O_WRONLY | os.O_CREAT | (os.O_APPEND if append else os.O_TRUNC)
    with open(os.open(path, flags, 0o600), "w", encoding="utf-8") as f:
        f.write(text)


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(report, csv_path, config_path, out, cfg):
    """Write the reports, plus an audit line with counts and file fingerprints but no transaction details."""
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    _write(out / "report.json", json.dumps(report, indent=2, ensure_ascii=False))
    _write(out / "report.md", markdown(report))
    entry = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "input_sha256": _sha256(csv_path), "config_sha256": _sha256(config_path), "model": cfg.model,
             "ai_status": report["ai_status"], "notes_withheld": report["notes_withheld"],
             "transactions": len(report["results"]),
             "review": sum(r["decision"] == "review" for r in report["results"])}
    _write(out / cfg.audit_log, json.dumps(entry) + "\n", append=True)


def main():
    parser = argparse.ArgumentParser(description="Sort transactions into clear or review.")
    parser.add_argument("csv", nargs="?")
    parser.add_argument("--out")
    parser.add_argument("--config", default=CONFIG_PATH)
    args = parser.parse_args()
    try:
        cfg = load_config(args.config)
    except (OSError, ValueError) as e:
        sys.exit(f"Could not read config: {e}")
    path = args.csv or cfg.csv
    try:
        key = load_key()
        report = run(path, gemini(key, cfg) if key else None, cfg)
        save(report, path, args.config, Path(args.out or cfg.output_dir), cfg)
    except (OSError, ValueError, csv.Error) as e:
        sys.exit(f"Could not read or write files for {path}: {e}")
    print(markdown(report))


if __name__ == "__main__":
    main()
