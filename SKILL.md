---
name: relationship-ball-knower
description: >-
  Analyze an iMessage conversation to read romantic interest, attachment
  dynamics, effort asymmetry, and red flags, then produce a styled HTML
  report. Use when the user wants to make sense of their texts or a dating
  situation on iMessage — "does she/he like me," "are we in a situationship,"
  "why do they leave me on read," "should I keep texting them." Framed for
  American dating norms (talking stage, situationships, the DTR conversation,
  double texting, dry replies, tapbacks, left-on-read).
---

# Relationship Ball Knower — iMessage Relationship Analysis

Reads a local iMessage thread with [Photon's iMessage kit](https://photon.codes/docs/advanced-kits/imessage/introduction),
turns it into hard statistics, layers an evidence-anchored psychological
read on top, and renders a shareable HTML report.

**Everything runs locally.** No message ever leaves the machine. The only
network calls are the LLM doing the Step 7 analysis (on text *you* choose to
pass it) and the report's CDN fonts/chart library.

## Requirements

- **macOS** (iMessage lives in `~/Library/Messages/chat.db`)
- **Node 18+** and **Python 3.9+**
- **Full Disk Access** for the terminal/app running these scripts:
  System Settings → Privacy & Security → Full Disk Access → add your terminal,
  then fully quit and reopen it. Without this, reading `chat.db` fails.
- Install deps once: `npm install` (in this folder).

## Pipeline overview

```
list_chats.mjs ─▶ extract_messages.mjs ─▶ stats_analyzer.py ─▶ build_chat_history.py
                        │                        │                     │
                   messages.json            stats.json           chat_history.txt
                                                 └──────── AI analysis ─┘
                                                                │
                                                          analysis.json
                                                                │
                                                    generate_html_report.py ─▶ reports/*.html
```

All intermediate files live in `data/`; finished reports in `reports/`.

---

## Workflow

Work through these in order. Show the user the results at each human-decision
point (which contact, which time range) instead of guessing.

### Step 1 — Confirm setup
Confirm macOS, that `npm install` has been run, and that Full Disk Access is
granted. If a later step throws a database/permission error, this is almost
always the cause.

### Step 2 — List conversations
```bash
node scripts/list_chats.mjs --top 30
```
Prints DMs sorted by message count. Optionally `--search "name or number"`.
Show the user the list and ask which conversation to analyze. Note the
`chat_id` (or `identifier`) of their pick.

### Step 3 — Extract the messages
```bash
node scripts/extract_messages.mjs --contact "<chat_id | phone | email>" --output data/messages.json
```
Writes the unified `data/messages.json`. Note whether
`read_receipts_visible` is true — left-on-read analysis only works when it is.

### Step 4 — Compute statistics
```bash
python3 scripts/stats_analyzer.py --input data/messages.json --output data/stats.json
```
Produces `data/stats.json`: message share, initiation, reply speed, double
texting, dry replies, goodnight/goodmorning, tapbacks, read receipts,
late-night texting, linguistics, and derived Effort / Loved / Dryness scores.

### Step 5 — Sample the chat log for reading
```bash
# First preview the time-range options:
python3 scripts/build_chat_history.py --input data/messages.json --preview
# Then generate the sample for the chosen range:
python3 scripts/build_chat_history.py --input data/messages.json \
  --output data/chat_history.txt --since YYYY-MM-DD
```
Show the user the preview menu and let them choose. For analyzing an **ex** or
an ended thing, add `--until YYYY-MM-DD` to cut at the breakup — the "last 30
days" window then becomes the final month of the relationship.

### Step 6 — Load the methodology
Read these reference docs before analyzing:
- `references/analysis-framework.md` — Modules F (personality), A (relationship
  diagnosis), B (attachment). The core theory.
- `references/risk-signals.md` — the red-flag catalog with dual (quantitative +
  textual) trigger thresholds.
- `references/strategist-guide.md` — how to write the actionable game plan.
- `references/report-schema.md` — the exact `analysis.json` shape, plus the
  **score-derivation rules** (you must derive numbers from `stats.json`, never
  from vibes) and the null-field rules (output `null` when evidence is thin —
  do not force an inference).

### Step 7 — Deep analysis → `data/analysis.json`
Read `data/stats.json` and `data/chat_history.txt`, apply the framework in
order (Module F first — everything builds on the personality read), and write
`data/analysis.json` exactly matching `references/report-schema.md`.

Non-negotiables:
- **Anchor every psychological claim to a quoted message.** No evidence, no
  diagnosis.
- **Derive all scores from the stats first**, then correct with textual
  evidence, and state the derivation.
- **Respect the null rules.** Thin evidence → the `{value: null, evidence_level,
  reason, observable_signals}` structure, not a forced guess.
- Match the American-dating framing (talking stage, situationship, DTR, etc.).

### Step 8 — Generate the report
```bash
python3 scripts/generate_html_report.py \
  --stats data/stats.json \
  --analysis data/analysis.json \
  --contact "Their Name" \
  --output reports
```
Writes `reports/<name>_<timestamp>.html`.

### Step 9 — Summarize for the user
Present the verdict using the format in `references/report-template.md`, and
point them to the saved HTML file.

---

## Notes & etiquette

- This is a mirror for **the user's own** conversations, to help them make
  sense of a situation they're already in — not a tool for surveilling others.
  Keep the read honest and kind; the goal is clarity, not contempt.
- If the extracted thread is very small (say < 80 messages from the other
  person), say so and keep the confidence low — many `analysis.json` fields
  should legitimately come back `null`.
- Data stays on-device. Only Step 7's chosen text is sent to the model.
