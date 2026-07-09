"""
generate_html_report.py — Relationship Ball Knower report renderer.

New report style:
  - Time-series first: relationship replay with stock-chart annotations.
  - Three hero signals: Pursuit / Investment / Sync.
  - Clinical + entertaining prescription, no standalone "risk signals" section.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def esc(x):
    if x is None:
        x = ""
    if not isinstance(x, str):
        x = str(x)
    return x.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def pct(x):
    try:
        return max(0, min(100, int(round(float(x)))))
    except Exception:
        return 0


def score_read(score, high="high", mid="medium", low="low"):
    if score >= 70:
        return high
    if score >= 40:
        return mid
    return low


def chart_data(stats, analysis):
    ts = stats.get("time_series", {})
    pts = ts.get("points", [])
    auto = ts.get("annotations", [])
    ai_ann = analysis.get("relationship_timeline", {}).get("event_annotations", [])
    # map dates to approximate x positions by label
    labels = [p.get("start", "") for p in pts]
    return {
        "labels": labels,
        "warmth": [p.get("warmth", 0) for p in pts],
        "sync": [p.get("sync", 0) for p in pts],
        "pursuit": [p.get("pursuit", 0) for p in pts],
        "investment": [p.get("investment", 0) for p in pts],
        "intensity": [p.get("intensity_delta", 0) for p in pts],
        "annotations": auto + ai_ann,
    }


def render_score_card(cls, label, value, read):
    value = pct(value)
    return f"""
    <article class="score {cls}">
      <div class="score-top"><span>{label}</span><b>{value}</b></div>
      <div class="score-track"><i style="width:{value}%"></i></div>
      <p>{esc(read)}</p>
    </article>"""


def render_chapters(chapters):
    if not chapters:
        return '<p class="muted">No narrative chapters were generated.</p>'
    html = []
    for i, ch in enumerate(chapters, 1):
        rng = ch.get("range", ["", ""])
        metrics = "".join(f"<li>{esc(m)}</li>" for m in ch.get("metrics", []))
        quotes = []
        for q in ch.get("quotes", [])[:3]:
            quotes.append(
                f'<blockquote><span>{esc(q.get("date", ""))} · {esc(q.get("speaker", ""))}</span>'
                f'{esc(q.get("text", ""))}<em>{esc(q.get("why_it_matters", ""))}</em></blockquote>'
            )
        html.append(f"""
        <section class="chapter">
          <div class="chapter-num">{i:02d}</div>
          <div>
            <p class="chapter-range">{esc(rng[0])} → {esc(rng[1])}</p>
            <h3>{esc(ch.get("title", "Untitled chapter"))}</h3>
            <p>{esc(ch.get("narrative", ""))}</p>
            {f'<ul class="metrics">{metrics}</ul>' if metrics else ''}
            {''.join(quotes)}
          </div>
        </section>""")
    return "\n".join(html)


def render_annotations(annotations):
    if not annotations:
        return '<p class="muted">No annotations.</p>'
    items = []
    for a in annotations[:10]:
        items.append(f"""
        <div class="annotation">
          <b>{esc(a.get("date", ""))}</b>
          <span>{esc(a.get("label", a.get("type", "")))}</span>
          <p>{esc(a.get("description", a.get("why", "")))}</p>
          {f'<blockquote>{esc(a.get("quote", ""))}</blockquote>' if a.get("quote") else ''}
        </div>""")
    return "\n".join(items)


def render_model_cards(model):
    if not model:
        return '<p class="muted">Investment model not generated.</p>'
    parts = []
    for key, title in [
        ("satisfaction", "Satisfaction"),
        ("alternatives", "Alternatives"),
        ("investment", "Investment"),
        ("commitment", "Commitment"),
    ]:
        item = model.get(key, {})
        s = pct(item.get("score", 0))
        parts.append(f"""
        <article class="mini">
          <div class="mini-head"><span>{title}</span><b>{s}</b></div>
          <div class="thin"><i style="width:{s}%"></i></div>
          <p>{esc(item.get("read", ""))}</p>
          <small>{esc(item.get("evidence", ""))}</small>
        </article>""")
    return "\n".join(parts) + f'<p class="model-read">{esc(model.get("model_read", ""))}</p>'


def render_prescription(pres):
    if not pres:
        return '<p class="muted">No prescription generated.</p>'

    def rows(items, sign):
        out = []
        for i in items:
            script = f'<code>{esc(i.get("script", ""))}</code>' if i.get("script") else ""
            out.append(
                f'<li><b>{sign} {esc(i.get("action", ""))}</b>'
                f'<span>{esc(i.get("why", ""))}</span>{script}</li>'
            )
        return "".join(out)

    exp = pres.get("experiment", {})
    steps = "".join(f"<li>{esc(s)}</li>" for s in exp.get("steps", []))
    return f"""
    <div class="rx-grid">
      <div><h3>Stop doing</h3><ul class="rx-list stop">{rows(pres.get("stop_doing", []), "✕")}</ul></div>
      <div><h3>Start doing</h3><ul class="rx-list start">{rows(pres.get("start_doing", []), "✓")}</ul></div>
    </div>
    <div class="experiment">
      <p class="eyebrow">Experiment</p>
      <h3>{esc(exp.get("name", ""))}</h3>
      <ol>{steps}</ol>
      <p><b>Success:</b> {esc(exp.get("success_condition", ""))}</p>
      <p><b>Exit:</b> {esc(exp.get("exit_condition", ""))}</p>
    </div>
    <blockquote class="closing">{esc(pres.get("closing_note", ""))}</blockquote>"""


def render_html(stats, analysis, contact):
    basic = stats.get("basic", {})
    scores = stats.get("scores", {})
    status = analysis.get("relationship_status") or stats.get("relationship_status", "ongoing")
    timeline = analysis.get("relationship_timeline", {})
    score_interp = analysis.get("score_interpretation", {})
    data = chart_data(stats, analysis)
    js = json.dumps(data, ensure_ascii=False)
    date_range = basic.get("date_range", ["?", "?"])
    total = basic.get("total_messages", 0)

    pursuit = scores.get("pursuit_index", 0)
    investment = scores.get("investment_index", 0)
    sync = scores.get("sync_index", 0)

    p_read = score_interp.get("pursuit", {}).get("read") or f"{score_read(pursuit, 'high pursuit', 'moderate pursuit', 'low pursuit')}"
    i_read = score_interp.get("investment", {}).get("read") or f"{score_read(investment, 'strong return', 'mixed return', 'low return')}"
    s_read = score_interp.get("sync", {}).get("read") or f"{score_read(sync, 'high rhythm', 'some rhythm', 'low rhythm')}"

    turning = timeline.get("turning_point", {})
    model = analysis.get("investment_model", {})
    attach = analysis.get("attachment_dynamics", {})
    resp = analysis.get("responsiveness_and_intimacy", {})
    coreg = analysis.get("synchrony_and_coregulation", {})
    social = analysis.get("social_penetration", {})
    clinical = analysis.get("clinical_read", {})

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Relationship Ball Knower · {esc(contact)}</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
:root {{
  --bg:#090a0f; --ink:#f6f2e8; --muted:#9c9588; --line:rgba(246,242,232,.12);
  --panel:#12131b; --panel2:#181a25; --gold:#f4c95d; --rose:#ff6b8a; --blue:#66d9ef; --green:#9be564;
}}
*{{box-sizing:border-box}} body{{margin:0;background:
radial-gradient(circle at 20% 0%,rgba(244,201,93,.13),transparent 35%),
radial-gradient(circle at 85% 10%,rgba(255,107,138,.12),transparent 35%),var(--bg);
color:var(--ink);font-family:Inter,-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif;}}
.hero{{padding:76px 24px 52px;text-align:center;border-bottom:1px solid var(--line)}}
.kicker{{font-size:11px;text-transform:uppercase;letter-spacing:.22em;color:var(--gold);font-weight:800}}
h1{{font-size:clamp(44px,9vw,92px);line-height:.93;margin:16px 0;font-weight:950;letter-spacing:-.06em}}
.sub{{color:var(--muted);font-size:15px;line-height:1.8;max-width:760px;margin:0 auto}}
.container{{max-width:1080px;margin:auto;padding:44px 22px 90px}}
.panel{{background:linear-gradient(180deg,rgba(255,255,255,.04),rgba(255,255,255,.015));border:1px solid var(--line);border-radius:24px;padding:26px;margin:0 0 22px;box-shadow:0 20px 60px rgba(0,0,0,.25)}}
.section-title{{font-size:12px;letter-spacing:.18em;text-transform:uppercase;color:var(--muted);font-weight:800;margin:0 0 18px}}
.verdict{{font-size:clamp(22px,4vw,36px);line-height:1.18;letter-spacing:-.035em;margin:0;max-width:900px}}
.score-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}} @media(max-width:780px){{.score-grid{{grid-template-columns:1fr}}}}
.score{{background:var(--panel);border:1px solid var(--line);border-radius:20px;padding:20px}}
.score-top{{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:14px}} .score-top span{{color:var(--muted);font-weight:800;text-transform:uppercase;font-size:12px;letter-spacing:.12em}} .score-top b{{font-size:46px;line-height:1}}
.score-track,.thin{{height:8px;background:#262832;border-radius:99px;overflow:hidden}} .score-track i,.thin i{{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,var(--gold),var(--rose))}}
.score.sync .score-track i{{background:linear-gradient(90deg,var(--blue),var(--green))}} .score.investment .score-track i{{background:linear-gradient(90deg,var(--rose),#a78bfa)}}
.score p{{color:var(--muted);line-height:1.6;margin:14px 0 0}}
.chart-wrap{{height:360px}} .annotation-grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}} @media(max-width:760px){{.annotation-grid{{grid-template-columns:1fr}}}}
.annotation{{background:var(--panel2);border:1px solid var(--line);border-radius:16px;padding:15px}} .annotation b{{color:var(--gold)}} .annotation span{{display:block;font-weight:800;margin:5px 0}} .annotation p,.annotation blockquote{{color:var(--muted);line-height:1.6;margin:0}}
.intensity{{display:grid;grid-template-columns:repeat(auto-fit,minmax(10px,1fr));gap:2px;height:46px;margin-top:18px}} .bar{{border-radius:8px;opacity:.9}}
.chapter{{display:grid;grid-template-columns:52px 1fr;gap:18px;padding:22px 0;border-top:1px solid var(--line)}} .chapter:first-child{{border-top:0}} .chapter-num{{font-weight:950;color:var(--gold);font-size:22px}}
.chapter-range{{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.1em;margin:0 0 6px}} h3{{margin:0 0 10px;font-size:24px;letter-spacing:-.03em}} .chapter p{{color:#d8d0c4;line-height:1.75}} .metrics{{display:flex;flex-wrap:wrap;gap:8px;padding:0;margin:14px 0;list-style:none}} .metrics li{{font-size:12px;color:var(--gold);border:1px solid rgba(244,201,93,.25);padding:5px 10px;border-radius:99px;background:rgba(244,201,93,.08)}}
blockquote{{border-left:2px solid var(--rose);padding:10px 0 10px 15px;color:#e8dfd3;margin:14px 0;background:rgba(255,107,138,.04)}} blockquote span{{display:block;font-size:11px;color:var(--muted);margin-bottom:6px}} blockquote em{{display:block;color:var(--muted);font-style:normal;font-size:13px;margin-top:8px}}
.mini-grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}} @media(max-width:880px){{.mini-grid{{grid-template-columns:repeat(2,1fr)}}}} @media(max-width:520px){{.mini-grid{{grid-template-columns:1fr}}}}
.mini{{background:var(--panel2);border:1px solid var(--line);border-radius:16px;padding:15px}} .mini-head{{display:flex;justify-content:space-between;font-weight:900}} .mini p,.mini small,.model-read,.muted{{color:var(--muted);line-height:1.65}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:16px}} @media(max-width:820px){{.two{{grid-template-columns:1fr}}}} .callout{{background:var(--panel2);border:1px solid var(--line);border-radius:18px;padding:18px}} .callout b{{color:var(--gold)}}
.rx-grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px}} @media(max-width:760px){{.rx-grid{{grid-template-columns:1fr}}}} .rx-list{{padding-left:0;list-style:none}} .rx-list li{{margin:0 0 14px;color:#ddd;line-height:1.6}} .rx-list span{{display:block;color:var(--muted)}} code{{display:block;margin-top:8px;padding:10px;border-radius:10px;background:#090a0f;color:var(--blue);white-space:normal}}
.experiment{{margin-top:16px;background:rgba(102,217,239,.06);border:1px solid rgba(102,217,239,.16);border-radius:18px;padding:18px}} .eyebrow{{margin:0;color:var(--blue);font-size:11px;letter-spacing:.16em;text-transform:uppercase;font-weight:900}} .closing{{font-size:18px;line-height:1.7;border-left-color:var(--gold)}}
.footer{{text-align:center;color:var(--muted);font-size:12px;padding:30px}}
</style>
</head>
<body>
<header class="hero">
  <p class="kicker">Relationship Replay · {esc(status)}</p>
  <h1>Relationship Ball Knower</h1>
  <p class="sub">Texts with <b>{esc(contact)}</b> · {esc(date_range[0])} → {esc(date_range[1])} · {total:,} messages. A quantified replay of warmth, pursuit, investment, and sync over time.</p>
</header>

<main class="container">
  <section class="panel">
    <p class="section-title">The read</p>
    <p class="verdict">{esc(analysis.get("one_sentence_verdict", analysis.get("title", "No one-sentence verdict provided.")))}</p>
    <p class="sub" style="margin:18px 0 0;text-align:left">{esc(analysis.get("overall_verdict", ""))}</p>
  </section>

  <section class="score-grid">
    {render_score_card("pursuit", "Pursuit", pursuit, p_read)}
    {render_score_card("investment", "Investment", investment, i_read)}
    {render_score_card("sync", "Sync", sync, s_read)}
  </section>

  <section class="panel" style="margin-top:22px">
    <p class="section-title">Time-series replay</p>
    <div class="chart-wrap"><canvas id="replayChart"></canvas></div>
    <div id="intensity" class="intensity"></div>
    <p class="muted">Gold/rose means you carried more of the conversational ball; blue/green means they carried more. Annotations mark the kind of story beats people usually remember without having graphs for.</p>
  </section>

  <section class="panel">
    <p class="section-title">Annotated events</p>
    <div class="annotation-grid">{render_annotations(timeline.get("event_annotations", []) or stats.get("time_series", {}).get("annotations", []))}</div>
  </section>

  <section class="panel">
    <p class="section-title">Relationship chapters</p>
    <h2>{esc(timeline.get("headline", "The relationship as a timeline"))}</h2>
    {render_chapters(timeline.get("chapters", []))}
  </section>

  <section class="panel">
    <p class="section-title">Turning point</p>
    <div class="callout">
      <b>{esc(turning.get("date", ""))} · {esc(turning.get("label", "Turning point"))}</b>
      <p>{esc(turning.get("interpretation", ""))}</p>
      <p><b>Numbers:</b> {esc(turning.get("numeric_evidence", ""))}</p>
      <p><b>Text:</b> {esc(turning.get("textual_evidence", ""))}</p>
    </div>
  </section>

  <section class="panel">
    <p class="section-title">Investment model</p>
    <div class="mini-grid">{render_model_cards(model)}</div>
  </section>

  <section class="panel two">
    <div class="callout">
      <p class="section-title">Attachment dynamics</p>
      <p><b>You:</b> {esc(attach.get("user", {}).get("style", ""))} · anxiety {esc(attach.get("user", {}).get("anxiety", ""))}, avoidance {esc(attach.get("user", {}).get("avoidance", ""))}</p>
      <p><b>Them:</b> {esc(attach.get("partner", {}).get("style", ""))} · anxiety {esc(attach.get("partner", {}).get("anxiety", ""))}, avoidance {esc(attach.get("partner", {}).get("avoidance", ""))}</p>
      <p>{esc(attach.get("dyadic_loop", ""))}</p>
    </div>
    <div class="callout">
      <p class="section-title">Responsiveness & intimacy</p>
      <p><b>Grade:</b> {esc(resp.get("responsiveness_grade", ""))}</p>
      <p>{esc(resp.get("intimacy_process_read", ""))}</p>
    </div>
  </section>

  <section class="panel two">
    <div class="callout">
      <p class="section-title">Synchrony & coregulation</p>
      <p>{esc(coreg.get("lsm_read", ""))}</p>
      <p>{esc(coreg.get("emotion_dynamics_read", ""))}</p>
      <p>{esc(coreg.get("who_carries_the_ball", ""))}</p>
    </div>
    <div class="callout">
      <p class="section-title">Depth</p>
      <p><b>{esc(social.get("depth_level", ""))}</b></p>
      <p>{esc(social.get("depth_read", ""))}</p>
    </div>
  </section>

  <section class="panel">
    <p class="section-title">Clinical formulation</p>
    <h2>{esc(clinical.get("pattern_name", ""))}</h2>
    <p class="sub" style="text-align:left">{esc(clinical.get("formulation", ""))}</p>
    <div class="two">
      <div class="callout"><b>What you may be repeating</b><p>{esc(clinical.get("what_the_user_may_be_repeating", ""))}</p></div>
      <div class="callout"><b>What they may have been protecting</b><p>{esc(clinical.get("what_the_partner_may_have_been_protecting", ""))}</p></div>
    </div>
  </section>

  <section class="panel">
    <p class="section-title">Prescription</p>
    {render_prescription(analysis.get("prescription", {}))}
  </section>
</main>

<footer class="footer">For reflection, not diagnosis · processed locally · {datetime.now().strftime("%Y.%m.%d")}</footer>

<script>
const d = {js};
const ctx = document.getElementById('replayChart');
new Chart(ctx, {{
  type: 'line',
  data: {{
    labels: d.labels,
    datasets: [
      {{label:'Warmth', data:d.warmth, yAxisID:'y1', borderColor:'#f4c95d', backgroundColor:'rgba(244,201,93,.08)', tension:.35, fill:true}},
      {{label:'Sync', data:d.sync, yAxisID:'y', borderColor:'#66d9ef', tension:.35}},
      {{label:'Pursuit', data:d.pursuit, yAxisID:'y', borderColor:'#ff6b8a', tension:.35}},
      {{label:'Investment', data:d.investment, yAxisID:'y', borderColor:'#9be564', tension:.35}},
    ]
  }},
  options: {{
    responsive:true, maintainAspectRatio:false, interaction:{{mode:'index',intersect:false}},
    plugins:{{legend:{{labels:{{color:'#9c9588'}}}}, tooltip:{{backgroundColor:'#181a25',borderColor:'rgba(246,242,232,.12)',borderWidth:1}}}},
    scales:{{
      x:{{ticks:{{color:'#9c9588',maxTicksLimit:8}},grid:{{color:'rgba(246,242,232,.05)'}}}},
      y:{{min:0,max:100,ticks:{{color:'#9c9588'}},grid:{{color:'rgba(246,242,232,.05)'}}}},
      y1:{{position:'right',ticks:{{color:'#9c9588'}},grid:{{drawOnChartArea:false}}}}
    }}
  }}
}});
const intensity = document.getElementById('intensity');
d.intensity.forEach(v => {{
  const el = document.createElement('div');
  const mag = Math.min(1, Math.abs(v)/100);
  el.className='bar';
  el.title = v > 0 ? `You carried: +${{v}}` : `They carried: ${{v}}`;
  el.style.background = v >= 0
    ? `rgba(255,107,138,${{0.25+mag*.65}})`
    : `rgba(102,217,239,${{0.25+mag*.65}})`;
  intensity.appendChild(el);
}});
</script>
</body>
</html>"""


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--stats", required=True)
    p.add_argument("--analysis", required=True)
    p.add_argument("--contact", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()

    stats = load_json(args.stats)
    analysis = load_json(args.analysis)
    html = render_html(stats, analysis, args.contact)

    os.makedirs(args.output, exist_ok=True)
    safe = re.sub(r"[^\w\-]+", "_", args.contact or "contact").strip("_") or "contact"
    out = os.path.join(args.output, f"{safe}_{datetime.now().strftime('%Y%m%d_%H%M')}.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[+] Report generated: {out}", file=sys.stderr)
    print(json.dumps({"status": "ok", "path": out}))


if __name__ == "__main__":
    main()
