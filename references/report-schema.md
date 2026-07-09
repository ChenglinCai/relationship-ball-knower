# `analysis.json` Schema — Relationship Ball Knower

Write `data/analysis.json` in this structure after reading:

- `data/stats.json`
- `data/chat_history.txt`
- `references/analysis-framework.md`
- `references/strategist-guide.md`

The new report is time-series first: it needs a **relationship replay** and
annotated turning points, not just a static diagnosis.

## Scoring discipline

Numbers must derive from `stats.json`. Never invent scores from vibes.

- Use `scores.pursuit_index`, `scores.investment_index`, `scores.sync_index` as
  the report's three hero numbers.
- Use `time_series.points` for temporal claims.
- Use `time_series.annotations` as candidates, then add semantic annotations
  from quotes.
- For ended relationships, use `final_month`; do not call it "recent 30 days."

## Nullable rule

If evidence is thin, write a structured uncertainty object:

```json
{
  "value": null,
  "confidence": "low",
  "reason": "why it cannot be called",
  "observable_signals": ["what can be seen"]
}
```

## Full schema

```json
{
  "relationship_status": "ongoing | ended | pursuing",
  "title": "A short title for the relationship arc",
  "one_sentence_verdict": "The whole relationship in one sentence.",
  "overall_verdict": "2-4 paragraphs: reflective, tender, exact.",

  "score_interpretation": {
    "pursuit": {
      "score": 72,
      "read": "You were carrying most of the ball.",
      "derivation": "From stats.scores.pursuit_index, message share, initiation, latency asymmetry, double-texting."
    },
    "investment": {
      "score": 44,
      "read": "They gave warmth intermittently, not structure.",
      "derivation": "From stats.scores.investment_index, initiation, question rate, tapbacks, reply speed."
    },
    "sync": {
      "score": 67,
      "read": "There was real rhythm when both people were present.",
      "derivation": "From LSM, turn-taking, latency symmetry, length symmetry."
    }
  },

  "relationship_timeline": {
    "headline": "The arc in plain English.",
    "turning_point": {
      "date": "YYYY-MM-DD",
      "label": "Temperature break",
      "numeric_evidence": "Warmth fell from X to Y; investment dropped; latency rose.",
      "textual_evidence": "Quote(s) that explain the shift.",
      "interpretation": "What this moment meant."
    },
    "chapters": [
      {
        "range": ["YYYY-MM-DD", "YYYY-MM-DD"],
        "title": "Chapter title",
        "narrative": "Touching relationship-story paragraph.",
        "metrics": ["sync rose to 82", "they initiated 48%", "warmth +0.6"],
        "quotes": [
          {"date": "YYYY-MM-DD", "speaker": "me|them", "text": "quote", "why_it_matters": "why"}
        ]
      }
    ],
    "event_annotations": [
      {
        "date": "YYYY-MM-DD",
        "type": "peak_sync | peak_pursuit | warmth_drop | first_vulnerability | disappearance | repair | dtr_pressure | ending",
        "label": "Short label for the chart",
        "description": "What happened and why it matters",
        "quote": "optional quote"
      }
    ]
  },

  "investment_model": {
    "satisfaction": {"score": 0, "read": "", "evidence": ""},
    "alternatives": {"score": 0, "read": "", "evidence": ""},
    "investment": {"score": 0, "read": "", "evidence": ""},
    "commitment": {"score": 0, "read": "", "evidence": ""},
    "model_read": "Rusbult-model summary: why this relationship had/has staying power or not."
  },

  "attachment_dynamics": {
    "user": {
      "anxiety": 0,
      "avoidance": 0,
      "style": "secure-ish | anxious-preoccupied | dismissive-avoidant | fearful-avoidant | uncertain",
      "evidence": ["quote/stat 1", "quote/stat 2"]
    },
    "partner": {
      "anxiety": 0,
      "avoidance": 0,
      "style": "secure-ish | anxious-preoccupied | dismissive-avoidant | fearful-avoidant | uncertain",
      "evidence": ["quote/stat 1", "quote/stat 2"]
    },
    "dyadic_loop": "How the two styles interact.",
    "confidence": "low | medium | high"
  },

  "responsiveness_and_intimacy": {
    "responsiveness_grade": "high | medium | low | mixed",
    "vulnerability_bids": [
      {
        "date": "YYYY-MM-DD",
        "bid": "quote",
        "response": "quote/description",
        "read": "held / deflected / missed / repaired"
      }
    ],
    "intimacy_process_read": "Reis & Shaver style read."
  },

  "synchrony_and_coregulation": {
    "lsm_read": "Interpret LSM and sync over time.",
    "emotion_dynamics_read": "Interpret warmth, volatility, AR(1), and intensity_delta.",
    "who_carries_the_ball": "Use intensity_delta: who drove the tempo and when."
  },

  "social_penetration": {
    "depth_level": "logistics | playful identity | feelings | vulnerability | life integration",
    "depth_read": "How deep the relationship actually got.",
    "evidence": ["quote/stat 1", "quote/stat 2"]
  },

  "clinical_read": {
    "pattern_name": "Memorable clinical pattern label",
    "formulation": "The mechanism in 1-2 paragraphs.",
    "what_the_user_may_be_repeating": "Pattern carried into/from other relationships.",
    "what_the_partner_may_have_been_protecting": "Hypothesis, not accusation."
  },

  "prescription": {
    "for_status": "ongoing | ended | pursuing",
    "stop_doing": [
      {"action": "", "why": "", "quote_or_stat": ""}
    ],
    "start_doing": [
      {"action": "", "why": "", "script": ""}
    ],
    "experiment": {
      "name": "Two-week pacing experiment / closure ritual / DTR script",
      "steps": ["step 1", "step 2", "step 3"],
      "success_condition": "what would count as healthy movement",
      "exit_condition": "what means stop investing"
    },
    "closing_note": "Clinical but entertaining final note."
  },

  "citations": [
    "Rusbult (1980)",
    "Brennan, Clark & Shaver (1998)",
    "Reis & Shaver (1988)",
    "Ireland & Pennebaker (2010)",
    "Karan, Rosenthal & Robbins (2018)"
  ]
}
```
