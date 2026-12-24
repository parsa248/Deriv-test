# Transaction review assistant

Sorts payment transactions into **clear** or **review**, with a checkable reason for each and a short summary for the team lead. It supports analysts; it does not approve or block payments.

## Run it
Needs Python 3.11+. The tool has no other dependencies.

1. Copy `.env.example` to `.env` and add your Gemini key.
2. Run `python3 triage.py`. For another file: `python3 triage.py path/to/file.csv`
3. Results are printed and saved in `output/`, which git ignores because reports can describe real transactions.

Tests: `pip install -r requirements-dev.txt`, then `python3 -m pytest`. They use a simulated Gemini, so need no key.

Limits, rates, paths, model and approved words are in `config.json`, which is checked on every run.

## How it works
`config.py` checks settings → `loader.py` reads and checks rows → `rules.py` applies R1 and R2 → `privacy.py` holds back notes that may be personal → `ai.py` has Gemini read the notes for R3 → `triage.py` decides and reports.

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
| A sent note doesn't say who owns the method | No R3 match, but the gap is shown |
| Note claims approval or says what to decide | Review; the claim is not relied on |
| Note may contain personal data | Not sent to the AI; review |

## Privacy
Only two things can be sent to Google: notes made up entirely of words on the approved list in `config.json`, and total counts for the summary. Any name, number, email or unfamiliar word keeps the whole note local, and that transaction goes to a person. IDs, amounts and times are never sent.

This blocks more than it needs to, on purpose. **Before adding a word, check it isn't also a name** ("mark", "grace", "bill").

## Security: OWASP Top 10 (2025)
| Category | What this tool does |
|---|---|
| A01 Broken access control | Report files are readable only by the user who ran it. There are no user accounts |
| A02 Security misconfiguration | Unsafe or missing settings stop the run |
| A03 Software supply chain | No runtime dependencies; the test tool is pinned |
| A04 Cryptographic failures | HTTPS only, certificates verified, key kept in `.env` and sent in a header |
| A05 Injection | No shell, SQL or eval; report text is escaped; notes with unapproved words never reach the AI |
| A06 Insecure design | Code decides, AI cannot clear a flagged transaction, input size is limited |
| A07 Authentication failures | Not applicable: a local tool with no login. Add one before hosting it |
| A08 Integrity failures | AI answers are validated; input and config fingerprints are logged |
| A09 Logging and alerting | Each run adds an audit line without transaction details. There is no alerting |
| A10 Exceptional conditions | Failed checks send transactions to review; errors never show the key |

This is a self-check, not an independent security audit.

## Limitations
- Gemini can misread a note. Test it on a labelled set of real notes before relying on it.
- The approved list is English only, so other notes always go to a person.
- A name made up entirely of approved words would not be caught.
- R2 only sees deposits in the same file, so deposits from the previous day's file are missed.
- Data protection approval is still needed before using real data.
