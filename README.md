# Benefits manager

A local personal tool for comparing cash-back rewards, capturing pasted offers,
tracking expiry, and receiving a weekly email digest. Cards contain **name and
issuer only**. Never enter payment credentials. No bank connection is used.

## Try the public demo

https://benefits.christinamarie.dev runs the benefits pages with made-up cards. It
is a static site: a browser copy of the calculator (`frontend/demo/engine.ts`)
answers every request, so it has no server, database, keys or AI calls, and
whatever a visitor types stays in their browser tab. The full app below is separate.

From `frontend`, `pnpm build:demo` builds it and `pnpm check:demo` compares its
answers with the Python app on random cases (needs the `.venv` below). Cloudflare
settings: root directory `frontend`, build command `pnpm run build:demo`, deploy
command `npx wrangler deploy --config demo/wrangler.jsonc`.

## Start the app

Requires Python 3.10+ and Node/pnpm for the Next.js frontend.

From this directory:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python server.py
```

In another terminal:

```sh
cd frontend
pnpm install --frozen-lockfile --ignore-scripts
NEXT_TELEMETRY_DISABLED=1 pnpm dev
```

Open `http://127.0.0.1:3001/benefits`. Both servers bind to loopback. The frontend
bridge expects the backend on port 8765. Use port **3001** for the new design;
port 8765 also serves the old lightweight interface. Both processes must run. This is a single-user local app, not a
public hosting deployment. Stop the terminal processes with Ctrl-C.

The normal database is `data/benefits.sqlite3`. Start the backend from this
directory so it uses the same database as the scheduled digest. For a separate
fictional preview, use `python3 server.py --demo --database /tmp/benefits-preview.sqlite3`.
The overview's demo button explicitly adds fictional cards and rules. Their
`.invalid` source URLs are examples, never actual issuer terms.

## Add your benefits and promo offers

1. Start the backend with `python3 server.py` for your real saved list. Do not use
   a temporary `/tmp` demo database for data you want in the weekly digest.
2. Open `http://127.0.0.1:3001/benefits/cards` and add a card name and issuer.
   Adding a card does not automatically fetch its benefits.
3. In **Offers & Rules**, select the card and choose **Cash-back rule** for
   ongoing rewards or **Card-linked offer** for a temporary promotion.
4. Enter the issuer's source URL, effective date, and the date you checked it.
   Paste the relevant redacted terms, select **Extract draft**, review every
   field, and select **Save reviewed record**. **Enter terms manually** is also
   available. Add separate rules for different reward categories.
5. Use **Which Card?** to compare an amount/category, providing current cap usage
   and activation status when known.

Promo checking means checking your **saved records**: expiry, upcoming deadlines,
missing information, stale source dates, and conflicts. The app does not search
issuer portals, discover targeted offers, visit source URLs, or activate offers.
Check your issuer app/site yourself, paste new or changed terms, and enter the
actual last-checked date. Sonnet extracts your text; it does not independently
verify it. The weekly digest includes offers expiring within seven days.

## Configuration

Copy `.env.example` to `.env` and fill in the provider settings. The backend and
digest load this file beside `server.py` regardless of their working directory.
Exported variables take precedence. Supported values are literal, optionally
quoted; no shell execution or interpolation occurs. Restart the backend after
changes. Credentials never belong in frontend code or `NEXT_PUBLIC_` variables.

`ANTHROPIC_API_KEY` enables Sonnet extraction. `ANTHROPIC_MODEL` defaults to
`claude-sonnet-5-5` and must identify a Sonnet model. Manual entry works without
an API key. Extraction sends validated pasted terms to Anthropic, returns an
unsaved editable draft, and requires review before saving. Raw pastes are not
stored. Screenshots are not accepted. Pasted text and text-based PDF, DOCX, and TXT
documents are supported.

Gmail configuration uses `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=465`, your full
email address for `SMTP_USERNAME`, and an app credential for `SMTP_SECRET`.
`DIGEST_FROM` and `DIGEST_TO` each accept one address. `DIGEST_TIMEZONE` defaults
to `America/Los_Angeles`. SMTP uses certificate-verified implicit TLS.

## Comparisons and source records

Every rule stores its source URL, effective date, last-checked date, earning
cap and period, whether the cap is known, and activation requirements. Offers
also store merchant, terms, and expiry; unknown expiry remains explicit.
Source-check dates are supplied by the user: extraction does not verify URLs.

Python Decimal performs all arithmetic, including percentage conversion and
half-up cent rounding. Sonnet extracts terms only. The calculator compares
cash back; unsupported point valuations are not invented. Offer rewards are
tracked separately and are not added to the cash-back estimate.

Unknown category coding, cap usage, or activation produces conditional ranges.
The question can identify a saved category for guidance but does not establish
issuer coding. Use the category selector only when coding is confirmed. Enter
cap usage for the current period; the app does not store purchase history.
A definitive winner must beat every other card's possible return. Missing rules,
conflicts, or stale evidence prevent unjustified definitive recommendations.

Conflicting records are retained and flagged. Records checked more than 90 days
ago are marked stale; future-effective and expired records are flagged too.
Deleting a card also deletes its rules and offers.

## Weekly digest

```sh
python3 digest.py                 # preview only
python3 digest.py --send-due      # one scheduled check
python3 digest.py --watch         # check every minute until stopped
```

The digest is due Monday at 09:00 in `DIGEST_TIMEZONE`, with catch-up later in
the week. A persistent weekly claim prevents concurrent or repeated sends.
Failed/interrupted delivery is marked uncertain and is not automatically retried,
since the mail server might already have accepted it. Inspect the mailbox first.

The email is on by default. To stop it on one machine, set `DIGEST_ENABLED=false`
in that machine's `.env` (`0`, `no`, and `off` also work). The hourly job's Gmail
import and the preview command keep working.

Emails contain styled HTML tables, highlighted review/expiry notices, clickable
sources, and a complete plain-text alternative. All source text is HTML-escaped.
No remote images or tracking pixels are included.

The macOS LaunchAgent is **installed and registered** on this machine. It checks
hourly at minute zero and uses the normal app database. The Mac must be logged
in and online; scheduling cannot deliver while it is powered off. Its file is
`~/Library/LaunchAgents/local.benefits-manager.digest.plist`. Generate a fresh
configuration with `python3 schedule_digest.py` after moving the project or
changing Python installations; generation alone does not install it.

```sh
# Inspect
launchctl print "gui/$(id -u)/local.benefits-manager.digest"
# Stop without deleting app data
launchctl bootout "gui/$(id -u)/local.benefits-manager.digest"
# Re-enable
launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/local.benefits-manager.digest.plist"
```

Status/error logs are in ignored `data/`. They contain generic job status, not
email bodies or credentials. A launchd-triggered run exited successfully and
persisted a sent claim for 2026-W46. SMTP acceptance is verified; inbox placement
cannot be established from SMTP acceptance alone.

## Verification and acceptance

```sh
.venv/bin/python -m unittest discover -s .local/tests/python -q
cd frontend
pnpm test
pnpm exec tsc --noEmit
NEXT_TELEMETRY_DISABLED=1 pnpm build
```

- Fixed fictional calculator tests cover hand-computed rewards, cap boundaries,
  activation, unknown categories/caps, conflicts, stale rules, and rounding.
- Browser checks verified conditional ranges and simultaneous stale/conflict
  badges with complete source evidence in the Shadcn interface.
- Live Sonnet extraction passed with fictional terms and the updated key.
- Gmail TLS authentication, SMTP acceptance, weekly duplicate suppression, and
  execution through the installed macOS scheduler passed.
- Input guards reject payment-shaped numeric sequences and credential labels.
  Tests use synthetic zero shapes, not usable payment values. Python validates
  storage and HTTP boundaries; browser guards cover the preserved demo inputs.
- The final production build passed with all 22 generated pages, including the
  global privacy guard. All 58 backend and eight frontend tests passed.

Browser checks also verified saving a fictional card-name edit and blocking
a synthetic Unicode zero sequence with an empty field and generic notice.
The Shadcn extract-review-save flow passed with a fictional live Sonnet offer,
including persisted expiry, cap, activation, and source metadata.
The user confirmed the received email layout is readable. The reported
`&Amp;` heading issue is fixed: heading text is title-cased before HTML escaping,
and parsing the generated HTML produces “Offers & Source Records”.
All scoped acceptance checks are complete.

## Template preservation and security

`frontend/` preserves all 119 upstream UI source paths from
[Shadcn Fintech](https://github.com/abderrahimghazali/shadcn-fintech).
The sidebar shows only the four benefits pages. Credential
inputs in retained auth/settings layouts are disabled; payment-shaped demo
values and generators were replaced with text placeholders. All reward math
and provider credentials remain in Python. External Google font loading is off.

MIT licenses are retained. `frontend/upstream-source.json` records the upstream
commit and source hashes. `frontend/security-review.json` contains the dependency
findings and review limits. Updates/removal of unused scaffolding dependencies
reduced the saved registry audit to zero known findings. This does not guarantee
absence of malicious code or unknown vulnerabilities. Installation scripts are
disabled by `.npmrc`. The API bridge restricts paths, checks host/origin, limits
body size, and forwards the backend's mutation token.

## Repository hygiene

`.gitignore` excludes `.env`, databases, logs, dependencies, and generated builds.
Keep project documentation in README files; add `CLAUDE.md` only if necessary.
Do not commit real offers, personal data, or credentials as fixtures.

## Document import

In **Offers & Rules**, use **Import a benefits document**. Upload a redacted
PDF, DOCX, or UTF-8 TXT file (maximum 5 MB; PDFs at most 60 pages). The server
extracts text locally in a time-limited process without saving the file. Review
that text, choose the card, provide its source URL and checked date, and select
**Extract all drafts**. Only then is the text sent to Sonnet. Review/edit and
save each draft individually; nothing is saved automatically. Missing effective
dates must be entered before saving. Unknown caps, activation, and expiry stay
explicit; unsupported benefits and shared caps appear in review notes.

Import supports up to 60,000 extracted characters and 24 drafts per document.
Large documents must be split. Image-only/unreadable PDF pages are rejected;
verify and paste their text instead. Always compare extracted terms with the
original document, especially tables and exclusions. Original documents and
extracted text are not persisted. PDF extraction requires the project virtual
environment and the pinned pypdf dependency. The scheduled digest does not
parse documents and can keep its existing Python interpreter.

The main sidebar now contains only the four benefits pages. All original
template pages and components remain in the codebase for future expansion.

### Imported source library

The Offers & Rules page also shows locally imported source documents, searchable
by merchant or benefit and filterable by card. These references are separate from
validated calculator rules and digest offers. Unknown source URLs, effective dates,
expiry, activation or eligibility stay flagged for review. Points, insurance
coverage and merchandise redemption prices are not treated as cash back.
Private source PDFs in `benefits/` and local import data in `data/` are excluded
from Git. Importing a source reference does not contact an external model.

### Cash-back comparisons

Which Card recognizes explicit category words (for example, groceries or dining)
as a purchase scenario. It does not confirm a merchant's category code. Results
show a per-card cash-back range, a provisional lead among supported cards, and
an explicit list of unranked cards. Points and miles are not assigned cash values.
Use the cap/eligibility controls to confirm the highest category for top-category cards,
the selected category for choose-your-category cards, and remaining eligible spend.
For a shared cap, enter total spend across all categories sharing that cap.

### Weekly Gmail offer import

Use a separate Gmail inbox only for forwarded offers. Configure
`GMAIL_IMPORT_USERNAME` and `GMAIL_IMPORT_SECRET` in the ignored local `.env`.
The secret must be a Google app password belonging to that inbox, not the digest
sender's password. The importer reads Inbox over TLS without marking mail read,
deleting messages, opening links, fetching images, or processing attachments.

The existing digest scheduler checks for a Gmail scan from Monday at 08:00 in
`DIGEST_TIMEZONE`, before the 09:00 digest. Missed runs catch up when the Mac is
awake, online and logged in. Completed scans are deduplicated by week; failed
extractions retry on the next hourly check. Each run handles up to 50 new emails;
a backlog continues on subsequent checks. Keep emails in Inbox until imported.

Run an additional scan manually from the project folder:

```sh
.venv/bin/python gmail_import.py --now
```

Sanitized subject/body text is sent to Anthropic/Sonnet for extraction. Forwarded
headers, personalized links and detected account identifiers are removed first.
Raw messages and credentials are never saved to logs. Sanitized text and extracted
offer drafts are stored in the local SQLite `gmail_imports` table. Review them in
**Offers & Rules → Gmail offer inbox**: select the card, correct the terms and
save. Saved offers appear in merchant searches and digests; drafts never enter
reward calculations. Unknown dates stay unknown, and no offer is activated.
Attachments, image-only offers, unsupported messages, and ambiguous card matches
require review of the original in Gmail. Review notes identify extraction failures.

The sender-provided email content is untrusted. The model cannot execute code,
browse, activate offers or calculate rewards. Always check extracted thresholds,
expiry, exclusions and activation against the original email. Forward only offer
emails to this dedicated account, not statements or other personal messages.

Gmail parsing includes both plain text and HTML alternatives, image descriptions,
and local OCR of up to eight embedded PNG/JPEG/GIF/WebP images. Raw HTML is never
rendered in the app. The local text preview is sanitized, and only sanitized text
is sent to Sonnet. Remote images are not fetched; an email that links to issuer
login or remotely hosted offer images is kept as an **Offer notification**, with
instructions to check the issuer or supply a redacted screenshot. Notifications
are searchable but are not included in calculated savings. Recognized account
security notifications skip AI extraction.

For embedded-image OCR on macOS, build the small Apple Vision helper once:

```sh
swiftc -module-cache-path /tmp/benefits-swift-cache email_ocr.swift -o data/email-ocr
```

The ignored executable stays local. Original image bytes pass through memory,
not files, and OCR output is sanitized before storage. If OCR is unavailable or
fails, the email stays visible with a review note. Existing emails without drafts
are reprocessed once when the parser version changes; existing drafts and saved
records are preserved. Use `gmail_import.py --now` to apply an upgrade immediately.

### Local-only files

Tests are kept locally in `.local/tests/python/` and `frontend/.local/tests/`;
these folders are intentionally ignored and are not available in a fresh clone.
Use `.local/` for scratch documents and review artifacts. Private imported
documents remain in ignored `benefits/`, and runtime databases, OCR binaries,
logs and import reviews remain in ignored `data/`. Credentials stay in ignored
`.env`; `.env.example` is the shareable configuration template.
