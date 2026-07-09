# Relationship Ball Knower Analysis Framework

This framework is organized around **longitudinal relationship science** and
**dyadic communication**: how interaction patterns evolve over time, who
regulates whom, when warmth changes regime, and what the relationship's
narrative arc feels like in replay.

Use these frameworks as lenses, not labels. Every interpretation must be tied
to both:

1. **Numbers** from `data/stats.json`, especially `time_series`.
2. **Quotes** from `data/chat_history.txt`.

## Academic lenses to cite

- **Investment Model** — satisfaction, alternatives, investment, commitment
  (Rusbult, 1980; Rusbult, Martz & Agnew, 1998).
- **Adult attachment dimensions** — anxiety × avoidance, not just categories
  (Brennan, Clark & Shaver, 1998; Fraley, Waller & Brennan, 2000).
- **Perceived partner responsiveness** — intimacy grows when disclosure is met
  with understanding, validation, and care (Reis & Shaver, 1988; Reis, Clark &
  Holmes, 2004).
- **Linguistic Style Matching / communication accommodation** — partners often
  become more aligned as relationships form; romantic text-message studies show
  linguistic alignment can rise over time and level off (Ireland & Pennebaker,
  2010; Moulder et al., 2021).
- **We-talk** — first-person plural language predicts relationship functioning
  in meta-analysis (Karan, Rosenthal & Robbins, 2018).
- **Emotional coregulation / emotion dynamics** — close relationships are
  temporal interpersonal emotion systems; synchrony, volatility, and lagged
  influence matter (Butler, 2011; Lougheed & Hollenstein, 2018).
- **Relational turbulence** — transitions create instability and changing
  communication patterns (Solomon & Knobloch).
- **Gottman** — positive/negative interaction balance, repair attempts, and
  destructive conflict patterns.
- **Social Penetration Theory** — intimacy develops through breadth and depth
  of self-disclosure (Altman & Taylor, 1973).
- **Principle of least interest** — the less-invested partner often holds more
  relational power (Waller, 1938).

---

## Module 1 — Quantitative readout first

Summarize the hard numbers before interpreting:

- `scores.pursuit_index`: how much the user carries / chases.
- `scores.investment_index`: how much the other person gives back.
- `scores.sync_index`: mutual rhythm from LSM, turn-taking, latency symmetry,
  and message-length symmetry.
- `lsm.overall`: linguistic style matching.
- `we_talk`: shared-identity language.
- `responsiveness`: reply latency percentiles and question rates.
- `time_series.points`: weekly dynamics — warmth, sync, pursuit, investment,
  intensity_delta, volatility, emotion_ar1.
- `time_series.annotations`: automatic story beats.

Relationship status controls language:

- `ongoing`: discuss the **recent 30 days**.
- `pursuing`: discuss the **recent 30 days** as pursuit momentum.
- `ended`: do **not** say "recent 30 days"; call it the **final month**.

---

## Module 2 — Time-series relationship replay

This is the signature feature. Treat the relationship like a match replay or a
stock chart with annotations.

Use weekly points to narrate:

1. **Opening tone** — who initiated, warmth, early sync.
2. **Acceleration** — increasing volume, faster replies, higher sync, more
   questions, more "we/us."
3. **Peak mutuality** — highest sync/investment, warmest stretch.
4. **Turbulence** — rising volatility, emotion persistence (`emotion_ar1`),
   sharp warmth drops, pursuit spikes, unanswered bids.
5. **Regime shift** — the biggest persistent change in warmth, investment, or
   latency: "the chart changes character here."
6. **Final/current state** — for ongoing/pursuing, the recent direction; for
   ended, the final month as the relationship's closing act.

Generate `relationship_timeline` in `analysis.json`:

- `chapters`: 3–6 narrative chapters, each with date range, title, metrics,
  and representative quotes.
- `event_annotations`: stock-chart-style callouts. Include automatic
  annotations from `stats.json` and AI-added semantic events from the sampled
  text (first vulnerability, DTR pressure, first disappearance, repair attempt,
  breakup/soft-ending moment).
- `turning_point`: the most important inflection point, with numeric and
  textual evidence.

Tone: tender and reflective, not mocking. The replay should feel like someone
walking through an old photo album with better graphs.

---

## Module 3 — Investment Model

Map the relationship to Rusbult's Investment Model:

- **Satisfaction**: warmth, positive affect, responsiveness, affection, support.
- **Alternatives**: language about other options, independence, work/life focus,
  "I'm not looking for anything serious," ambiguity.
- **Investment**: message effort, repair attempts, plans, emotional disclosure,
  time spent, continuing after conflict.
- **Commitment**: future talk that becomes concrete action, consistency, DTR
  clarity.

Output `investment_model` with scores 0–100 and a short derivation for each.

---

## Module 4 — Attachment as two dimensions

Do not jump straight to "anxious" or "avoidant." First estimate:

- **Attachment anxiety**: reassurance seeking, protest behavior, double texts,
  fear language, hypervigilance around reply latency.
- **Attachment avoidance**: withdrawal after closeness, deflection, shallow
  emotional replies, independence language, low repair engagement.

Then map the dyad:

- low anxiety / low avoidance → secure-ish
- high anxiety / low avoidance → anxious-preoccupied
- low anxiety / high avoidance → dismissive-avoidant
- high anxiety / high avoidance → fearful-avoidant

If evidence is thin, use low confidence and describe observable signals only.

---

## Module 5 — Responsiveness and intimacy

Use Reis & Shaver's intimacy process model: intimacy is built when disclosure is
met with perceived responsiveness.

Detect:

- Vulnerability bids.
- Response type: follow-up, empathy, validation, advice-only, joke/deflection,
  silence.
- Whether responsiveness improves or deteriorates over time.

Connect this to `responsiveness.question_rate`, reply latency, and the timeline
chapters.

---

## Module 6 — Synchrony, coregulation, volatility

Use:

- `lsm.overall` and weekly `time_series.points[].lsm` for linguistic synchrony.
- weekly `warmth`, `volatility`, and `emotion_ar1` for emotional dynamics.
- `intensity_delta` for "who is carrying the ball."

Interpret patterns:

- Rising sync + stable warmth → bonding / common-ground formation.
- High sync + high volatility → intense but unstable coupling.
- Falling sync + rising pursuit → one person is trying to restore a lost rhythm.
- High AR(1) + rising volatility → emotional inertia / early-warning style
  behavior: the system is harder to reset after stress.

---

## Module 7 — Social penetration and disclosure depth

Track whether the thread moves from shallow logistics/flirting into deeper
layers:

1. Facts / logistics
2. Preferences and playful identity
3. Feelings and values
4. Vulnerability, family, fears, shame, past wounds
5. Future integration ("we," concrete plans, life overlap)

Depth without responsiveness can feel intimate while still being unsafe.

---

## Module 8 — Clinical + entertaining advice

The advice should sound like a therapist with a dark sense of humor and a
clipboard, not a pickup coach.

Rules:

- Be compassionate and plain-spoken.
- Name the pattern, then give behavioral prescriptions.
- Scripts must sound like a real person could send them.
- For ex relationships: focus on closure, pattern extraction, and "what not to
  carry forward."
- For pursuing relationships: focus on pacing, reducing anxious protest
  behavior, and reality-testing whether investment returns.
- For ongoing relationships: focus on repair, DTR, emotional responsiveness,
  and concrete conversations.

No standalone "risk signals" section. If something is concerning, fold it into
`clinical_read` or `prescription`.
