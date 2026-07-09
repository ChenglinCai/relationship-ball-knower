"""
stats_analyzer.py - Statistical analysis engine (iMessage / English edition)

Input:  messages.json (output of extract_messages.mjs)
Output: stats.json (pure numbers, consumed by the AI analysis step and the HTML report)

Dimensions:
  - Basics: totals, per-side share, time span
  - Initiative: who starts conversations
  - Reply speed: average response time per side
  - Message length: average words/characters per side
  - Double texting: consecutive unanswered streaks (3+)
  - Dry replies: "k", "lol", "sure" one-word energy
  - Goodnight/goodmorning: who says it first/more
  - Active hours, daily trend
  - Linguistics: pronouns (we vs I), hedging, conditionals, emotion words
  - iMessage-specific: tapbacks, unsent messages, left-on-read, late-night texting
"""
import argparse
import json
import math
import os
import re
import sys
from collections import defaultdict
from datetime import datetime

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# Dry / low-effort replies (American texting)
DRY_WORDS = {
    "k", "kk", "ok", "okay", "ok.", "okay.", "sure", "yeah", "yea", "yep", "yup",
    "nah", "nope", "cool", "nice", "fine", "word", "bet", "aight", "ight", "mhm",
    "hm", "hmm", "oh", "ah", "lol", "lmao", "haha", "ha", "true", "tru", "fr",
    "same", "gotcha", "got it", "damn", "wow", "oof", "rip", "welp", "whatever",
    "idc", "wtv", "sounds good", "no worries", "np", "all good", "u2", "you too",
}

GOODNIGHT_WORDS = {
    "goodnight", "good night", "gn", "gnight", "night night", "nite",
    "sweet dreams", "sleep well", "sleep tight", "night!", "nightt",
}
GOODMORNING_WORDS = {
    "good morning", "gm", "gmorning", "morning!", "morningg", "rise and shine",
}

# Gap (seconds) after which a new conversation session begins
NEW_CONVERSATION_GAP = 3 * 3600  # 3 hours

# Linguistic lexicons (matched case-insensitively; \b word boundaries where noted)
HEDGING_WORDS = [
    "maybe", "probably", "perhaps", "i guess", "i think", "kinda", "kind of",
    "sorta", "sort of", "idk", "i don't know", "i dont know", "dunno", "not sure",
    "possibly", "lowkey", "i feel like", "it seems", "we'll see", "well see",
]
CONDITIONAL_MARKERS = [
    "if you", "if we", "if i", "unless", "depends", "as long as", "only if",
    "when you're ready", "once you", "once we", "if things",
]
POSITIVE_EMOTION_WORDS = [
    "love", "miss you", "miss u", "can't wait", "cant wait", "excited", "happy",
    "cute", "sweet", "adorable", "babe", "baby", "honey", "beautiful", "handsome",
    "gorgeous", "amazing", "awesome", "perfect", "thank you", "thanks", "yay",
    "hehe", "so fun", "so good", "best", "proud of you", "thinking of you",
    "wanna see you", "want to see you", "date", "cuddle", "kiss", "hug",
    "❤️", "😍", "🥰", "😘", "💕", "💖", "☺️", "🤗", "😊",
]
NEGATIVE_EMOTION_WORDS = [
    "tired", "exhausted", "annoyed", "annoying", "upset", "sad", "hurt", "angry",
    "mad", "frustrated", "disappointed", "whatever", "nevermind", "never mind",
    "forget it", "idc", "i don't care", "i dont care", "done", "over it", "hate",
    "ugh", "wtf", "fml", "crying", "stressed", "sick of", "fed up", "give up",
    "not okay", "not ok", "leave me alone", "we're not", "this isn't working",
    "😔", "😢", "😭", "💔", "🙄", "😤", "😒",
]


def load_messages(path):
    # Accept UTF-8 with or without BOM.
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def filter_text_messages(messages):
    """Keep only text messages for content analysis."""
    return [m for m in messages if m["type"] == "text" and m["sender"] in ("me", "them")]


def word_count(text):
    return len(re.findall(r"[A-Za-z0-9']+", text))


def detect_conversations(messages):
    """Split the message stream into sessions; used to find who initiates."""
    if not messages:
        return []
    conversations = []
    current = [messages[0]]
    for msg in messages[1:]:
        gap = msg["timestamp"] - current[-1]["timestamp"]
        if gap > NEW_CONVERSATION_GAP:
            conversations.append(current)
            current = [msg]
        else:
            current.append(msg)
    if current:
        conversations.append(current)
    return conversations


def analyze_reply_times(messages):
    """Average reply latency (seconds) per side."""
    my_reply_times = []
    their_reply_times = []
    last_sender = None
    last_time = None
    for msg in messages:
        if last_sender is not None and msg["sender"] != last_sender:
            gap = msg["timestamp"] - last_time
            if 10 <= gap <= 86400:  # ignore near-simultaneous and >1 day
                if msg["sender"] == "me":
                    my_reply_times.append(gap)
                else:
                    their_reply_times.append(gap)
        last_sender = msg["sender"]
        last_time = msg["timestamp"]
    avg_my = sum(my_reply_times) / len(my_reply_times) if my_reply_times else 0
    avg_their = sum(their_reply_times) / len(their_reply_times) if their_reply_times else 0
    return avg_my, avg_their


def detect_double_texting(messages):
    """Streaks of 3+ consecutive messages without a reply (double/triple texting)."""
    my_bombs = 0
    their_bombs = 0
    my_consecutive = 0
    their_consecutive = 0
    my_max_consecutive = 0
    their_max_consecutive = 0
    last_sender = None
    for msg in messages:
        sender = msg["sender"]
        if sender == last_sender:
            if sender == "me":
                my_consecutive += 1
            else:
                their_consecutive += 1
        else:
            if last_sender == "me" and my_consecutive >= 3:
                my_bombs += 1
            if last_sender == "them" and their_consecutive >= 3:
                their_bombs += 1
            my_max_consecutive = max(my_max_consecutive, my_consecutive)
            their_max_consecutive = max(their_max_consecutive, their_consecutive)
            if sender == "me":
                my_consecutive = 1
                their_consecutive = 0
            else:
                their_consecutive = 1
                my_consecutive = 0
        last_sender = sender
    return {
        "my_bomb_count": my_bombs,
        "their_bomb_count": their_bombs,
        "my_max_consecutive": my_max_consecutive,
        "their_max_consecutive": their_max_consecutive,
    }


def detect_dry_replies(text_messages):
    """Low-effort replies: known dry words, or a single very short token."""
    my_dry = 0
    their_dry = 0
    dry_word_count = defaultdict(int)
    for msg in text_messages:
        content = msg["content"].strip().lower().rstrip("!.")
        is_dry = content in DRY_WORDS or (word_count(content) <= 1 and len(content) <= 4)
        if is_dry and content:
            dry_word_count[content] += 1
            if msg["sender"] == "me":
                my_dry += 1
            else:
                their_dry += 1
    return {
        "my_cold_count": my_dry,
        "their_cold_count": their_dry,
        "cold_words": dict(sorted(dry_word_count.items(), key=lambda x: -x[1])[:10]),
    }


def detect_unanswered(messages):
    """One side texts, the other doesn't respond for >2h."""
    my_unanswered = 0
    their_unanswered = 0
    last_sender = None
    last_time = None
    pending_sender = None
    for msg in messages:
        if last_sender is not None and msg["sender"] != last_sender:
            gap = msg["timestamp"] - last_time
            if gap > 7200 and pending_sender:
                if pending_sender == "me":
                    my_unanswered += 1
                else:
                    their_unanswered += 1
            pending_sender = None
        else:
            pending_sender = msg["sender"]
        last_sender = msg["sender"]
        last_time = msg["timestamp"]
    return {"my_unanswered": my_unanswered, "their_unanswered": their_unanswered}


def detect_goodnight(text_messages):
    my_goodnight = 0
    their_goodnight = 0
    for msg in text_messages:
        content = msg["content"].lower().strip()
        if any(w in content for w in GOODNIGHT_WORDS) or content in {"night", "nights"}:
            if msg["sender"] == "me":
                my_goodnight += 1
            else:
                their_goodnight += 1
    return {"my_goodnight": my_goodnight, "their_goodnight": their_goodnight}


def count_lexicon(content_lower, lexicon):
    return sum(1 for w in lexicon if w in content_lower)


def analyze_linguistics(text_messages, all_messages):
    """Pronouns, hedging, conditionals, emotion words, unsent messages."""
    we_re = re.compile(r"\b(we|us|our|ours)\b", re.IGNORECASE)
    i_re = re.compile(r"\b(i|me|my|mine|i'm|im|i'll|i'd|i've)\b", re.IGNORECASE)

    counters = {s: defaultdict(int) for s in ("me", "them")}
    for msg in text_messages:
        content = msg["content"]
        lower = content.lower()
        c = counters[msg["sender"]]
        c["we"] += len(we_re.findall(content))
        c["i"] += len(i_re.findall(content))
        c["hedging"] += count_lexicon(lower, HEDGING_WORDS)
        c["conditional"] += count_lexicon(lower, CONDITIONAL_MARKERS)
        c["positive"] += count_lexicon(lower, POSITIVE_EMOTION_WORDS)
        c["negative"] += count_lexicon(lower, NEGATIVE_EMOTION_WORDS)

    # Unsent messages (iMessage "unsend" = the retracted-message signal)
    my_unsent = sum(1 for m in all_messages if m["sender"] == "me" and m["type"] == "unsent")
    their_unsent = sum(1 for m in all_messages if m["sender"] == "them" and m["type"] == "unsent")

    def pos_ratio(c):
        total = c["positive"] + c["negative"]
        return round(c["positive"] / total, 3) if total > 0 else 0.5

    me, them = counters["me"], counters["them"]
    return {
        "pronoun_we_count": {"me": me["we"], "them": them["we"]},
        "pronoun_i_count": {"me": me["i"], "them": them["i"]},
        "hedging_words_count": {"me": me["hedging"], "them": them["hedging"]},
        "conditional_count": {"me": me["conditional"], "them": them["conditional"]},
        "positive_emotion_count": {"me": me["positive"], "them": them["positive"]},
        "negative_emotion_count": {"me": me["negative"], "them": them["negative"]},
        "positive_emotion_ratio": {"me": pos_ratio(me), "them": pos_ratio(them)},
        "revoke_count": {"me": my_unsent, "them": their_unsent},
    }


def analyze_tapbacks(all_messages):
    """Tapback reactions given by each side, by kind."""
    given = {s: defaultdict(int) for s in ("me", "them")}
    totals = {"me": 0, "them": 0}
    for m in all_messages:
        if m["type"] == "reaction" and not m.get("reaction_removed"):
            kind = m.get("reaction_kind", "unknown")
            given[m["sender"]][kind] += 1
            totals[m["sender"]] += 1
    return {
        "my_tapbacks_given": totals["me"],
        "their_tapbacks_given": totals["them"],
        "my_tapback_kinds": dict(given["me"]),
        "their_tapback_kinds": dict(given["them"]),
    }


def analyze_read_receipts(all_messages):
    """Left-on-read detection. Only meaningful when they share read receipts:
    read_at on my messages = when they read it. If they read and then stay
    silent >2h before their next message, that's a left-on-read event."""
    read_events = [m for m in all_messages if m["sender"] == "me" and m.get("read_at")]
    if not read_events:
        return {"visible": False}

    them_msgs = [m for m in all_messages if m["sender"] == "them"]
    left_on_read = 0
    read_to_reply = []
    for m in read_events:
        read_at = m["read_at"]
        nxt = next((t["timestamp"] for t in them_msgs if t["timestamp"] > read_at), None)
        if nxt is None:
            left_on_read += 1
        else:
            delay = nxt - read_at
            read_to_reply.append(delay)
            if delay > 7200:
                left_on_read += 1
    avg = sum(read_to_reply) / len(read_to_reply) if read_to_reply else 0
    return {
        "visible": True,
        "my_messages_read": len(read_events),
        "left_on_read_count": left_on_read,
        "avg_read_to_reply_seconds": round(avg),
        "avg_read_to_reply_human": fmt_duration(avg),
    }


def analyze_late_night(all_messages):
    """Messages sent between midnight and 4am, per side."""
    counts = {"me": 0, "them": 0}
    for m in all_messages:
        hour = datetime.fromtimestamp(m["timestamp"]).hour
        if 0 <= hour < 4:
            counts[m["sender"]] += 1
    return {"my_late_night": counts["me"], "their_late_night": counts["them"]}


def compute_scores(stats):
    """Effort index, loved index, dry index (0-100)."""
    basic = stats["basic"]
    initiative = stats["initiative"]
    reply = stats["reply_speed"]
    bombing = stats["bombing"]
    unanswered = stats["unanswered"]
    goodnight = stats["goodnight"]
    cold = stats["cold_response"]

    total = basic["total_messages"]
    my_total = basic["my_messages"]
    their_total = basic["their_messages"]

    # === Effort index (how hard I'm chasing) ===
    simp_score = 0.0
    my_ratio = my_total / total if total > 0 else 0.5
    simp_score += 20 * min(my_ratio / 0.7, 1.0)

    total_starts = initiative["my_starts"] + initiative["their_starts"]
    my_start_ratio = initiative["my_starts"] / total_starts if total_starts > 0 else 0.5
    simp_score += 25 * min(my_start_ratio / 0.75, 1.0)

    my_speed = reply["my_avg_seconds"]
    their_speed = reply["their_avg_seconds"]
    if their_speed > 0 and my_speed > 0:
        speed_ratio = their_speed / my_speed
        simp_score += 20 * min(speed_ratio / 10, 1.0)
    elif my_speed > 0 and their_speed == 0:
        simp_score += 20

    bomb_ratio = bombing["my_bomb_count"] / max(total_starts, 1)
    simp_score += 15 * min(bomb_ratio / 0.3, 1.0)

    total_goodnight = goodnight["my_goodnight"] + goodnight["their_goodnight"]
    if total_goodnight > 0:
        my_gn_ratio = goodnight["my_goodnight"] / total_goodnight
        simp_score += 10 * min(my_gn_ratio / 0.8, 1.0)

    if unanswered["my_unanswered"] > 5:
        simp_score += 10

    simp_index = min(int(simp_score), 100)

    # === Loved index (how invested they are) ===
    loved_score = 0.0
    their_ratio = their_total / total if total > 0 else 0.5
    loved_score += 20 * min(their_ratio / 0.5, 1.0)
    loved_score += 25 * min(initiative["their_starts"] / max(total_starts * 0.4, 1), 1.0)
    if their_speed > 0 and my_speed > 0:
        their_responsiveness = my_speed / their_speed
        loved_score += 20 * min(their_responsiveness / 3, 1.0)
    my_len = stats["message_length"]["my_avg_words"]
    their_len = stats["message_length"]["their_avg_words"]
    if my_len > 0:
        len_ratio = their_len / my_len
        loved_score += 15 * min(len_ratio / 1.0, 1.0)
    if total_goodnight > 0:
        their_gn_ratio = goodnight["their_goodnight"] / total_goodnight
        loved_score += 10 * min(their_gn_ratio / 0.6, 1.0)
    their_cold_ratio = cold["their_cold_count"] / max(their_total, 1)
    loved_score += 10 * (1 - min(their_cold_ratio / 0.3, 1.0))
    loved_index = min(int(loved_score), 100)

    # === Dry index (how dry they are toward me) ===
    cold_score = 0.0
    cold_ratio = cold["their_cold_count"] / max(their_total, 1)
    cold_score += 40 * min(cold_ratio / 0.3, 1.0)
    if their_speed > 0 and my_speed > 0 and their_speed > my_speed * 5:
        cold_score += 30
    if their_total > 0 and my_total / their_total > 2:
        cold_score += 30
    cold_index = min(int(cold_score), 100)

    return {
        "simp_index": simp_index,
        "loved_index": loved_index,
        "cold_index": cold_index,
    }


def fmt_duration(seconds):
    if seconds < 60:
        return f"{int(seconds)} sec"
    if seconds < 3600:
        return f"{int(seconds / 60)} min"
    return f"{seconds / 3600:.1f} hr"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    data = load_messages(args.input)
    messages = data.get("messages", [])
    contact_display = data.get("contact_display", "them")

    if not messages:
        print(json.dumps({"error": "No messages"}))
        sys.exit(1)

    valid = [m for m in messages if m["sender"] in ("me", "them")]
    text_msgs = filter_text_messages(valid)

    my_msgs = [m for m in valid if m["sender"] == "me"]
    their_msgs = [m for m in valid if m["sender"] == "them"]
    total = len(valid)

    timestamps = [m["timestamp"] for m in valid]
    date_start = datetime.fromtimestamp(min(timestamps)).strftime("%Y-%m-%d")
    date_end = datetime.fromtimestamp(max(timestamps)).strftime("%Y-%m-%d")
    total_days = max((max(timestamps) - min(timestamps)) // 86400, 1)

    my_text = [m for m in text_msgs if m["sender"] == "me"]
    their_text = [m for m in text_msgs if m["sender"] == "them"]
    my_avg_len = sum(len(m["content"]) for m in my_text) / len(my_text) if my_text else 0
    their_avg_len = sum(len(m["content"]) for m in their_text) / len(their_text) if their_text else 0
    my_avg_words = sum(word_count(m["content"]) for m in my_text) / len(my_text) if my_text else 0
    their_avg_words = sum(word_count(m["content"]) for m in their_text) / len(their_text) if their_text else 0

    conversations = detect_conversations(valid)
    my_starts = sum(1 for c in conversations if c[0]["sender"] == "me")
    their_starts = sum(1 for c in conversations if c[0]["sender"] == "them")

    avg_my_reply, avg_their_reply = analyze_reply_times(valid)
    bombing = detect_double_texting(valid)
    cold = detect_dry_replies(text_msgs)
    unanswered = detect_unanswered(valid)
    goodnight = detect_goodnight(text_msgs)
    linguistics = analyze_linguistics(text_msgs, valid)
    tapbacks = analyze_tapbacks(valid)
    read_receipts = analyze_read_receipts(valid)
    late_night = analyze_late_night(valid)

    active_hours = defaultdict(int)
    for m in valid:
        hour = datetime.fromtimestamp(m["timestamp"]).hour
        active_hours[str(hour)] += 1

    daily_counts = defaultdict(int)
    for m in valid:
        day = datetime.fromtimestamp(m["timestamp"]).strftime("%Y-%m-%d")
        daily_counts[day] += 1
    daily_trend = [{"date": k, "count": v}
                   for k, v in sorted(daily_counts.items())[-90:]]

    type_counts = defaultdict(lambda: {"me": 0, "them": 0})
    for m in valid:
        type_counts[m["type"]][m["sender"]] += 1

    stats = {
        "contact": contact_display,
        "platform": "imessage",
        "basic": {
            "total_messages": total,
            "my_messages": len(my_msgs),
            "their_messages": len(their_msgs),
            "my_ratio": round(len(my_msgs) / total, 3) if total > 0 else 0,
            "their_ratio": round(len(their_msgs) / total, 3) if total > 0 else 0,
            "date_range": [date_start, date_end],
            "total_days": total_days,
            "avg_daily": round(total / total_days, 1),
        },
        "initiative": {
            "my_starts": my_starts,
            "their_starts": their_starts,
            "my_start_ratio": round(my_starts / max(my_starts + their_starts, 1), 3),
        },
        "reply_speed": {
            "my_avg_seconds": round(avg_my_reply),
            "their_avg_seconds": round(avg_their_reply),
            "my_avg_human": fmt_duration(avg_my_reply),
            "their_avg_human": fmt_duration(avg_their_reply),
            "speed_ratio": round(avg_their_reply / max(avg_my_reply, 1), 1),
        },
        "message_length": {
            "my_avg_chars": round(my_avg_len, 1),
            "their_avg_chars": round(their_avg_len, 1),
            "my_avg_words": round(my_avg_words, 1),
            "their_avg_words": round(their_avg_words, 1),
        },
        "bombing": bombing,
        "cold_response": cold,
        "unanswered": unanswered,
        "goodnight": goodnight,
        "tapbacks": tapbacks,
        "read_receipts": read_receipts,
        "late_night": late_night,
        "active_hours": dict(active_hours),
        "daily_trend": daily_trend,
        "message_types": {k: dict(v) for k, v in type_counts.items()},
        "linguistic": linguistics,
    }

    stats["scores"] = compute_scores(stats)

    # Repair initiations: after >24h of silence, who speaks first
    repair_gap = 24 * 3600
    me_repair = 0
    them_repair = 0
    prev_ts = valid[0]["timestamp"] if valid else 0
    prev_sender = None
    for m in valid:
        gap = m["timestamp"] - prev_ts
        if gap >= repair_gap and prev_sender is not None:
            if m["sender"] == "me":
                me_repair += 1
            elif m["sender"] == "them":
                them_repair += 1
        prev_ts = m["timestamp"]
        prev_sender = m["sender"]
    stats["repair"] = {
        "me_repair_count": me_repair,
        "them_repair_count": them_repair,
    }

    # Last-30-day sub-stats (feeds the C3/C6 dual-threshold checks)
    last_ts = max(timestamps) if timestamps else 0
    cutoff_30d = last_ts - 30 * 86400
    valid_30d = [m for m in valid if m["timestamp"] >= cutoff_30d]
    if valid_30d:
        me_30d = sum(1 for m in valid_30d if m["sender"] == "me")
        them_30d = sum(1 for m in valid_30d if m["sender"] == "them")
        total_30d = len(valid_30d)
        conv_30d = detect_conversations(valid_30d)
        me_starts_30d = sum(1 for c in conv_30d if c[0]["sender"] == "me")
        them_starts_30d = sum(1 for c in conv_30d if c[0]["sender"] == "them")
        me_repair_30d = 0
        them_repair_30d = 0
        prev_ts_30d = valid_30d[0]["timestamp"]
        for m in valid_30d[1:]:
            if m["timestamp"] - prev_ts_30d >= repair_gap:
                if m["sender"] == "me":
                    me_repair_30d += 1
                elif m["sender"] == "them":
                    them_repair_30d += 1
            prev_ts_30d = m["timestamp"]
        them_daily = defaultdict(int)
        for m in valid_30d:
            if m["sender"] == "them":
                day = datetime.fromtimestamp(m["timestamp"]).strftime("%Y-%m-%d")
                them_daily[day] += 1
        daily_vals = list(them_daily.values())
        if len(daily_vals) >= 2:
            mean_d = sum(daily_vals) / len(daily_vals)
            variance = sum((v - mean_d) ** 2 for v in daily_vals) / len(daily_vals)
            cv = round(math.sqrt(variance) / mean_d, 3) if mean_d > 0 else 0.0
        else:
            cv = 0.0
        stats["recent_30d"] = {
            "me_messages": me_30d,
            "them_messages": them_30d,
            "total_messages": total_30d,
            "me_initiation_ratio": round(me_starts_30d / max(me_starts_30d + them_starts_30d, 1), 3),
            "them_initiation_ratio": round(them_starts_30d / max(me_starts_30d + them_starts_30d, 1), 3),
            "me_repair_count": me_repair_30d,
            "them_repair_count": them_repair_30d,
            "them_message_density_cv": cv,
        }
    else:
        stats["recent_30d"] = None

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    s = stats["scores"]
    print(f"[+] Done: effort={s['simp_index']} loved={s['loved_index']} dry={s['cold_index']}", file=sys.stderr)
    print(json.dumps({"status": "ok", "scores": stats["scores"]}))


if __name__ == "__main__":
    main()
