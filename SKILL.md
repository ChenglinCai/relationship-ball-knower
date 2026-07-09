---
name: relationship-ball-knower
description: >-
  Analyze an iMessage conversation as a relationship time series: pursuit,
  investment, linguistic synchrony, emotional warmth, turning points, attachment
  dynamics, responsiveness, and a narrative replay. Use for current
  relationships, ex relationships, or someone the user is pursuing.
---

# Relationship Ball Knower — iMessage Relationship Analysis

Reads a local iMessage thread with [Photon's iMessage kit](https://photon.codes/docs/advanced-kits/imessage/introduction),
turns it into hard statistics, layers an evidence-anchored relationship-science
read on top, and renders a shareable time-series HTML report.

**Everything runs locally.** No message ever leaves the machine. The only
network calls are the LLM doing the Step 7 analysis (on text *you* choose to
pass it) and the report's CDN fonts/chart library.

## Requirements

- **macOS** (iMessage lives in `~/Library/Messages/chat.db`)
- **Node 18+** and **Python 3.9+**
- **Full Disk Access** for the terminal/app running these scripts:
  System Settings → Privacy & Security → Full Disk Access → add your terminal,
  then fully quit and reopen it. Without this, reading `chat.db` fails.
- Install deps once: `npm install` (in this folder). `@photon-ai/imessage-kit`
  is included automatically; users do not install it separately.
- Run `npm run check` to verify Node, Python, Photon, and Full Disk Access.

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
Run:

```bash
npm install
npm run check
```

If the check reports a Messages database permission error, the fix is Full Disk
Access for the terminal app.

### Step 2 — List conversations
```bash
node scripts/list_chats.mjs --top 30
```
Prints DMs sorted by message count. Optionally `--search "name or number"`.
Show the user the list and ask:

1. Which conversation should we analyze?
2. Is this **ongoing**, **ended**, or are you **pursuing** them?

Note both the `chat_id` and the selected `relationship_status`.

### Step 3 — Extract the messages
```bash
node scripts/extract_messages.mjs --contact "<chat_id | phone | email>" --output data/messages.json
```
Writes the unified `data/messages.json`. Note whether
`read_receipts_visible` is true — left-on-read analysis only works when it is.

### Step 4 — Compute statistics
```bash
python3 scripts/stats_analyzer.py --input data/messages.json --output data/stats.json \
  --relationship-status ongoing
```
Replace `ongoing` with `ended` or `pursuing` based on the user's answer.

Produces `data/stats.json`: advanced dyadic metrics, LSM, we-talk,
responsiveness, pursuit/investment/sync scores, and weekly `time_series` replay
data with automatic annotations.

### Step 5 — Sample the chat log for reading
```bash
# First preview the time-range options:
python3 scripts/build_chat_history.py --input data/messages.json --preview \
  --relationship-status ongoing
# Then generate the sample for the chosen range:
python3 scripts/build_chat_history.py --input data/messages.json \
  --output data/chat_history.txt --since YYYY-MM-DD \
  --relationship-status ongoing
```
Show the user the preview menu and let them choose. For an **ended**
relationship, add `--until YYYY-MM-DD` to cut at the breakup/ending date and
use `--relationship-status ended`. In that mode, do **not** say "last 30 days";
call the slice the **final month**.

### Step 6 — Load the methodology
Read these reference docs before analyzing:
- `references/analysis-framework.md` — academic lenses and time-series replay
  instructions.
- `references/strategist-guide.md` — clinical + entertaining prescription
  style.
- `references/report-schema.md` — exact `analysis.json` shape.

### Step 7 — Deep analysis → `data/analysis.json`
Read `data/stats.json` and `data/chat_history.txt`, apply the framework, and
write `data/analysis.json` exactly matching `references/report-schema.md`.

Non-negotiables:
- **Anchor every psychological claim to a quoted message.** No evidence, no
  diagnosis.
- **Derive all scores from the stats first**, then correct with textual
  evidence, and state the derivation.
- **Tell the timeline story.** Use `time_series.points` and
  `time_series.annotations`, then add semantic annotations from the sampled
  text.
- **Respect the null rules.** Thin evidence → the `{value: null, confidence,
  reason, observable_signals}` structure, not a forced guess.
- Do not create a standalone risk-signal section. Fold concerning dynamics into
  the clinical formulation or prescription.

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
