"""
stats_analyzer.py — Quantitative texting analytics engine (iMessage).

Input:  messages.json (from extract_messages.mjs)
Output: stats.json (pure numbers, consumed by the AI analysis step + HTML report)

This is the quantitative backbone the psychological modules build on. Where a
metric operationalizes a published construct, the citation is noted inline so the
report can stay grounded in the literature rather than vibes.

Metric families
  - Volume & contribution share
  - Initiation AND termination of conversations (who opens, who lets it die)
  - Responsiveness: reply-latency distribution (median + p90), question-asking
    rate  [Reis & Shaver, 1988, intimacy-as-process / responsiveness]
  - Reciprocity: turn-taking balance, double-texting, unanswered bids
  - Linguistic Style Matching (LSM) across 8 function-word categories
    [Ireland & Pennebaker, 2010, JPSP] — the headline "sync" metric
  - "We-talk": first-person-plural rate  [Seider et al., 2009; Pennebaker, 2011]
  - Affect: sentiment balance, enthusiasm markers, and a valence time-trend
    (warming vs. cooling)
  - Engagement: goodnight/goodmorning, tapbacks, read receipts, late-night
  - Temporal: active hours, daily trend, density dispersion
  - Derived indices: Pursuit / Investment / Sync (0-100)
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

NEW_CONVERSATION_GAP = 3 * 3600   # gap (s) that starts a new session
UNANSWERED_GAP = 2 * 3600         # a bid left hanging this long counts as unanswered

# ── Function-word categories for Linguistic Style Matching (Ireland & Pennebaker,
#    2010). LSM is computed per category as 1 - |p1-p2|/(p1+p2), averaged. ──
FUNCTION_WORDS = {
    "personal_pronouns": {
        "i", "me", "my", "mine", "myself", "we", "us", "our", "ours", "ourselves",
        "you", "your", "yours", "yourself", "he", "him", "his", "she", "her",
        "hers", "they", "them", "their", "theirs",
    },
    "articles": {"a", "an", "the"},
    "prepositions": {
        "in", "on", "at", "to", "from", "with", "about", "for", "of", "by",
        "as", "into", "over", "under", "after", "before", "between", "through",
        "during", "without", "within", "around", "against",
    },
    "auxiliary_verbs": {
        "am", "is", "are", "was", "were", "be", "been", "being", "do", "does",
        "did", "have", "has", "had", "will", "would", "can", "could", "should",
        "shall", "may", "might", "must", "gonna", "wanna",
    },
    "conjunctions": {
        "and", "but", "or", "so", "because", "although", "though", "while",
        "if", "then", "than", "since", "unless", "whereas", "plus",
    },
    "negations": {"no", "not", "never", "none", "nobody", "nothing", "neither",
                  "nor", "cant", "cannot", "dont", "doesnt", "didnt", "wont",
                  "isnt", "arent", "wasnt", "werent", "nope", "nah"},
    "quantifiers": {"all", "some", "any", "many", "much", "few", "little", "most",
                    "more", "less", "lot", "lots", "several", "every", "each"},
    "adverbs": {"really", "very", "just", "so", "too", "also", "actually", "even",
                "still", "always", "maybe", "probably", "definitely", "literally",
                "honestly", "kinda", "pretty", "super", "totally", "basically"},
}

DRY_WORDS = {
    "k", "kk", "ok", "okay", "sure", "yeah", "yea", "yep", "yup", "nah", "nope",
    "cool", "nice", "fine", "word", "bet", "aight", "ight", "mhm", "hm", "hmm",
    "oh", "ah", "lol", "lmao", "haha", "ha", "true", "tru", "fr", "same",
    "gotcha", "damn", "wow", "oof", "rip", "welp", "whatever", "idc", "wtv", "np",
}
GOODNIGHT_WORDS = {"goodnight", "good night", "gn", "gnight", "night night",
                   "nite", "sweet dreams", "sleep well", "sleep tight"}
GOODMORNING_WORDS = {"good morning", "gm", "gmorning", "rise and shine"}

HEDGING_WORDS = ["maybe", "probably", "perhaps", "i guess", "i think", "kinda",
                 "kind of", "sorta", "sort of", "idk", "i dont know", "dunno",
                 "not sure", "possibly", "lowkey", "i feel like", "it seems",
                 "we'll see", "well see"]
CONDITIONAL_MARKERS = ["if you", "if we", "if i", "unless", "depends",
                       "as long as", "only if", "once you", "once we", "if things"]
POSITIVE_WORDS = ["love", "miss you", "miss u", "can't wait", "cant wait",
                  "excited", "happy", "cute", "sweet", "adorable", "babe", "baby",
                  "honey", "beautiful", "handsome", "gorgeous", "amazing",
                  "awesome", "perfect", "thank you", "thanks", "yay", "hehe",
                  "so fun", "so good", "best", "proud of you", "thinking of you",
                  "wanna see you", "want to see you", "cuddle", "kiss", "hug",
                  "❤️", "😍", "🥰", "😘", "💕", "💖", "☺️", "🤗", "😊", "🥺"]
NEGATIVE_WORDS = ["tired", "exhausted", "annoyed", "annoying", "upset", "sad",
                  "hurt", "angry", "mad", "frustrated", "disappointed", "whatever",
                  "nevermind", "never mind", "forget it", "idc", "i don't care",
                  "done", "over it", "hate", "ugh", "wtf", "fml", "crying",
                  "stressed", "sick of", "fed up", "give up", "not okay",
                  "leave me alone", "this isn't working",
                  "😔", "😢", "😭", "💔", "🙄", "😤", "😒"]

WORD_RE = re.compile(r"[a-z0-9']+")
ELONG_RE = re.compile(r"(.)\1\1")          # 3+ repeated chars: "sooo", "hahaha"
CAPS_RE = re.compile(r"\b[A-Z]{3,}\b")     # ALLCAPS words len>=3
EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF]"
)


def load_messages(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def tokens(text):
    return WORD_RE.findall(text.lower())


def text_messages(messages):
    return [m for m in messages if m["type"] == "text" and m["sender"] in ("me", "them")]


def percentile(sorted_vals, pct):
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * pct
    lo = math.floor(k)
    hi = math.ceil(k)
    if lo == hi:
        return float(sorted_vals[int(k)])
    return sorted_vals[lo] * (hi - k) + sorted_vals[hi] * (k - lo)


def fmt_duration(seconds):
    if seconds < 60:
        return f"{int(seconds)} sec"
    if seconds < 3600:
        return f"{int(seconds / 60)} min"
    if seconds < 86400:
        return f"{seconds / 3600:.1f} hr"
    return f"{seconds / 86400:.1f} days"


# ── Sessions, initiation & termination ─────────────────────────────────────
def sessions(messages):
    if not messages:
        return []
    out, cur = [], [messages[0]]
    for m in messages[1:]:
        if m["timestamp"] - cur[-1]["timestamp"] > NEW_CONVERSATION_GAP:
            out.append(cur)
            cur = [m]
        else:
            cur.append(m)
    out.append(cur)
    return out


# ── Responsiveness: reply latency distribution ─────────────────────────────
def reply_latencies(messages):
    mine, theirs = [], []
    last_sender, last_t = None, None
    for m in messages:
        if last_sender is not None and m["sender"] != last_sender:
            gap = m["timestamp"] - last_t
            if 10 <= gap <= 3 * 86400:
                (mine if m["sender"] == "me" else theirs).append(gap)
        last_sender, last_t = m["sender"], m["timestamp"]
    return sorted(mine), sorted(theirs)


# ── Reciprocity ────────────────────────────────────────────────────────────
def turn_taking(messages):
    """Fraction of adjacent pairs where the sender switches (1.0 = perfect
    ping-pong, low = long monologues)."""
    if len(messages) < 2:
        return 0.0
    switches = sum(1 for a, b in zip(messages, messages[1:]) if a["sender"] != b["sender"])
    return round(switches / (len(messages) - 1), 3)


def double_texting(messages):
    counts = {"me": 0, "them": 0}
    max_streak = {"me": 0, "them": 0}
    streak = {"me": 0, "them": 0}
    last = None
    for m in messages:
        s = m["sender"]
        streak[s] = streak[s] + 1 if s == last else 1
        if s != last:
            streak["me" if s == "them" else "them"] = 0
        max_streak[s] = max(max_streak[s], streak[s])
        last = s
    # count streaks of >=3 by re-scanning
    for s in ("me", "them"):
        run, c = 0, 0
        prev = None
        for m in messages:
            if m["sender"] == s:
                run = run + 1 if prev == s else 1
            else:
                if run >= 3:
                    c += 1
                run = 0
            prev = m["sender"]
        if run >= 3:
            c += 1
        counts[s] = c
    return counts, max_streak


def unanswered(messages):
    counts = {"me": 0, "them": 0}
    for i, m in enumerate(messages[:-1]):
        nxt = messages[i + 1]
        if nxt["sender"] != m["sender"] and nxt["timestamp"] - m["timestamp"] > UNANSWERED_GAP:
            counts[m["sender"]] += 1
    return counts


# ── Linguistic Style Matching (Ireland & Pennebaker, 2010) ─────────────────
def lsm(text_msgs):
    counts = {s: {c: 0 for c in FUNCTION_WORDS} for s in ("me", "them")}
    totals = {"me": 0, "them": 0}
    for m in text_msgs:
        s = m["sender"]
        for w in tokens(m["content"]):
            totals[s] += 1
            for cat, words in FUNCTION_WORDS.items():
                if w in words:
                    counts[s][cat] += 1
    if totals["me"] == 0 or totals["them"] == 0:
        return {"overall": 0.0, "categories": {}, "hint": "not enough text"}
    cats = {}
    for cat in FUNCTION_WORDS:
        p1 = counts["me"][cat] / totals["me"]
        p2 = counts["them"][cat] / totals["them"]
        cats[cat] = round(1 - abs(p1 - p2) / (p1 + p2 + 1e-6), 3)
    overall = round(sum(cats.values()) / len(cats), 3)
    if overall >= 0.85:
        hint = "high — you two mirror each other's speech style closely"
    elif overall >= 0.7:
        hint = "moderate — decent stylistic sync"
    else:
        hint = "low — you talk past each other stylistically"
    return {"overall": overall, "categories": cats, "hint": hint}


# ── Affect & valence trend ─────────────────────────────────────────────────
def count_lex(low, lexicon):
    return sum(low.count(w) for w in lexicon)


def enthusiasm_score(msgs):
    if not msgs:
        return 0.0
    hits = 0
    for m in msgs:
        c = m["content"]
        if "!" in c or ELONG_RE.search(c.lower()) or CAPS_RE.search(c) or EMOJI_RE.search(c):
            hits += 1
    return round(hits / len(msgs), 3)


def valence_trend(text_msgs):
    """Linear-regression slope of per-message sentiment over time index.
    Positive = warming, negative = cooling. Normalized to a small range."""
    scored = []
    for m in text_msgs:
        low = m["content"].lower()
        v = count_lex(low, POSITIVE_WORDS) - count_lex(low, NEGATIVE_WORDS)
        scored.append(v)
    n = len(scored)
    if n < 20:
        return 0.0, "insufficient"
    xs = list(range(n))
    mx = sum(xs) / n
    my = sum(scored) / n
    denom = sum((x - mx) ** 2 for x in xs)
    if denom == 0:
        return 0.0, "flat"
    slope = sum((xs[i] - mx) * (scored[i] - my) for i in range(n)) / denom
    slope_per_1k = round(slope * 1000, 3)
    if slope_per_1k > 0.5:
        trend = "warming"
    elif slope_per_1k < -0.5:
        trend = "cooling"
    else:
        trend = "flat"
    return slope_per_1k, trend


# ── iMessage-specific engagement ───────────────────────────────────────────
def tapbacks(messages):
    given = {s: defaultdict(int) for s in ("me", "them")}
    totals = {"me": 0, "them": 0}
    for m in messages:
        if m["type"] == "reaction" and not m.get("reaction_removed"):
            given[m["sender"]][m.get("reaction_kind", "unknown")] += 1
            totals[m["sender"]] += 1
    return {
        "my_given": totals["me"], "their_given": totals["them"],
        "my_kinds": dict(given["me"]), "their_kinds": dict(given["them"]),
    }


def read_receipts(messages):
    read = [m for m in messages if m["sender"] == "me" and m.get("read_at")]
    if not read:
        return {"visible": False}
    them = [m for m in messages if m["sender"] == "them"]
    left, delays = 0, []
    for m in read:
        nxt = next((t["timestamp"] for t in them if t["timestamp"] > m["read_at"]), None)
        if nxt is None:
            left += 1
        else:
            d = nxt - m["read_at"]
            delays.append(d)
            if d > UNANSWERED_GAP:
                left += 1
    avg = sum(delays) / len(delays) if delays else 0
    return {
        "visible": True, "my_messages_read": len(read), "left_on_read_count": left,
        "avg_read_to_reply_seconds": round(avg), "avg_read_to_reply_human": fmt_duration(avg),
    }


# ── Scores ─────────────────────────────────────────────────────────────────
def clamp100(x):
    return max(0, min(100, int(round(x))))


def compute_scores(s):
    b, ini, rsp, rec = s["basic"], s["initiation"], s["responsiveness"], s["reciprocity"]
    aff, lang = s["affect"], s["lsm"]
    total = max(b["total_messages"], 1)
    my_ratio = b["my_messages"] / total
    their_ratio = b["their_messages"] / total

    start_total = max(ini["my_starts"] + ini["their_starts"], 1)
    my_start = ini["my_starts"] / start_total
    their_start = ini["their_starts"] / start_total

    my_med = max(rsp["my_median_sec"], 1)
    their_med = max(rsp["their_median_sec"], 1)

    # Pursuit: how much harder you push than they do.
    pursuit = (
        22 * min(my_ratio / 0.65, 1.0) +
        26 * min(my_start / 0.7, 1.0) +
        18 * min((their_med / my_med) / 6, 1.0) +
        16 * min(rec["my_double_text_rate"] / 0.25, 1.0) +
        10 * min(rsp["my_question_rate"] / max(rsp["their_question_rate"], 0.01) / 2, 1.0) +
        8 * min(s["engagement"]["goodnight"]["me"] /
                max(s["engagement"]["goodnight"]["me"] + s["engagement"]["goodnight"]["them"], 1) / 0.8, 1.0)
    )

    # Investment (theirs): how much they actually give back.
    investment = (
        22 * min(their_ratio / 0.5, 1.0) +
        24 * min(their_start / 0.4, 1.0) +
        18 * min((my_med / their_med) / 2, 1.0) +
        14 * min(rsp["their_question_rate"] / 0.15, 1.0) +
        12 * aff["their_pos_ratio"] +
        10 * min(s["engagement"]["tapbacks"]["their_given"] / max(b["their_messages"] * 0.05, 1), 1.0)
    )

    # Sync: mutuality/chemistry, anchored on LSM (Ireland & Pennebaker).
    latency_sym = 1 - min(abs(math.log((their_med / my_med))) / math.log(10), 1.0)
    length_sym = s["volume"]["length_symmetry"]
    sync = (
        55 * lang["overall"] +
        20 * rec["turn_taking_balance"] +
        15 * latency_sym +
        10 * length_sym
    )
    return {
        "pursuit_index": clamp100(pursuit),
        "investment_index": clamp100(investment),
        "sync_index": clamp100(sync),
    }


def sentiment_value(text):
    low = text.lower()
    return count_lex(low, POSITIVE_WORDS) - count_lex(low, NEGATIVE_WORDS)


def autocorr(values):
    if len(values) < 3:
        return 0.0
    a = values[:-1]
    b = values[1:]
    ma = sum(a) / len(a)
    mb = sum(b) / len(b)
    da = sum((x - ma) ** 2 for x in a)
    db = sum((x - mb) ** 2 for x in b)
    if da == 0 or db == 0:
        return 0.0
    return round(sum((a[i] - ma) * (b[i] - mb) for i in range(len(a))) / math.sqrt(da * db), 3)


def window_features(win):
    """Compute compact features for one time-series window. These are designed
    for visualization: relationship 'pressure', sync, warmth, cadence, and who
    is carrying the conversational ball."""
    if not win:
        return {}
    txt = text_messages(win)
    me = [m for m in win if m["sender"] == "me"]
    them = [m for m in win if m["sender"] == "them"]
    my_txt = [m for m in txt if m["sender"] == "me"]
    their_txt = [m for m in txt if m["sender"] == "them"]
    total = max(len(win), 1)
    sess = sessions(win)
    dbl, streak = double_texting(win)
    mine_lat, theirs_lat = reply_latencies(win)
    my_med = percentile(mine_lat, 0.5)
    their_med = percentile(theirs_lat, 0.5)
    vals = [sentiment_value(m["content"]) for m in txt]
    warmth = round(sum(vals) / max(len(vals), 1), 3)
    volatility = round(math.sqrt(sum((v - warmth) ** 2 for v in vals) / len(vals)), 3) if vals else 0.0
    l = lsm(txt)
    my_starts = sum(1 for c in sess if c and c[0]["sender"] == "me")
    their_starts = sum(1 for c in sess if c and c[0]["sender"] == "them")
    start_total = max(my_starts + their_starts, 1)
    my_ratio = len(me) / total
    their_ratio = len(them) / total
    my_q = sum(1 for m in my_txt if "?" in m["content"]) / max(len(my_txt), 1)
    their_q = sum(1 for m in their_txt if "?" in m["content"]) / max(len(their_txt), 1)
    pursuit = clamp100(
        35 * min(my_ratio / 0.65, 1) +
        30 * min((my_starts / start_total) / 0.7, 1) +
        20 * min((their_med / max(my_med, 1)) / 6, 1) +
        15 * min(dbl["me"] / max(len(sess), 1) / 0.25, 1)
    )
    investment = clamp100(
        35 * min(their_ratio / 0.5, 1) +
        30 * min((their_starts / start_total) / 0.4, 1) +
        20 * min((my_med / max(their_med, 1)) / 2, 1) +
        15 * min(their_q / 0.15, 1)
    )
    # A signed "possession" metric inspired by sports momentum charts:
    # positive means you are carrying the ball; negative means they are.
    intensity_delta = round(pursuit - investment, 1)
    sync_score = clamp100(65 * l["overall"] + 20 * turn_taking(win) + 15 * (1 - min(abs(my_ratio - 0.5) * 2, 1)))
    return {
        "count": len(win),
        "msg_volume": len(win),
        "text_count": len(txt),
        "my_ratio": round(my_ratio, 3),
        "their_ratio": round(their_ratio, 3),
        "my_start_ratio": round(my_starts / start_total, 3),
        "their_start_ratio": round(their_starts / start_total, 3),
        "my_median_reply_sec": round(my_med),
        "their_median_reply_sec": round(their_med),
        "question_balance": round(their_q - my_q, 3),
        "turn_taking": turn_taking(win),
        "warmth": warmth,
        "volatility": volatility,
        "emotion_ar1": autocorr(vals),
        "lsm": l["overall"],
        "sync": sync_score,
        "connection": round((sync_score + investment) / 2, 1),
        "pursuit": pursuit,
        "investment": investment,
        "intensity_delta": intensity_delta,
        "my_max_streak": streak["me"],
        "their_max_streak": streak["them"],
    }


def pick_bin_days(start_ts, end_ts):
    span = max((end_ts - start_ts) // 86400, 1)
    if span > 365:
        return 30
    if span > 90:
        return 14
    return 7


def finalize_time_series(points):
    """Min-max warmth across the relationship so the chart shows real movement."""
    if not points:
        return
    warmths = [p.get("warmth", 0) for p in points]
    lo, hi = min(warmths), max(warmths)
    span = max(hi - lo, 0.02)
    for p in points:
        p["warmth_norm"] = round(max(0, min(100, (p.get("warmth", 0) - lo) / span * 100)), 1)
        p.setdefault("msg_volume", p.get("count", 0))
        if p.get("connection") is None:
            p["connection"] = round((p.get("sync", 0) + p.get("investment", 0)) / 2, 1)


def build_time_series(messages, bin_days=None):
    """Relationship replay data. Auto-picks weekly / biweekly / monthly bins."""
    if not messages:
        return {"bin_days": 7, "points": [], "annotations": []}
    start = messages[0]["timestamp"]
    end = messages[-1]["timestamp"]
    if bin_days is None:
        bin_days = pick_bin_days(start, end)
    points = []
    cur = start
    while cur <= end:
        nxt = cur + bin_days * 86400
        win = [m for m in messages if cur <= m["timestamp"] < nxt]
        feat = window_features(win)
        if feat:
            feat["start"] = datetime.fromtimestamp(cur).strftime("%Y-%m-%d")
            feat["end"] = datetime.fromtimestamp(min(nxt - 1, end)).strftime("%Y-%m-%d")
            feat["mid_ts"] = int((cur + min(nxt, end)) / 2)
            points.append(feat)
        cur = nxt

    annotations = []
    if points:
        # Peak pursuit / peak mutuality / coldest week / largest drop.
        peak_pursuit = max(points, key=lambda p: p["pursuit"])
        peak_sync = max(points, key=lambda p: p["sync"])
        coldest = min(points, key=lambda p: p["warmth"])
        annotations.extend([
            {"date": peak_pursuit["start"], "type": "peak_pursuit", "label": "Peak pursuit", "metric": peak_pursuit["pursuit"],
             "why": "You carried the conversational ball most strongly here."},
            {"date": peak_sync["start"], "type": "peak_sync", "label": "Best sync", "metric": peak_sync["sync"],
             "why": "The language rhythm and turn-taking looked most mutual here."},
            {"date": coldest["start"], "type": "coldest_window", "label": "Coldest stretch", "metric": coldest["warmth"],
             "why": "Lowest emotional warmth in the time series."},
        ])
        biggest_drop = None
        for a, b in zip(points, points[1:]):
            drop = b["warmth"] - a["warmth"]
            if biggest_drop is None or drop < biggest_drop[0]:
                biggest_drop = (drop, a, b)
        if biggest_drop and biggest_drop[0] < -0.25:
            annotations.append({
                "date": biggest_drop[2]["start"], "type": "warmth_drop",
                "label": "Temperature break", "metric": round(biggest_drop[0], 3),
                "why": f"Warmth dropped sharply from {biggest_drop[1]['start']} to {biggest_drop[2]['start']}."
            })

    finalize_time_series(points)
    return {"bin_days": bin_days, "points": points, "annotations": annotations}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--relationship-status", choices=["ongoing", "ended", "pursuing"], default="ongoing",
                    help="Used to label recent-vs-final-window stats. The skill should ask the user.")
    ap.add_argument("--until", help="End date YYYY-MM-DD — drop messages after this (for ended-relationship post-mortems)")
    args = ap.parse_args()

    data = load_messages(args.input)
    messages = [m for m in data.get("messages", []) if m["sender"] in ("me", "them")]
    if args.until:
        cutoff_ts = int(datetime.strptime(args.until, "%Y-%m-%d").timestamp()) + 86400 - 1
        messages = [m for m in messages if m["timestamp"] <= cutoff_ts]
    contact = data.get("contact_display", "them")
    if not messages:
        print(json.dumps({"error": "No messages"})); sys.exit(1)

    txt = text_messages(messages)
    my_txt = [m for m in txt if m["sender"] == "me"]
    their_txt = [m for m in txt if m["sender"] == "them"]
    total = len(messages)
    my_n = sum(1 for m in messages if m["sender"] == "me")
    their_n = total - my_n

    ts = [m["timestamp"] for m in messages]
    d0, d1 = min(ts), max(ts)
    total_days = max((d1 - d0) // 86400, 1)
    active_days = len({datetime.fromtimestamp(t).strftime("%Y-%m-%d") for t in ts})

    def avg_words(ms):
        return round(sum(len(tokens(m["content"])) for m in ms) / len(ms), 1) if ms else 0
    def avg_chars(ms):
        return round(sum(len(m["content"]) for m in ms) / len(ms), 1) if ms else 0

    my_w, their_w = avg_words(my_txt), avg_words(their_txt)
    length_symmetry = round(min(my_w, their_w) / max(my_w, their_w), 3) if my_w and their_w else 0.0

    sess = sessions(messages)
    my_starts = sum(1 for c in sess if c[0]["sender"] == "me")
    their_starts = sum(1 for c in sess if c[0]["sender"] == "them")
    my_ends = sum(1 for c in sess if c[-1]["sender"] == "me")
    their_ends = sum(1 for c in sess if c[-1]["sender"] == "them")

    mine_lat, theirs_lat = reply_latencies(messages)
    my_med = percentile(mine_lat, 0.5)
    their_med = percentile(theirs_lat, 0.5)

    def q_rate(ms):
        return round(sum(1 for m in ms if "?" in m["content"]) / len(ms), 3) if ms else 0.0

    dbl, streak = double_texting(messages)
    unans = unanswered(messages)

    # affect
    def affect_counts(ms):
        pos = neg = 0
        for m in ms:
            low = m["content"].lower()
            pos += count_lex(low, POSITIVE_WORDS)
            neg += count_lex(low, NEGATIVE_WORDS)
        return pos, neg
    my_pos, my_neg = affect_counts(my_txt)
    their_pos, their_neg = affect_counts(their_txt)
    slope, trend = valence_trend(txt)

    # we-talk (first person plural per 1k tokens)
    WE = {"we", "us", "our", "ours", "ourselves"}
    def we_per_1k(ms):
        toks = [w for m in ms for w in tokens(m["content"])]
        if not toks:
            return 0.0
        return round(1000 * sum(1 for w in toks if w in WE) / len(toks), 2)

    # linguistic extras
    def lex_counts(ms, lex):
        return sum(count_lex(m["content"].lower(), lex) for m in ms)

    active_hours = defaultdict(int)
    for t in ts:
        active_hours[str(datetime.fromtimestamp(t).hour)] += 1
    daily = defaultdict(int)
    for t in ts:
        daily[datetime.fromtimestamp(t).strftime("%Y-%m-%d")] += 1
    daily_trend = [{"date": k, "count": v} for k, v in sorted(daily.items())[-90:]]
    dvals = list(daily.values())
    if len(dvals) >= 2:
        mean_d = sum(dvals) / len(dvals)
        var = sum((v - mean_d) ** 2 for v in dvals) / len(dvals)
        density_cv = round(math.sqrt(var) / mean_d, 3) if mean_d else 0.0
    else:
        density_cv = 0.0
    late = {"me": 0, "them": 0}
    for m in messages:
        if 0 <= datetime.fromtimestamp(m["timestamp"]).hour < 4:
            late[m["sender"]] += 1

    def gn(ms, words):
        return sum(1 for m in ms if any(w in m["content"].lower() for w in words))

    stats = {
        "contact": contact,
        "platform": "imessage",
        "relationship_status": args.relationship_status,
        "basic": {
            "total_messages": total, "my_messages": my_n, "their_messages": their_n,
            "my_ratio": round(my_n / total, 3), "their_ratio": round(their_n / total, 3),
            "date_range": [datetime.fromtimestamp(d0).strftime("%Y-%m-%d"),
                           datetime.fromtimestamp(d1).strftime("%Y-%m-%d")],
            "total_days": total_days, "active_days": active_days,
            "avg_daily_active": round(total / active_days, 1),
        },
        "volume": {
            "my_avg_words": my_w, "their_avg_words": their_w,
            "my_avg_chars": avg_chars(my_txt), "their_avg_chars": avg_chars(their_txt),
            "length_symmetry": length_symmetry,
        },
        "initiation": {
            "my_starts": my_starts, "their_starts": their_starts,
            "my_start_ratio": round(my_starts / max(my_starts + their_starts, 1), 3),
            "my_ends": my_ends, "their_ends": their_ends,
            "my_end_ratio": round(my_ends / max(my_ends + their_ends, 1), 3),
            "sessions": len(sess),
        },
        "responsiveness": {
            "my_median_sec": round(my_med), "their_median_sec": round(their_med),
            "my_p90_sec": round(percentile(mine_lat, 0.9)),
            "their_p90_sec": round(percentile(theirs_lat, 0.9)),
            "my_median_human": fmt_duration(my_med), "their_median_human": fmt_duration(their_med),
            "latency_asymmetry": round(their_med / max(my_med, 1), 2),
            "my_question_rate": q_rate(my_txt), "their_question_rate": q_rate(their_txt),
        },
        "reciprocity": {
            "turn_taking_balance": turn_taking(messages),
            "my_double_text_rate": round(dbl["me"] / max(len(sess), 1), 3),
            "their_double_text_rate": round(dbl["them"] / max(len(sess), 1), 3),
            "my_double_texts": dbl["me"], "their_double_texts": dbl["them"],
            "my_max_streak": streak["me"], "their_max_streak": streak["them"],
            "my_unanswered": unans["me"], "their_unanswered": unans["them"],
        },
        "lsm": lsm(txt),
        "we_talk": {"my_we_per_1k": we_per_1k(my_txt), "their_we_per_1k": we_per_1k(their_txt)},
        "affect": {
            "my_positive": my_pos, "their_positive": their_pos,
            "my_negative": my_neg, "their_negative": their_neg,
            "my_pos_ratio": round(my_pos / max(my_pos + my_neg, 1), 3),
            "their_pos_ratio": round(their_pos / max(their_pos + their_neg, 1), 3),
            "my_enthusiasm": enthusiasm_score(my_txt),
            "their_enthusiasm": enthusiasm_score(their_txt),
            "valence_slope_per_1k": slope, "valence_trend": trend,
        },
        "engagement": {
            "goodnight": {"me": gn(my_txt, GOODNIGHT_WORDS), "them": gn(their_txt, GOODNIGHT_WORDS)},
            "goodmorning": {"me": gn(my_txt, GOODMORNING_WORDS), "them": gn(their_txt, GOODMORNING_WORDS)},
            "tapbacks": tapbacks(messages),
            "read_receipts": read_receipts(messages),
            "late_night": {"me": late["me"], "them": late["them"]},
        },
        "temporal": {
            "active_hours": dict(active_hours), "daily_trend": daily_trend,
            "density_cv": density_cv,
        },
        "linguistic_extra": {
            "hedging": {"me": lex_counts(my_txt, HEDGING_WORDS), "them": lex_counts(their_txt, HEDGING_WORDS)},
            "conditional": {"me": lex_counts(my_txt, CONDITIONAL_MARKERS), "them": lex_counts(their_txt, CONDITIONAL_MARKERS)},
            "dry_replies": {
                "me": sum(1 for m in my_txt if m["content"].strip().lower().rstrip("!.") in DRY_WORDS),
                "them": sum(1 for m in their_txt if m["content"].strip().lower().rstrip("!.") in DRY_WORDS),
            },
        },
    }
    stats["scores"] = compute_scores(stats)
    stats["scores"]["simp_index"] = stats["scores"]["pursuit_index"]
    stats["scores"]["loved_index"] = stats["scores"]["investment_index"]
    inv = stats["scores"]["investment_index"]
    stats["scores"]["cold_index"] = max(5, min(95, int((100 - inv) * 0.32 + 16)))
    stats["time_series"] = build_time_series(messages)

    # Window snapshot: call it "recent 30 days" only for ongoing/pursuing.
    # For ended relationships this exact same slice is named "final month".
    cutoff = d1 - 30 * 86400
    window = [m for m in messages if m["timestamp"] >= cutoff]
    key = "recent_30d" if args.relationship_status in ("ongoing", "pursuing") else "final_month"
    stats["recent_30d"] = None
    stats["final_month"] = None
    if window:
        r_txt = text_messages(window)
        r_sess = sessions(window)
        r_me = sum(1 for m in window if m["sender"] == "me")
        stats[key] = {
            "label": "last 30 days" if key == "recent_30d" else "final month before the cutoff",
            "total_messages": len(window),
            "my_ratio": round(r_me / len(window), 3),
            "my_start_ratio": round(sum(1 for c in r_sess if c[0]["sender"] == "me") / max(len(r_sess), 1), 3),
            "lsm_overall": lsm(r_txt)["overall"],
            "valence_trend": valence_trend(r_txt)[1],
        }

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    sc = stats["scores"]
    print(f"[+] Done: pursuit={sc['pursuit_index']} investment={sc['investment_index']} "
          f"sync={sc['sync_index']} (LSM={stats['lsm']['overall']})", file=sys.stderr)
    print(json.dumps({"status": "ok", "scores": sc, "lsm": stats["lsm"]["overall"]}))


if __name__ == "__main__":
    main()
