# Relationship Ball Knower

A little tool that reads one of your **iMessage** conversations and tells you,
as honestly as the data allows, what's actually going on in it — how one-sided
the effort is, who's chasing whom, when the rhythm changed, and what the arc of
the relationship looked like over time — then turns it all into a clean,
shareable report.

It works on a **current** situation *and* on an **ex**. Point it at an old
thread to run a full post-mortem on a relationship that already ended: it will
reconstruct the arc, pinpoint the moment things went cold, and explain the
patterns that broke it. See [Diagnosing an ex](#diagnosing-an-ex-relationship)
below.

> **Everything happens on your Mac.** Your messages never leave the device. The
> only thing that ever gets sent anywhere is the slice of chat text the AI
> reads during the analysis step — and you choose that.

The analysis is built around its own framework: relationship time-series
replay, linguistic synchrony, emotional coregulation, investment, attachment
dimensions, responsiveness, and narrative turning points. It is not just a
static "does she like me?" score — it tries to reconstruct the story of the
relationship over time.

## What you get

- **A scorecard** — Pursuit (how hard you're carrying the ball), Investment
  (what actually comes back), and Sync (how well the two rhythms match), each
  0–100.
- **Advanced stats** — initiation and termination, median/p90 reply latency,
  question rates, turn-taking, double-texting, unanswered bids, tapbacks,
  read receipts, late-night texting, Linguistic Style Matching, we-talk,
  emotional volatility, and more.
- **Relationship replay** — a time-series visualization of warmth, pursuit,
  investment, sync, and "who carried the ball" over the life of the thread,
  with annotations like a stock chart or match replay.
- **A narrative arc** — chapters of the relationship over time: opening tone,
  acceleration, peak mutuality, turbulence, turning point, and the current or
  final state.
- **Academic frameworks** — Investment Model, attachment anxiety/avoidance,
  perceived partner responsiveness, linguistic alignment, we-talk, emotional
  coregulation, relational turbulence, social penetration, and Gottman-style
  repair/positivity.
- **A clinical but entertaining prescription** — what to stop doing, what to
  start doing, scripts you could actually send, and a short experiment with
  success/exit criteria.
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
npm run check
```

`@photon-ai/imessage-kit` is included as a normal npm dependency. People do
**not** need to install it separately; `npm install` handles it.

## Quick start

```bash
# 1. See your conversations, biggest first
node scripts/list_chats.mjs --top 30

# 2. Pull one conversation (use a chat_id/phone/email from step 1)
node scripts/extract_messages.mjs --contact "+12155551234" --output data/messages.json

# 3. Crunch the numbers
# First decide: ongoing, ended, or pursuing
python3 scripts/stats_analyzer.py --input data/messages.json --output data/stats.json \
  --relationship-status ongoing

# 4. Sample the conversation for reading (preview ranges, then generate)
python3 scripts/build_chat_history.py --input data/messages.json --preview \
  --relationship-status ongoing
python3 scripts/build_chat_history.py --input data/messages.json \
  --output data/chat_history.txt --since 2026-01-01 \
  --relationship-status ongoing

# 5. (AI step) read data/stats.json + data/chat_history.txt and write
#    data/analysis.json in **English** following references/report-schema.md
#    (see references/sample-analysis-en.json for a full example)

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
date it ended so the analysis stops there. The tool will **not** call this
"recent 30 days" — for an ended relationship, that slice is explicitly the
**final month of the relationship**, which is exactly where you see how and why
it fell apart:

```bash
# Analyze everything up to the day it ended (e.g. 2025-12-31)
python3 scripts/stats_analyzer.py --input data/messages.json --output data/stats.json \
  --relationship-status ended

python3 scripts/build_chat_history.py --input data/messages.json \
  --output data/chat_history.txt --until 2025-12-31 \
  --relationship-status ended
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
  strategist-guide.md      clinical + entertaining advice style
  report-schema.md         exact analysis.json shape + scoring rules
  report-template.md       the summary layout
SKILL.md                   the full step-by-step workflow for an AI agent
```

## A note on intent

This is meant as a mirror for **your own** conversations, to help you see a
situation you're already living more clearly. It's not for spying on anyone.
Use it to get clarity, not ammunition.

## Credits

- iMessage access via [Photon](https://photon.codes) —
  [`@photon-ai/imessage-kit`](https://github.com/photon-hq/imessage-kit).

Built for entertainment and self-reflection. It reads patterns in text; it
can't read the room, the history, or the feelings behind a message. Take it
with a grain of salt.
