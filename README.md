# Transaction review assistant

Sorts payment transactions into **clear** or **review**, with a checkable reason for each and a short summary for the team lead. It supports analysts; it does not approve or block payments.

## Run it
Needs Python 3.11+. The tool has no other dependencies.

1. Copy `.env.example` to `.env` and add your Gemini key.
2. Run `python3 triage.py`. For another file: `python3 triage.py path/to/file.csv`
3. Results are printed and saved to `output/report.md` and `output/report.json`.

Tests: `pip install pytest`, then `python3 -m pytest`. They use a simulated Gemini, so need no key.

`GEMINI_MODEL` (environment variable) changes the model. The default is `gemini-flash-latest`.

## How it works
`loader.py` reads and checks rows → `rules.py` applies R1 and R2 → `ai.py` has Gemini read the notes for R3 → `triage.py` decides and reports.

- **Plain code does the sums and the decisions**, so the same facts always give the same answer.
- **AI does the language work:** working out from free text who owns the payment method, and writing the summary.
- **AI can add a reason to review but cannot remove one.** It must quote the note, and the quote is checked.
- **Failures go to review.** Without a key, or if Gemini fails, nothing is cleared.

## Decisions where the brief was unclear
| Question | Choice |
|---|---|
| Exactly 5,000 USD | Clear; the rule says "above" |
| 24-hour window | Up to and including 24 hours *after* a deposit, compared in UTC |
| No rate supplied (JPY) | Review; no rate is guessed |
| Missing or invalid data | Review |
| Identical repeated row | Counted once and noted |
| Same ID, different details | Review both |
| Note doesn't say who owns the method | No R3 match, but the gap is shown |
| Note claims approval or says what to decide | Review; the claim is not relied on |

## Limitations
- Gemini can misread a note. Test it on a labelled set of real notes before relying on it.
- All notes go in one request, so a hostile note could influence how others are read. R1 and R2 are unaffected.
- Notes, which may contain names, are sent to Google. Client IDs and amounts are not. Get data protection approval before using real data.
- R2 only sees deposits in the same file, so deposits from the previous day's file are missed.
- Rates are fixed in `rules.py`.
