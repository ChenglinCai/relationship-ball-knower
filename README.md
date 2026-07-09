# Relationship Ball Knower

A little tool that reads one of your **iMessage** conversations and tells you,
as honestly as the data allows, what's actually going on in it — how one-sided
the effort is, who's chasing whom, the attachment dynamics, the red flags — and
turns it all into a clean, shareable report.

It works on a **current** situation *and* on an **ex**. Point it at an old
thread to run a full post-mortem on a relationship that already ended: it will
reconstruct the arc, pinpoint the moment things went cold, and explain the
patterns that broke it. See [Diagnosing an ex](#diagnosing-an-ex-relationship)
below.

> **Everything happens on your Mac.** Your messages never leave the device. The
> only thing that ever gets sent anywhere is the slice of chat text the AI
> reads during the analysis step — and you choose that.

This is a from-scratch adaptation of the methodology and statistics from the
open-source [she-love-me](https://github.com/863401402/she-love-me) project,
rebuilt for iMessage and Western dating norms.

## What you get

- **A scorecard** — Effort (how hard you're chasing), Loved (how into you they
  are), and Dryness (how cold they run), each 0–100.
- **Hard stats** — message share, who starts conversations, reply-speed gap,
  double-texting streaks, dry one-word replies, who says goodnight first,
  tapbacks, left-on-read behavior, late-night texting, and more.
- **A psychological read** — attachment styles, love languages, Sternberg's
  love triangle, Gottman's Four Horsemen, pursue-withdraw loops, and a
  behavior→need decoder — every claim tied to an actual quote.
- **A game plan** — what to stop doing, what to start doing (with sample things
  to actually send), and a clear walk-away point.
- **A polished HTML report** you can keep.

## Requirements

- **macOS** (that's where iMessage stores its database)
- **Node 18+** and **Python 3.9+**
- **Full Disk Access** for your terminal — this is the step everyone misses:
  System Settings → Privacy & Security → **Full Disk Access** → add your
  terminal app → then fully quit and reopen it. macOS blocks reading the
  Messages database otherwise.

## Setup

```bash
npm install
```

## Quick start

```bash
# 1. See your conversations, biggest first
node scripts/list_chats.mjs --top 30

# 2. Pull one conversation (use a chat_id/phone/email from step 1)
node scripts/extract_messages.mjs --contact "+12155551234" --output data/messages.json

# 3. Crunch the numbers
python3 scripts/stats_analyzer.py --input data/messages.json --output data/stats.json

# 4. Sample the conversation for reading (preview ranges, then generate)
python3 scripts/build_chat_history.py --input data/messages.json --preview
python3 scripts/build_chat_history.py --input data/messages.json \
  --output data/chat_history.txt --since 2026-01-01

# 5. (AI step) read data/stats.json + data/chat_history.txt and write
#    data/analysis.json following references/report-schema.md

# 6. Build the report
python3 scripts/generate_html_report.py \
  --stats data/stats.json --analysis data/analysis.json \
  --contact "Their Name" --output reports
```

Open the file it prints in `reports/`.

The easiest way to run the whole thing is to hand it to an AI agent with the
**`SKILL.md`** in this folder — it walks the agent through every step,
including writing the `analysis.json` in step 5.

## Diagnosing an ex-relationship

Already broke up? Run a post-mortem on the whole thing. Add `--until` with the
date it ended so the analysis stops there — the "last 30 days" window then
becomes **the final month of the relationship**, which is exactly where you see
how and why it fell apart:

```bash
# Analyze everything up to the day it ended (e.g. 2025-12-31)
python3 scripts/build_chat_history.py --input data/messages.json \
  --output data/chat_history.txt --until 2025-12-31
```

Everything else in the flow is the same. On an ended thread the report reads as
a breakup autopsy: the trajectory from "heating up" to "gone cold," the exact
turning point where replies fell off a cliff, the attachment/pursue-withdraw
dynamics that drove it, and an honest verdict on what actually happened — useful
for closure, or for not repeating the same pattern with the next person.

## How it's organized

```
scripts/
  list_chats.mjs           list your iMessage DMs (Photon)
  extract_messages.mjs     export one thread → data/messages.json (Photon)
  stats_analyzer.py        messages.json → stats.json
  build_chat_history.py    smart-sample the log → chat_history.txt
  generate_html_report.py  stats + analysis → reports/*.html
references/
  analysis-framework.md    the psychology (attachment, Sternberg, Gottman…)
  risk-signals.md          the red-flag catalog
  strategist-guide.md      how the advice is written
  report-schema.md         exact analysis.json shape + scoring rules
  report-template.md       the summary layout
SKILL.md                   the full step-by-step workflow for an AI agent
```

## A note on intent

This is meant as a mirror for **your own** conversations, to help you see a
situation you're already living more clearly. It's not for spying on anyone.
Use it to get clarity, not ammunition.

## Credits

- Methodology & statistics adapted from
  [she-love-me](https://github.com/863401402/she-love-me).
- iMessage access via [Photon](https://photon.codes) —
  [`@photon-ai/imessage-kit`](https://github.com/photon-hq/imessage-kit).

Built for entertainment and self-reflection. It reads patterns in text; it
can't read the room, the history, or the feelings behind a message. Take it
with a grain of salt.
