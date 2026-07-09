# Risk Signal Definitions

This file defines Module C's 7 high-risk signals and their **dual-threshold
trigger mechanism**.

## Trigger Principle

**A highlighted warning fires only when BOTH kinds of evidence are met:**

- **Quantitative condition**: computable metrics from `data/stats.json`
- **Textual condition**: verbatim patterns from `data/chat_history.txt`

Neither alone is enough. Numbers alone can be normal enthusiasm; a couple of
quotes alone can be a misread.

If either condition fails, downgrade to an **"observation note"** (mentioned
in the report, not highlighted).

---

## C1. Gaslighting

**Trigger conditions:**

| Quantitative | Textual |
|---|---|
| Their unsent-message count ≥ 5, clustered right after heated exchanges | Their messages contain "I never said that," "you're remembering it wrong," "you're too sensitive," "you're overreacting," "you're being crazy" ≥ 2 times |

**Signals:**
- Denying things that happened: "I literally never said that"
- Attacking memory/perception: "you're remembering it wrong" / "you're too sensitive"
- Making the user doubt their own judgment: "you're overthinking this"
- Re-labeling the user's emotions: "you're being dramatic"

---

## C2. Love Bombing

**Trigger conditions:**

| Quantitative | Textual |
|---|---|
| In the first 14 days, they initiate > 60% of conversations AND daily volume > 2× the whole-history average | Dense early declarations — "I've never felt like this before," "you're not like anyone I've met," "I only want you" — ≥ 3 within < 7 days |

**Signals:**
- Extremely dense praise and promises very early
- Rushing an "us against the world" exclusivity
- Warning: often the opening act for later control

---

## C3. Intermittent Reinforcement (breadcrumbing)

**Trigger conditions:**

| Quantitative | Textual |
|---|---|
| Last 30 days: coefficient of variation of their daily message count > 0.6 (highly uneven) AND they initiated ≤ 3 conversations | User's messages show compulsive decoding ≥ 2 times: "she actually replied today," "that means something right?", "that one night she was so sweet" |

**Signals:**
- Hot one day, gone for four — no pattern
- Occasional warmth makes you value them more (slot-machine psychology:
  uncertainty is what makes it addictive)

---

## C4. Idealize–Devalue–Discard Cycle

**Trigger conditions:**

| Quantitative | Textual |
|---|---|
| Gottman positive:negative ratio > 4:1 early, < 2:1 mid, AND < 1:1 in the last 30 days (three-phase downtrend) | Clear idealizing quotes (early) and devaluing/critical quotes (mid/late), both from the same person |

**Signals:**
- Puts you on a pedestal at the start
- Then the nitpicking, the criticism, the hot-and-cold
- Then sudden coldness or a manufactured exit

---

## C5. Future Faking

**Trigger conditions:**

| Quantitative | Textual |
|---|---|
| ≥ 5 messages with "someday / eventually / when things calm down / we should totally," but ≤ 1 future plan with a concrete time and place (vague:concrete ratio ≥ 5:1) | None of the future promises ever get followed up or actually happen in later messages |

> If the chat contains no future-promise language at all, output `null` — do not trigger.

**Signals:**
- Big talk about trips, meeting friends, "next summer" — nothing ever booked
- Future promises used to keep the present exactly as it is

---

## C6. Limerence (Dorothy Tennov, 1979)

**Trigger conditions (strictest — highest bar of any warning):**

| Quantitative | Textual |
|---|---|
| **All of**: ① last 30 days user initiation > 75%; ② their repair initiations = 0; ③ user sent 3+ consecutive unanswered messages ≥ 5 separate times | **Both of**: ① user shows compulsive decoding ≥ 2 times; ② user explicitly regulates their mood by the other's replies (e.g., "when you don't text back my whole day is ruined") |

> ⚠️ When triggered this MUST be highlighted on its own and can never be
> downgraded. This is the tool's highest-priority warning.

**Signals:**
- Compulsive, uncontrollable thinking about the person
- Every neutral act gets decoded as a hidden signal
- The user's entire mood is regulated by the other person's responsiveness
- Note: limerence is not love — it is a compulsive psychological state that
  needs to be seen clearly

---

## C7. Trauma Bonding

**Trigger conditions:**

| Quantitative | Textual |
|---|---|
| ≥ 3 freeze-outs (>24h silence), AND after each one, message density rebounds within 72h to over 130% of the pre-freeze level (pain → surge pattern) | Quotes like "every fight somehow makes us closer" or "they treat me badly but I can't leave" ≥ 1 time |

> If pain episodes and increased clinging never co-occur, output `null` — do not trigger.

**Signals:**
- The relationship contains real, repeated pain
- Yet the pain makes it harder to leave, not easier
- Tell-tale quote: "every time we fight it gets more intense after"

---

## Additional observation notes (report-only, never highlighted warnings)

These American-texting patterns are worth noting when present, but are
observations, not clinical warnings:

- **Ghosting risk**: their reply latency and initiation rate both trending
  toward zero over the last 2–3 weeks while the user's stays constant
- **Left on read as punishment**: read receipts on, `read_at` present, and
  read-to-reply gaps spike specifically after the user expresses needs
- **The 2am-only pattern**: their initiations cluster after midnight with
  minimal daytime presence — evaluate what the relationship is actually for

---

## Downgrade Rule

If a signal meets the quantitative condition but not the textual one (or vice
versa), do not highlight. Output an observation note instead:

```json
{
  "type": "Intermittent Reinforcement",
  "level": "observation",
  "trigger_status": {
    "quantitative": "met (their message-density CV 0.71)",
    "textual": "not met (no compulsive-decoding quotes found)"
  },
  "note": "The statistical signal exists, but the text shows no clear obsession/dependency language. Listed as an observation, not a high-risk warning."
}
```
