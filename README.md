# Patent & Trade Secret Litigation → LinkedIn Contact Matcher

Daily local tool that pulls newly filed U.S. patent and trade secret
litigation from CourtListener/RECAP, matches defendant companies against
your LinkedIn connections export, drafts (but never sends) outreach emails
for high-confidence matches, and emails you a daily summary.

This is a business-development tool: it surfaces facts (a case was filed,
a company name matches one of your contacts' employers, a factual recap of
the allegation) — it does not draw legal conclusions and does not send
anything to the matched contacts or defendants on its own.

## Sample run included in this repo

This project was built in a sandboxed environment whose network policy
blocks outbound requests to `courtlistener.com`. So the `sample_run/`
directory in this repo was generated with `--mock` — synthetic fixture
data shaped like real CourtListener v4 responses (see `sample_data/`), not
real litigation. It exists so you can sanity-check the report format, the
draft email wording, and the summary email layout before you ever touch
real data. **Before turning on the daily cron job, run a real pass**
(instructions below) from a machine that can reach CourtListener, with
your own API key.

## 1. Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## 2. CourtListener API key

1. Go to https://www.courtlistener.com/ and sign up (free).
2. Profile → API → copy your API token.
3. Put it in `.env` as `COURTLISTENER_API_KEY=...`. Never hardcode it.
4. **Before building anything on top of the API, run:**

   ```bash
   python test_api.py
   ```

   This makes a `/search/?type=r&filed_after=...` call, then chains a
   `/dockets/{id}/` lookup and a `/parties/?docket={id}` lookup off the
   first result, and prints the raw JSON plus the available field names.
   CourtListener's docs aren't always exactly right — read the output and,
   if any field name this project assumes (`docket_id`, `case_name`,
   `court_id`, `date_filed`, `cause`, `nature_of_suit`, `absolute_url`,
   `party_types[].name`, `recap_documents[].filepath_local`, etc.) doesn't
   match, fix `fetch_filings.py` / `extract_defendants.py` accordingly.

   All of the above field names, plus `extract_defendants.py`'s
   `RECAP_STORAGE_BASE_URL` (`https://storage.courtlistener.com/` +
   `filepath_local`), have been confirmed against a live run — a real
   complaint PDF was fetched and verified byte-for-byte (`file_size`
   matched, PDF parsed correctly). One live-only bug this surfaced and
   fixed: `/docket-entries/?order_by=date_filed` does **not** reliably
   return entry #1 (the complaint) first — many entries share the same
   `date_filed`, so the tie-break order can put a later entry (e.g.
   "Summons Issued") ahead of it. `get_complaint_link` now explicitly picks
   the entry with the lowest `entry_number` instead of trusting API order.

## 3. LinkedIn connections export

1. LinkedIn → Settings & Privacy → Data Privacy → **Get a copy of your data**
   → select Connections → request the export (arrives by email, can take a
   few minutes to a day).
2. Save the resulting CSV as `data/Connections.csv`.
3. This file is **not** committed to git (it's in `.gitignore` — it's your
   connections' personal data) and is never scraped or fetched
   automatically. You refresh it manually whenever you want fresher data.
4. Real export format, confirmed from an actual export: the first 3 rows
   are a `Notes:` line, a privacy disclaimer paragraph, and a blank line —
   `match_contacts.py` skips these with `skiprows=3`. The real header row
   is `First Name, Last Name, URL, Email Address, Company, Position,
   Connected On`. `Email Address` is blank for most rows (LinkedIn only
   includes it when a connection opted in) — matching relies on `Company`,
   not email. `data/Connections.sample.csv` in this repo shows the exact
   shape with synthetic data.

## 4. Your contact info (email signature)

Edit `config.py` — it's a small dict of your name/title/firm/phone/email
that gets appended to every draft outreach email. Not a secret, just plain
Python you edit directly.

## 5. SMTP (you chose Office 365 / Outlook)

Add to `.env`:

```
SMTP_HOST=smtp.office365.com
SMTP_PORT=587
SMTP_USER=you@yourfirm.com
SMTP_PASSWORD=your_password_or_app_password
```

Some O365 tenants require an app password or a registered app with modern
auth rather than your normal account password, depending on your admin's
Conditional Access / MFA policy — if plain `SMTP_PASSWORD` login is
rejected, ask your firm's IT/security team what's allowed for SMTP AUTH on
your tenant. `.env` is gitignored — credentials are never committed.

## 6. Run it

```bash
python main.py
```

Useful flags:

- `--since-days N` — how far back to search (default 14; overlapping
  windows are fine since `data/seen_dockets.json` dedupes what's actually
  reported). Use `--since-days 7` for a one-week sample pass.
- `--mock` — use the offline fixture data in `sample_data/` instead of the
  live API (no network, no API key needed). Useful for testing the
  pipeline itself, not for real BD data.
- `--connections-csv PATH` — override the connections CSV path (defaults
  to `data/Connections.csv`).
- `--out-base DIR` — write `reports/`, `drafts/`, and `logs/` under `DIR`
  instead of the repo root. `sample_run/` was generated with
  `--out-base sample_run`. Note: for a real (non-`--mock`) run this does
  **not** move `data/seen_dockets.json` — see `--state-path` below.
- `--state-path PATH` — override where the seen-dockets state file is
  read/written. Defaults to `data/seen_dockets.json` for a real run (or
  `<out-base>/seen_dockets.json` for `--mock`). Use this for a live test
  pass against the real API so it doesn't mark real dockets "seen" in your
  actual state file before you're ready.
- `--preview-summary` — write the composed summary email to a `.txt` file
  instead of actually sending it. Useful the first few times you run this
  for real, before you're confident in the output.

A real first pass, once you have your API key and are on a machine with
network access — the `--state-path` here keeps it from touching your real
`data/seen_dockets.json` on this trial run:

```bash
python main.py --since-days 7 --preview-summary --state-path /tmp/seen_dockets.trial.json
```

Check `reports/<date>_matches.csv`, the files under `drafts/`, and
`summary_email_preview.txt`. Once you're happy with the output, drop
`--state-path` and `--preview-summary` so real runs use
`data/seen_dockets.json` and actually send the summary email.

## 7. Scheduling

This tool does not run its own scheduler — use cron (Linux/macOS) or
`launchd` (macOS).

**Cron** — run daily at 7:00 AM local time:

```
0 7 * * * cd /path/to/ClientSearch && /path/to/ClientSearch/.venv/bin/python main.py >> logs/cron.log 2>&1
```

**launchd** (macOS alternative) — create
`~/Library/LaunchAgents/com.yourname.litigation-matcher.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.yourname.litigation-matcher</string>
    <key>ProgramArguments</key>
    <array>
        <string>/path/to/ClientSearch/.venv/bin/python</string>
        <string>/path/to/ClientSearch/main.py</string>
    </array>
    <key>WorkingDirectory</key>
    <string>/path/to/ClientSearch</string>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>7</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>/path/to/ClientSearch/logs/launchd.log</string>
    <key>StandardErrorPath</key>
    <string>/path/to/ClientSearch/logs/launchd.log</string>
</dict>
</plist>
```

Then `launchctl load ~/Library/LaunchAgents/com.yourname.litigation-matcher.plist`.

## 8. Testing the recipient guardrail

```bash
python test_summary_recipients.py
```

Asserts that both the daily-summary send path and the failure-email send
path pass exactly `["bnolan1060@aol.com", "bnolan@mayerbrown.com"]` to the
mail-send function — nothing else, no CC/BCC, nothing pulled from case or
contact data. Run this after any change to `send_summary.py` or
`mailer.py` to catch an accidental widening of the recipient list.

## Known limitations

- **Federal filings only.** CourtListener/RECAP only covers federal court
  dockets. Many trade secret cases (and some patent-adjacent disputes) are
  filed in state court and will never appear here. This tool cannot see
  those.
- **Case discovery is filtered by exact Nature-of-Suit (NOS) code, not a
  keyword heuristic.** This was originally built as a full-text keyword
  search ("trade secret" / DTSA / the 18 U.S.C. § 1836 citation) because no
  clean NOS code was assumed to exist for trade secret cases. Live testing
  against the real API disproved that: the federal JS-44 civil cover sheet
  has had an official NOS code for DTSA trade secret claims since 2016, and
  CourtListener's `/search/` endpoint accepts `nature_of_suit` as a direct
  filter. `fetch_filings.py` now queries exactly three codes — `830`
  (Patent), `835` (Patent – ANDA), `880` (Defend Trade Secrets Act of
  2016) — instead of full-text search. This is precise, not a heuristic:
  it matches the docket's own official NOS classification, so there's no
  keyword false-positive/negative risk on the discovery side anymore. (The
  remaining risk is upstream: a case is only found here if the filer coded
  the NOS field correctly on PACER, which is generally reliable but not
  guaranteed.) This also cut the number of candidate filings — and
  therefore the number of downstream per-docket detail calls — by roughly
  10x in live testing (from ~20/day to ~2/day in one comparison), which in
  turn made CourtListener's rate limit essentially a non-issue in the same
  testing (a run that previously took minutes of backoff waiting completed
  in a few seconds with zero 429s). `courtlistener_client.py` still retries
  on 429 with backoff (honoring `Retry-After`) as a safety net for a heavy
  filing day, but it's no longer the common case.
- **Fuzzy matching is approximate.** `rapidfuzz` scores are not proof of
  identity — a >90 score can still be a coincidental near-match (e.g. two
  unrelated companies with similar names), and a real match can score
  below 70 if the defendant's name in the docket differs a lot from what's
  in your connections' `Company` field (abbreviations, "Inc." vs no
  suffix, DBAs, subsidiaries, etc.). Review medium-confidence matches (70–90)
  manually — that's why they're flagged separately instead of auto-drafted.
- **Complaint links aren't always the complaint.** Not every filing is in
  RECAP's PDF archive — PACER access is inconsistent. When the actual
  complaint PDF isn't available, the report and the link label fall back
  to the docket page (`"docket page"` vs `"complaint PDF"` — check the
  label, not just the URL, before assuming you're looking at the filing
  itself). You'll need PACER access to pull the PDF yourself in that case.
- **Individual/pro se defendant filtering is a heuristic**, not a real
  entity classifier — see `_looks_like_individual` in
  `extract_defendants.py`. It can misclassify unusual company names as
  people or vice versa.
- **Bar-rule solicitation risk — not solved in code, this is on you.**
  If you're using this to solicit attorney engagement, many state bar
  rules restrict direct solicitation of parties in active litigation
  (anti-"ambulance chasing" rules vary by state and can apply to written
  or email solicitation, not just in-person contact). This tool does not
  check bar rules and has no way to. Confirm with your own bar's rules —
  and, if relevant, your firm's conflicts/business-development policies —
  before sending any draft this tool produces.
- **One failure mode is silent by design:** if the SMTP send itself fails
  (bad credentials, network block, etc.), the tool literally cannot email
  you about its own inability to email. In that case it logs locally to
  `logs/` and exits non-zero, but sends nothing. Check cron/launchd logs
  occasionally so a broken SMTP config doesn't go unnoticed.

## What this tool will never do

- Scrape or log into LinkedIn — `data/Connections.csv` is a static file
  you refresh manually.
- Auto-send outreach emails to matched contacts or defendant companies —
  those only ever get written as `.txt` drafts under `drafts/` for your
  review.
- Send any notification anywhere except the two hardcoded addresses in
  `mailer.SUMMARY_RECIPIENTS` — no CC/BCC, no Slack/SMS, nothing derived
  from case or contact data.
- State a legal conclusion in a draft ("you will win/lose", "this is a
  strong/weak case") — draft bodies are a factual recap only, pulled from
  docket fields.

## Project layout

```
courtlistener_client.py   Authenticated CourtListener v4 client
test_api.py                Live API sanity check — run this first
fetch_filings.py           /search/?type=r filtered by NOS code (830/835/880)
extract_defendants.py      /parties/ + /docket-entries/ -> defendants + complaint link
match_contacts.py          rapidfuzz matching against data/Connections.csv
draft_email.py             Draft-only .txt outreach emails
state.py                   data/seen_dockets.json — dedup across daily runs
generate_report.py         reports/YYYY-MM-DD_matches.csv
mailer.py                  SMTP send + the hardcoded SUMMARY_RECIPIENTS
send_summary.py            Compose/send the daily summary and failure emails
main.py                    Orchestrates the whole pipeline; run via cron
mock_client.py             Fixture-backed client for --mock offline runs
sample_data/               Fixture JSON used by --mock
sample_run/                Committed output of a --mock sample run
config.py                  Your signature block for draft emails
test_summary_recipients.py Guardrail test for the recipient list
```
