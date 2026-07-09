# analysis.json Schema

Full structure of the AI analysis result. Save to `data/analysis.json` after
Step 7 completes.

---

## Score Derivation Rules

Before writing any of the three score families below, **you must first read
the corresponding fields from `data/stats.json`**, derive from the numbers,
then correct with textual evidence. Never write a number from vibes.

### Symmetry score (`symmetry_score`, 0–10)

Read from `stats.json` and compute the weighted score:

```
symmetry_score = round(
  (1 - me_initiation_ratio) * 3.0      +  // initiation share: more me = lower (weight 0.3)
  reply_balance_score * 2.0             +  // reply-speed gap: bigger gap = lower (weight 0.2)
  repair_balance_score * 3.0            +  // repair initiations: lopsided = lower (weight 0.3)
  message_ratio_balance * 2.0              // message volume: far from 50/50 = lower (weight 0.2)
, 1)

// reply_balance_score = max(0, 1 - abs(me_avg_reply_sec - them_avg_reply_sec) / 86400)
// repair_balance_score = them_repair_count / (me_repair_count + them_repair_count + 1)
// message_ratio_balance = 1 - abs(me_ratio - 0.5) * 2
```

**The output must state the derivation**: "Symmetry 4/10, based on: you
initiate 72% of conversations, average reply-time gap 4.2 hours, repair
initiations 7:1, message volume 65:35."

### Sternberg triangle (`passion` / `intimacy` / `commitment`, each 0–100)

Each dimension is a **count of textual signals**, not a feeling.

| Dimension | Countable signals | Full marks |
|---|---|---|
| Passion | wanting to meet up, "miss you / can't stop thinking about you", pet-name density, physical/desire language | 10+ signals → 90+ |
| Intimacy | vulnerability shares (that got held), deep emotional confiding, callbacks to shared memories, mutual support events | 10+ signals → 90+ |
| Commitment | future plans with concrete time/place, showing up after crises, "we" followed by actual actions | 6+ signals → 90+ |

**List the actual counted quotes** — a bare number is not acceptable.

### Gottman ratio (`positive_negative_ratio`)

**Read `positive_emotion_count` and `negative_emotion_count` from `stats.json`
first** for the base ratio. Then correct edge cases the lexicon can't see:

- "fine": during a freeze-out → negative; casual "sounds fine" → skip
- "whatever": after a rejected emotional bid → negative; as filler → skip
- "k" / "ok 👍": as a wall after conflict → negative (stonewalling); as logistics → skip
- Sarcasm: positive words in a contemptuous context → negative (contempt)

**Output format**: "Gottman ratio 2.3:1 (lexicon base 2.8, text correction
−0.5 — reason: 3 sarcastic 'sure's counted as contempt)"

---

## Nullable Field Rules

The following fields may output `null` — and must, when evidence is thin.
**Never force an inference for completeness.**

Use this structure instead of bare `null`, preserving the observable signals:

```json
{
  "value": null,
  "evidence_level": "insufficient",
  "reason": "specific reason the evidence falls short",
  "observable_signals": ["what CAN be observed 1", "signal 2"]
}
```

| Field | Output null when |
|---|---|
| `partner_attachment` | Fewer than 80 text messages from them, or patterns too mixed to classify |
| `core_fear` | No clear trigger-context → defense-response pair identified |
| `trauma_bonding` | No co-occurrence of pain episodes and increased clinging |
| `future_faking` | No future-promise language in the chat |
| `fatal_mistake` | No clear self-worth-eroding behavior found |
| `advancement_path` | Relationship type is "Dead on arrival" or "Just friends" |
| `pursue_distance_loop` | No representative pursue-withdraw scene found |

---

## Full JSON Schema

```json
{
  "relationship_type": "One-sided devotion",
  "relationship_label": "Heavily one-sided investment — time to seriously assess what this is giving you",
  "relationship_trend": "Cooling off",

  "relationship_stage": {
    "stage": "DTR threshold",
    "stage_description": "The emotional depth is already at couple level; the only thing missing is the conversation that names it.",
    "is_situationship": true,
    "situationship_evidence": "Pet names both ways, physical intimacy confirmed, but the relationship has never been defined",
    "stage_risk": "Prolonged ambiguity feeds the anxious partner's pursue-withdraw spiral",
    "advancement_path": "One clear, low-pressure DTR conversation — a statement of what you want, not an interrogation"
  },

  "emotional_asymmetry": {
    "symmetry_score": 4,
    "symmetry_derivation": "You initiate 72% of conversations; average reply-time gap 4.2 hours; repair initiations 7:1; message volume 65:35",
    "anchor_person": "me",
    "anchor_description": "The user is clearly the heavier investor; the other person is watching and weighing",
    "conflict_pattern": "In conflict, the user chases; the other person goes silent or withdraws",
    "power_dynamics": "Topic initiations: you XX vs them XX; topic kills: you XX vs them XX",
    "key_turning_point": {
      "date": "YYYY-MM-DD",
      "event": "After the argument about X, their reply speed fell off a cliff — minutes became days"
    }
  },

  "personality_portrait": {
    "user": {
      "core_traits": ["all-in enthusiasm", "emotionally sensitive", "boundary-blind"],
      "defense_mechanisms": [
        {
          "type": "Message flooding",
          "trigger": "When they feel the other person going distant",
          "evidence": "\"you good?\" \"hello?\" \"did I do something?\" — triple text in 40 minutes",
          "real_meaning": "Burying the fear under volume — which is exactly what makes an avoidant partner retreat further"
        }
      ],
      "core_fear": {
        "value": "Fear of Abandonment",
        "evidence_level": "high",
        "evidence": "Constant \"you still there?\" check-ins; chases every slow reply; pattern is consistent"
      },
      "core_needs": "Being chosen, and certainty",
      "needs_behavior_map": [
        {
          "behavior": "Keeps texting into silence",
          "need": "Needs proof the other person — and the relationship — is still there",
          "decode": "Anxious attachment hyperactivation strategy"
        }
      ],
      "trust_architecture": "Trust, once built, is solid — but requires continuous consistency from the other side to maintain",
      "big_five_sketch": {
        "conscientiousness": "medium",
        "neuroticism": "high — visible mood swings, hypersensitive to the other person's micro-shifts",
        "agreeableness": "high — accommodates, struggles to voice displeasure",
        "openness": "medium",
        "extraversion": "high — initiates constantly, fills silence with words and feelings"
      }
    },
    "partner": {
      "core_traits": ["clear-eyed and rational", "self-protective", "fiercely independent"],
      "defense_mechanisms": [
        {
          "type": "Protective withdrawal",
          "trigger": "When the relationship threatens their independence or plans",
          "evidence": "\"we're not right for each other\" / \"this was a mistake from the start\"",
          "real_meaning": "Self-protection while hurting — note they usually re-initiate contact afterward"
        }
      ],
      "core_fear": {
        "value": null,
        "evidence_level": "insufficient",
        "reason": "Protective withdrawal is observed, but engulfment vs. inadequacy signals are mixed; cannot classify reliably",
        "observable_signals": ["vanishes right when things heat up", "leads with career/independence"]
      },
      "core_needs": "Exclusivity and certainty",
      "needs_behavior_map": [
        {
          "behavior": "Brings up career / \"can't afford distractions right now\"",
          "need": "Preserving self-worth and independence",
          "decode": "Testing whether this relationship is worth surrendering some control for"
        }
      ],
      "trust_architecture": "Slow to trust, but invests deeply once trust lands",
      "big_five_sketch": {
        "conscientiousness": "high — ambitious, clear life plan",
        "neuroticism": "medium-high — composed outside, intricate inside",
        "agreeableness": "medium",
        "openness": "medium",
        "extraversion": "medium — boundaried, selectively open"
      }
    }
  },

  "language_patterns": {
    "pronoun_we_ratio": "\"we/us\" appears ~XX times total",
    "hedging_density": "high — they lean on \"maybe / I guess / idk\"",
    "future_orientation": "vague-leaning — future talk exists, but almost none of it lands as concrete plans",
    "emotional_valence_ratio": "user positive:negative ≈ 3:1; them ≈ 2:1",
    "conditional_density": "high — they frequently gate with conditionals",
    "key_linguistic_finding": "They said \"I could really fall for you\" and \"we're not right for each other\" within the same week"
  },

  "sternberg": {
    "passion": 70,
    "passion_signals": ["\"I miss you\" x8", "high pet-name density", "3 physical-closeness references"],
    "intimacy": 40,
    "intimacy_signals": ["2 vulnerability shares (family)", "held once", "3 shared-memory callbacks"],
    "commitment": 20,
    "commitment_signals": ["\"someday\" x5 with zero concrete plans", "showed up after crisis once"],
    "love_type": "Romantic Love"
  },

  "gottman": {
    "positive_negative_ratio": 2.3,
    "ratio_derivation": "lexicon base 2.8, text correction −0.5 (3 sarcastic \"sure\"s counted as contempt)",
    "horsemen_detected": ["Contempt", "Stonewalling"],
    "risk_level": "high",
    "repair_attempts": {
      "who_initiates": "me",
      "method": "sends a meme / changes the subject",
      "partner_response": "stays cold, refuses the repair",
      "success_rate": "about 2/5 — low repair resilience"
    }
  },

  "personality": {
    "user_attachment": "Anxious-Preoccupied",
    "partner_attachment": {
      "value": "Fearful-Avoidant",
      "evidence_level": "medium",
      "reason": "Both high-anxiety and high-avoidance signals present; 2 anomalous stretches unexplained",
      "observable_signals": ["hot and cold", "approaches then distances", "unsends emotional messages"]
    },
    "pursue_distance_cycle": true,
    "pursue_distance_loop": {
      "trigger": "I said \"you've been really dry lately\" — tripping their engulfment fear",
      "retreat": "They stopped replying and disappeared for two days",
      "escalation": "I sent 5 messages asking what was wrong",
      "deterioration": "After this loop, their average reply time went from 2 hours to a full day"
    },
    "emotional_availability": {
      "level": "low",
      "evidence": "When I open up, they reply \"damn that sucks\" or pivot to advice — never once sat with it",
      "risk_note": "Their emotional channel is essentially closed; continued heavy investment buys disappointment"
    },
    "user_communication": "Emoter + accommodator",
    "partner_communication": "Logistician + defensive-open",
    "user_love_language": "Words of Affirmation",
    "partner_love_language": "Quality Time",
    "love_language_mismatch": true
  },

  "danger_warnings": [
    {
      "type": "Intermittent Reinforcement",
      "level": "moderate",
      "trigger_met": {
        "quantitative": "Last 30 days: user initiation 78%, their repairs 0, their message-density CV 0.82 (highly uneven)",
        "textual": "User decoded crumbs 3 times (\"she replied today, that means something right?\"); 7 triple-text-into-silence events"
      },
      "evidence": "They surface warmly every 3–5 days and are otherwise unreachable"
    }
  ],

  "strategist": {
    "core_problem": "You're anxious, they're fearful-avoidant, and you're deep in a pursue-withdraw loop",
    "stop_doing": [
      {
        "action": "Stop sending multiple unanswered messages in a row",
        "reason": "Volume reads as pressure to an avoidant partner and triggers protective withdrawal",
        "quote": "\"you good?\" \"hello?\" \"did I do something?\" — you sent three; they vanished for two days"
      }
    ],
    "start_doing": [
      {
        "action": "End on a high note and leave space — let them come to you",
        "timing": "After their next initiation, or after 5 full days of no contact",
        "reason": "Fearful-avoidants need to feel that closeness is THEIR choice",
        "script": "Share one genuinely fun thing, no question mark at the end, and let the conversation land"
      }
    ],
    "roadmap": "Next two weeks: cut initiation frequency, watch whether they step forward.",
    "walkaway_point": {
      "timeframe": "2 weeks",
      "trigger": "Another 3+ day left-on-read, or zero initiations from them while you run the strategy",
      "reason": "Past this point the cost of investing exceeds any possible return"
    }
  },

  "key_findings": [
    {
      "title": "Finding 1 title",
      "quote": "original message quote",
      "analysis": "the read"
    }
  ],

  "simp_description": "Statistical description of one-sided investment (if severe asymmetry exists, say it here plainly)",
  "love_description": "Statistical description of being-loved signals",
  "verdict": "Overall verdict (2-3 sentences, witty but genuinely insightful)"
}
```
