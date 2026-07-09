"""
build_chat_history.py - Stratified sampling of the chat log for AI deep analysis.

Two modes:

1. Preview (--preview)
   Prints JSON with time-range options and a recommendation, so the skill
   can show the user a menu.

2. Generate (--output + --relationship-status + --since [+ --until])
   Stratified-samples within the chosen range and writes chat_history.txt.
   Four key windows: origin / peak conflict / recent-or-final month /
   repair moments.

   --until (for ex / ended-relationship analysis): hard-cut messages after
   the breakup date. The "last 30 days" label is never used for ended
   relationships; that slice is explicitly called the final month.

Usage:
  python3 scripts/build_chat_history.py --input data/messages.json --preview
  python3 scripts/build_chat_history.py --input data/messages.json \
    --output data/chat_history.txt --since 2026-01-13
  # Ex analysis: cut everything after 2025-12-31
  python3 scripts/build_chat_history.py --input data/messages.json \
    --output data/chat_history.txt --until 2025-12-31
"""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# Negative-emotion words (kept consistent with stats_analyzer.py, plus
# conflict phrases that mark fights in American texting)
NEGATIVE_WORDS = [
    "tired", "exhausted", "annoyed", "annoying", "upset", "sad", "hurt", "angry",
    "mad", "frustrated", "disappointed", "whatever", "nevermind", "never mind",
    "forget it", "idc", "i don't care", "done", "over it", "hate", "ugh", "wtf",
    "crying", "stressed", "fed up", "give up", "leave me alone",
    "we need to talk", "this isn't working", "i can't do this", "i'm done",
    "you never", "you always", "seriously?", "wow ok", "wow okay", "k.",
    "ghost", "ignored", "left on read", "not okay", "break", "space",
]

GAP_THRESHOLD = 24 * 3600  # 24h of silence = repair-moment boundary


def load_messages(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def ts_to_dt(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc)


def fmt_ts(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")


def is_text(msg):
    return msg.get("type") == "text" and msg.get("content", "").strip()


def negative_score(text):
    lower = text.lower()
    return sum(1 for w in NEGATIVE_WORDS if w in lower)


# ──────────────────────────────────────────────
# PREVIEW MODE
# ──────────────────────────────────────────────

def build_preview(data, relationship_status):
    msgs = data.get("messages", [])
    if not msgs:
        print(json.dumps({"error": "Message list is empty"}))
        sys.exit(1)

    total = len(msgs)
    first_ts = msgs[0]["timestamp"]
    last_ts = msgs[-1]["timestamp"]
    first_dt = ts_to_dt(first_ts)
    last_dt = ts_to_dt(last_ts)
    span_days = (last_dt - first_dt).days + 1

    cutoffs = [
        ("Last 1 month", 30),
        ("Last 3 months", 90),
        ("Last 6 months", 180),
        ("Last 1 year", 365),
    ]

    suggestions = []
    for label, days in cutoffs:
        since_dt = last_dt - timedelta(days=days)
        since_ts = since_dt.timestamp()
        count = sum(1 for m in msgs if m["timestamp"] >= since_ts)
        if days > span_days and count == total:
            continue  # range exceeds actual span, skip
        suggestions.append({
            "label": label,
            "count": count,
            "date_from": since_dt.strftime("%Y-%m-%d"),
        })

    suggestions.append({
        "label": "Everything",
        "count": total,
        "date_from": first_dt.strftime("%Y-%m-%d"),
    })

    recommended_idx = len(suggestions) - 1  # default: everything
    recommended_reason = "Low message volume — analyze everything for the most complete picture"

    if total >= 2000:
        for i, s in enumerate(suggestions):
            if "3 months" in s["label"]:
                recommended_idx = i
                recommended_reason = ("High message volume — 3 months covers the recent "
                                      "interaction patterns while keeping the analysis sharp")
                break
    elif total >= 500:
        for i, s in enumerate(suggestions):
            if "3 months" in s["label"] and s["count"] >= 300:
                recommended_idx = i
                recommended_reason = "Reasonable message density in the last 3 months — recommended"
                break

    for i, s in enumerate(suggestions):
        s["recommended"] = (i == recommended_idx)

    result = {
        "total": total,
        "relationship_status": relationship_status,
        "date_range": [first_dt.strftime("%Y-%m-%d"), last_dt.strftime("%Y-%m-%d")],
        "span_days": span_days,
        "me_count": sum(1 for m in msgs if m.get("sender") == "me"),
        "them_count": sum(1 for m in msgs if m.get("sender") == "them"),
        "suggestions": suggestions,
        "recommended_reason": recommended_reason,
    }
    print(json.dumps(result, indent=2))


# ──────────────────────────────────────────────
# GENERATE MODE
# ──────────────────────────────────────────────

def filter_by_since(msgs, since_str):
    if not since_str:
        return msgs
    since_dt = datetime.strptime(since_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    since_ts = since_dt.timestamp()
    return [m for m in msgs if m["timestamp"] >= since_ts]


def filter_by_until(msgs, until_str):
    """Hard-cut messages after the given date (inclusive of that day).
    Used for ex / ended-relationship analysis."""
    if not until_str:
        return msgs
    until_dt = (datetime.strptime(until_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                + timedelta(days=1))
    until_ts = until_dt.timestamp()
    return [m for m in msgs if m["timestamp"] < until_ts]


def find_conflict_window(text_msgs, window=100):
    """Find the contiguous window of text messages with the highest
    negative-emotion word density."""
    if len(text_msgs) <= window:
        return text_msgs
    best_score = -1
    best_start = 0
    for i in range(len(text_msgs) - window + 1):
        score = sum(negative_score(m["content"]) for m in text_msgs[i:i + window])
        if score > best_score:
            best_score = score
            best_start = i
    return text_msgs[best_start:best_start + window]


def find_repair_moments(msgs, gap=GAP_THRESHOLD, post_count=20):
    """First post_count messages after each silence longer than gap seconds."""
    result = []
    prev_ts = msgs[0]["timestamp"] if msgs else 0
    i = 0
    while i < len(msgs):
        ts = msgs[i]["timestamp"]
        if ts - prev_ts >= gap and i > 0:
            chunk = msgs[i:i + post_count]
            result.append(chunk)
        prev_ts = ts
        i += 1
    return result


def format_msg(m):
    sender = "Me" if m.get("sender") == "me" else "Them"
    return f"[{fmt_ts(m['timestamp'])}] {sender}: {m.get('content', '').strip()}"


def write_window(f, title, msgs):
    f.write(f"\n{'='*60}\n")
    f.write(f"=== {title} ===\n")
    f.write(f"{'='*60}\n")
    for m in msgs:
        f.write(format_msg(m) + "\n")
    f.write(f"\n({len(msgs)} messages)\n")


def build_generate(data, since_str, output_path, relationship_status):
    msgs = data.get("messages", [])
    if not msgs:
        print(json.dumps({"error": "Message list is empty"}))
        sys.exit(1)

    scoped = filter_by_since(msgs, since_str)
    if not scoped:
        print(json.dumps({"error": f"No messages after {since_str}"}))
        sys.exit(1)

    text_msgs = [m for m in scoped if is_text(m)]
    all_msgs = scoped  # window 4 uses all types (unsends, tapbacks carry timing info)

    total = len(scoped)
    first_ts = scoped[0]["timestamp"]
    last_ts = scoped[-1]["timestamp"]
    me_count = sum(1 for m in scoped if m.get("sender") == "me")
    them_count = sum(1 for m in scoped if m.get("sender") == "them")

    month_cutoff = last_ts - 30 * 86400
    month_msgs = [m for m in text_msgs if m["timestamp"] >= month_cutoff][:200]
    month_title = (
        "Window 3: Last 30 days (ongoing/pursuing relationship, up to 200 text messages)"
        if relationship_status in ("ongoing", "pursuing")
        else "Window 3: Final month before the relationship cutoff (up to 200 text messages)"
    )

    repair_chunks = find_repair_moments(all_msgs)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("=== Chat History Analysis Scope ===\n")
        f.write("=" * 60 + "\n")
        f.write(f"Time range: {fmt_ts(first_ts)} ~ {fmt_ts(last_ts)}\n")
        f.write(f"Relationship status selected by user: {relationship_status}\n")
        f.write(f"Total messages: {total} (including non-text)\n")
        f.write(f"Text messages: {len(text_msgs)}\n")
        f.write(f"Sent by me: {me_count} | Sent by them: {them_count}\n")
        f.write(f"Share: me {me_count/total*100:.1f}% | them {them_count/total*100:.1f}%\n")
        f.write("\n⚠️ Below are stratified sample windows, NOT the complete log.\n")
        f.write("   Full-corpus statistics live in data/stats.json.\n")

        window1 = text_msgs[:100]
        write_window(f, "Window 1: Origins (earliest 100 text messages)", window1)

        window2 = find_conflict_window(text_msgs, 100)
        w2_start = fmt_ts(window2[0]["timestamp"]) if window2 else "N/A"
        write_window(f, f"Window 2: Peak conflict (100 messages from {w2_start})", window2)

        write_window(f, month_title, month_msgs)

        if repair_chunks:
            f.write("\n" + "=" * 60 + "\n")
            f.write("=== Window 4: Repair moments (conversation restarts after >24h silence) ===\n")
            f.write("=" * 60 + "\n")
            for idx, chunk in enumerate(repair_chunks[:10], 1):
                gap_start = fmt_ts(chunk[0]["timestamp"])
                f.write(f"\n--- Repair moment {idx} (resumed at {gap_start}) ---\n")
                for m in chunk:
                    f.write(format_msg(m) + "\n")
            total_gaps = len(repair_chunks)
            if total_gaps > 10:
                f.write(f"\n({total_gaps} silence-repair events found, showing first 10)\n")
        else:
            f.write("\n" + "=" * 60 + "\n")
            f.write("=== Window 4: Repair moments ===\n")
            f.write("=" * 60 + "\n")
            f.write("No silences longer than 24 hours detected.\n")

    result = {
        "status": "ok",
        "output": output_path,
        "scope_total": total,
        "text_count": len(text_msgs),
        "windows": {
            "origin": len(window1),
            "conflict": len(window2),
            "recent_or_final_month": len(month_msgs),
            "repair_moments": len(repair_chunks),
        }
    }
    print(json.dumps(result))
    print(f"[+] Wrote stratified chat history -> {output_path}", file=sys.stderr)


# ──────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Stratified chat log sampler")
    parser.add_argument("--input", required=True, help="Path to messages.json")
    parser.add_argument("--preview", action="store_true", help="Print time-range suggestions JSON only")
    parser.add_argument("--output", help="Output chat_history.txt path (generate mode)")
    parser.add_argument("--since", help="Start date YYYY-MM-DD (generate mode; omit for everything)")
    parser.add_argument("--until", help="End date YYYY-MM-DD, cut messages after it (ex-relationship analysis)")
    parser.add_argument("--relationship-status", choices=["ongoing", "ended", "pursuing"], default="ongoing",
                        help="Ask the user: ongoing, ended, or pursuing. Controls recent/final-month labeling.")
    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(json.dumps({"error": f"{args.input} not found — run extract_messages.mjs first"}))
        sys.exit(1)

    data = load_messages(args.input)

    # --until is a hard cut on the whole dataset (relationship over);
    # applied before both preview and generate.
    if args.until:
        data["messages"] = filter_by_until(data.get("messages", []), args.until)
        if not data["messages"]:
            print(json.dumps({"error": f"No messages before {args.until}"}))
            sys.exit(1)

    if args.preview:
        build_preview(data, args.relationship_status)
    elif args.output:
        build_generate(data, args.since, args.output, args.relationship_status)
    else:
        parser.error("Specify --preview or --output")


if __name__ == "__main__":
    main()
