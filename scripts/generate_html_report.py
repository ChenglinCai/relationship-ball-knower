"""
generate_html_report.py - 生成 HTML 报告

读取 stats.json + analysis.json，生成现代风格的分析报告
设计风格：Spotify Wrapped 风格 - 深色底、大字排版、渐变色、现代卡片
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime

LANG = "en"  # "zh" for Chinese UI


def L(zh, en):
    return en if LANG == "en" else zh

# Windows 控制台 UTF-8 输出
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def fmt_val(obj, key="value", fallback_keys=("reason", "read")):
    """把 nullable dict 或普通值格式化成可读字符串。"""
    if obj is None:
        return ""
    if isinstance(obj, dict):
        if obj.get(key) is not None:
            return str(obj[key])
        for k in fallback_keys:
            if obj.get(k):
                return str(obj[k])
        return ""
    return str(obj)


def normalize_stats(raw):
    """兼容新版 stats.json 字段，映射回报告模板使用的结构。"""
    s = json.loads(json.dumps(raw))  # deep copy
    scores = dict(s.get("scores", {}))
    inv = scores.get("investment_index", scores.get("loved_index", 50))
    scores.setdefault("simp_index", scores.get("pursuit_index", 0))
    scores.setdefault("loved_index", inv)
    scores.setdefault("cold_index", max(5, min(95, int((100 - inv) * 0.32 + 16))))
    s["scores"] = scores

    if "initiation" in s and "initiative" not in s:
        s["initiative"] = s["initiation"]
    rsp = s.get("responsiveness", {})
    if rsp and "reply_speed" not in s:
        lat = rsp.get("latency_asymmetry", 1)
        s["reply_speed"] = {
            "my_avg_seconds": rsp.get("my_median_sec", 0),
            "their_avg_seconds": rsp.get("their_median_sec", 0),
            "my_avg_human": rsp.get("my_median_human", ""),
            "their_avg_human": rsp.get("their_median_human", ""),
            "speed_ratio": round(1 / max(lat, 0.01), 2) if lat else 1,
        }
    vol = s.get("volume", {})
    if vol and "message_length" not in s:
        s["message_length"] = {
            "my_avg_chars": vol.get("my_avg_chars", 0),
            "their_avg_chars": vol.get("their_avg_chars", 0),
        }
    rec = s.get("reciprocity", {})
    if rec and "bombing" not in s:
        s["bombing"] = {
            "my_bomb_count": rec.get("my_double_texts", 0),
            "their_bomb_count": rec.get("their_double_texts", 0),
            "my_max_consecutive": rec.get("my_max_streak", 0),
            "their_max_consecutive": rec.get("their_max_streak", 0),
        }
    eng = s.get("engagement", {})
    if eng and "goodnight" not in s:
        gn = eng.get("goodnight", {})
        s["goodnight"] = {"my_goodnight": gn.get("me", 0), "their_goodnight": gn.get("them", 0)}
    tmp = s.get("temporal", {})
    if tmp:
        s.setdefault("daily_trend", tmp.get("daily_trend", []))
        s.setdefault("active_hours", tmp.get("active_hours", {}))
    le = s.get("linguistic_extra", {})
    if le and "linguistic" not in s:
        s["linguistic"] = {"revoke_count": le.get("revoke_count", {"me": 0, "them": 0})}
    return s


def render_theory_card(title, body):
    return f"""
    <div class="theory-card">
      <div class="theory-card-title">📖 {escape_html(title)}</div>
      <div class="theory-card-body">{body}</div>
    </div>"""


STERNBERG_THEORY = """<b>Sternberg's triangle</b> splits love into three observable parts: <b>passion</b> (missing them, pet names, jealousy), <b>intimacy</b> (daily life, vulnerability, shared memory), and <b>commitment</b> (future plans, relationship identity). All three high = consummate love. Many real threads are high intimacy + steady passion but immature commitment — common under school/career stress."""

ATTACHMENT_THEORY = """<b>Attachment theory</b> describes default closeness programs. <b>Anxious</b> styles chase reassurance when uncertain. <b>Avoidant</b> styles withdraw to self-regulate. The pain is often a <b>mismatch</b>: one person needs presence while the other needs space at the same vulnerable moment — not necessarily that someone is "bad." """

GOTTMAN_THEORY = """<b>Gottman</b> found stable couples often run about <b>5:1 positive to negative</b> interactions. The Four Horsemen are criticism, contempt, defensiveness, and stonewalling. A healthy long-run ratio can still collapse if the ending phase fills with criticism + withdrawal."""


def _event_index(labels, date_str):
    if not date_str or not labels:
        return 0
    d = date_str[:10]
    best = 0
    for i, lb in enumerate(labels):
        if lb <= d:
            best = i
    return best


def _extract_warmth_series(pts):
    """Warmth 0–100 for chart; handles legacy stats missing warmth_norm."""
    raw = []
    for p in pts:
        if p.get("warmth_norm") is not None:
            raw.append(float(p["warmth_norm"]))
        elif p.get("warmth") is not None:
            raw.append(float(p["warmth"]))
        else:
            raw.append(None)
    nums = [v for v in raw if v is not None]
    if not nums:
        return [50.0] * len(pts)
    if max(nums) <= 1.5 and min(nums) >= -1.5:
        lo, hi = min(nums), max(nums)
        span = max(hi - lo, 0.02)
        return [round(max(0, min(100, (v - lo) / span * 100)), 1) if v is not None else 50.0 for v in raw]
    return [round(v, 1) if v is not None else 50.0 for v in raw]


def _extract_connection_series(pts):
    """Connection 0–100; derives from sync + investment when missing."""
    out = []
    for p in pts:
        c = p.get("connection")
        if c is None and p.get("sync") is not None and p.get("investment") is not None:
            c = round((float(p["sync"]) + float(p["investment"])) / 2, 1)
        out.append(round(float(c), 1) if c is not None else None)
    nums = [v for v in out if v is not None]
    fallback = round(sum(nums) / len(nums), 1) if nums else 50.0
    return [v if v is not None else fallback for v in out]


def build_replay_chart(stats, analysis):
    ts = stats.get("time_series", {})
    pts = ts.get("points", [])
    if not pts:
        return None
    labels = [p.get("start", "") for p in pts]
    events = []
    seen = set()
    timeline = analysis.get("relationship_timeline", {})
    for src in [timeline.get("event_annotations", []), ts.get("annotations", [])]:
        for a in src or []:
            date = (a.get("date") or "")[:10]
            label = a.get("label") or a.get("type") or L("事件", "Event")
            key = (date, label)
            if not date or key in seen:
                continue
            seen.add(key)
            desc = a.get("description") or a.get("why") or ""
            quote = a.get("quote") or ""
            etype = a.get("type", "event")
            events.append({
                "date": date,
                "label": label,
                "description": desc,
                "quote": quote,
                "type": etype,
                "index": _event_index(labels, date),
            })
    events.sort(key=lambda e: e["date"])
    tp = timeline.get("turning_point", {})
    bin_days = ts.get("bin_days", 7)
    bin_label = L("按月", "Monthly") if bin_days >= 28 else (L("按双周", "Biweekly") if bin_days >= 14 else L("按周", "Weekly"))
    phases = []
    for ch in timeline.get("chapters", []):
        rng = ch.get("range", ["", ""])
        phases.append({
            "start": (rng[0] or "")[:10],
            "end": (rng[1] or "")[:10],
            "title": ch.get("title", ""),
            "summary": (ch.get("narrative", "") or "")[:120],
        })
    return {
        "bin_days": bin_days,
        "bin_label": bin_label,
        "labels": [p.get("start", "")[:7] if bin_days >= 28 else p.get("start", "") for p in pts],
        "warmth": _extract_warmth_series(pts),
        "connection": _extract_connection_series(pts),
        "volume": [p.get("msg_volume", p.get("count", 0)) for p in pts],
        "intensity": [p.get("intensity_delta", 0) for p in pts],
        "events": events,
        "phases": phases,
        "headline": timeline.get("headline", ""),
        "turning": {
            "date": tp.get("date", ""),
            "label": tp.get("label", ""),
            "interpretation": tp.get("interpretation", ""),
        },
    }


def render_macro_phases(phases):
    if not phases:
        return ""
    segs = []
    for p in phases:
        segs.append(f"""
        <div class="phase-seg">
          <div class="phase-dates">{escape_html(p.get('start','')[:7])} — {escape_html(p.get('end','')[:7])}</div>
          <div class="phase-title">{escape_html(p.get('title',''))}</div>
          <div class="phase-summary">{escape_html(p.get('summary',''))}</div>
        </div>""")
    return f'<div class="macro-phases">{"".join(segs)}</div>'


def render_event_timeline(events):
    if not events:
        return f'<p class="muted-inline">{L("暂无标注的重大事件。", "No major annotated events.")}</p>'
    items = []
    for i, e in enumerate(events):
        q = escape_html(e.get("quote", ""))
        items.append(f"""
        <article class="event-card" data-event-idx="{i}" data-chart-idx="{e.get('index', 0)}">
          <div class="event-date">{escape_html(e.get('date', ''))}</div>
          <div class="event-label">{escape_html(e.get('label', ''))}</div>
          <p class="event-desc">{escape_html(e.get('description', ''))}</p>
          {f'<blockquote class="event-quote">"{q}"</blockquote>' if q else ''}
        </article>""")
    return "\n".join(items)


def render_relationship_chapters(timeline):
    if not timeline:
        return ""
    headline = escape_html(timeline.get("headline", ""))
    chapters = timeline.get("chapters", [])
    tp = timeline.get("turning_point", {})
    ch_html = []
    for i, ch in enumerate(chapters, 1):
        rng = ch.get("range", ["", ""])
        metrics = "".join(f'<span class="metric-pill">{escape_html(m)}</span>' for m in ch.get("metrics", []))
        quotes = []
        for q in ch.get("quotes", []):
            sp = "You" if q.get("speaker") == "me" else "Them"
            quotes.append(f"""
            <blockquote class="chapter-quote">
              <span class="chapter-quote-meta">{escape_html(q.get('date', ''))} · {sp}</span>
              "{escape_html(q.get('text', ''))}"
              <em>{escape_html(q.get('why_it_matters', ''))}</em>
            </blockquote>""")
        ch_html.append(f"""
        <article class="chapter-card">
          <div class="chapter-num">{i:02d}</div>
          <div class="chapter-body">
            <div class="chapter-range">{escape_html(rng[0])} → {escape_html(rng[1])}</div>
            <h3 class="chapter-title">{escape_html(ch.get('title', ''))}</h3>
            <p class="chapter-narrative">{escape_html(ch.get('narrative', ''))}</p>
            {f'<div class="metric-pills">{metrics}</div>' if metrics else ''}
            {''.join(quotes)}
          </div>
        </article>""")
    tp_html = ""
    if tp:
        tp_html = f"""
        <div class="turning-card">
          <div class="turning-head">⚡ {L("转折点", "Turning point")} · {escape_html(tp.get('date', ''))}</div>
          <div class="turning-label">{escape_html(tp.get('label', ''))}</div>
          <p>{escape_html(tp.get('interpretation', ''))}</p>
          <p class="turning-evidence"><b>{L("数据", "Data")}:</b> {escape_html(tp.get('numeric_evidence', ''))}</p>
          <blockquote class="turning-quote">{escape_html(tp.get('textual_evidence', ''))}</blockquote>
        </div>"""
    return f"""
  <section class="section">
    <p class="section-label">{L("关系章节 · 两年故事线", "Relationship chapters · the long story")}</p>
    <p class="section-intro">{headline}</p>
    <div class="chapter-list">{''.join(ch_html)}</div>
    {tp_html}
  </section>"""


def render_time_series_section(replay_js, phases_html="", headline=""):
    if not replay_js:
        return ""
    return f"""
  <section class="section" id="replay-section">
    <p class="section-label">Relationship Timeline · Long Arc</p>
    {render_theory_card("How to read this", "Long threads are <b>auto-aggregated monthly</b> (weekly if short) so the curve stays readable. Two lines: <b>emotional warmth</b> and <b>mutual connection</b> (language sync + their investment). Gray bars = message volume — the footprint of showing up.")}
    {f'<p class="section-intro">{escape_html(headline)}</p>' if headline else ''}
    {phases_html}
    <div class="replay-layout">
      <div class="replay-main">
        <div class="replay-controls">
          <button type="button" class="replay-btn" id="replayPlay">▶ Play timeline</button>
          <button type="button" class="replay-btn ghost" id="replayPause" style="display:none">⏸ Pause</button>
          <input type="range" id="replaySlider" min="0" max="0" value="0" class="replay-slider"/>
          <span id="replayCursor" class="replay-cursor"></span>
          <span id="replayStats" class="replay-stats"></span>
        </div>
        <div class="chart-card">
          <div class="chart-title" id="replayBinLabel">Long-term trend</div>
          <div class="chart-wrap replay-chart-wrap"><canvas id="replayChart"></canvas></div>
          <p id="replayPhaseTitle" class="replay-phase-title"></p>
          <p id="replayNarrative" class="replay-narrative"></p>
        </div>
      </div>
      <aside class="replay-events">
        <div class="replay-events-title">Major events</div>
        <div id="eventList" class="event-list"></div>
      </aside>
    </div>
  </section>"""


def render_time_series_script(replay_js):
    if not replay_js:
        return ""
    return f"""
// Relationship timeline replay
(function() {{
  const r = {replay_js};
  const el = document.getElementById('replayChart');
  if (!el || !r.labels || !r.labels.length) return;

  const slider = document.getElementById('replaySlider');
  const cursor = document.getElementById('replayCursor');
  const playBtn = document.getElementById('replayPlay');
  const pauseBtn = document.getElementById('replayPause');
  const eventList = document.getElementById('eventList');
  slider.max = r.labels.length - 1;

  // Event sidebar
  const typeIcon = {{peak_sync:'💜', peak_pursuit:'🔥', warmth_drop:'📉', coldest_window:'🧊', first_vulnerability:'💬', ending:'🚪', event:'📌'}};
  (r.events || []).forEach((e, i) => {{
    const card = document.createElement('article');
    card.className = 'event-card';
    card.dataset.eventIdx = i;
    card.dataset.chartIdx = e.index;
    card.innerHTML = `<div class="event-date">${{e.date}}</div><div class="event-label">${{typeIcon[e.type]||'📌'}} ${{e.label}}</div><p class="event-desc">${{e.description||''}}</p>${{e.quote ? `<blockquote class="event-quote">"${{e.quote}}"</blockquote>` : ''}}`;
    card.addEventListener('click', () => jumpTo(e.index, i));
    eventList.appendChild(card);
  }});

  const pointRadius = r.labels.map(() => 0);
  const chart = new Chart(el, {{
    type: 'bar',
    data: {{
      labels: r.labels,
      datasets: [
        {{type:'bar', label:'Message volume', data:r.volume, yAxisID:'yV', backgroundColor:'rgba(255,255,255,0.07)', borderRadius:4, order:3}},
        {{type:'line', label:'Warmth', data:r.warmth, yAxisID:'y', borderColor:'#f59e0b', backgroundColor:'rgba(245,158,11,.12)', tension:.4, fill:true, pointRadius: pointRadius.slice(), pointHoverRadius:7, order:1}},
        {{type:'line', label:'Connection', data:r.connection, yAxisID:'y', borderColor:'#a855f7', tension:.4, pointRadius:0, borderWidth:2.5, order:2}},
      ]
    }},
    options: {{
      responsive:true, maintainAspectRatio:false,
      animation:{{duration:400}},
      interaction:{{mode:'index',intersect:false}},
      plugins:{{legend:{{labels:{{color:'#6b6b80',font:{{size:11}}}}}}}},
      scales:{{
        x:{{ticks:{{color:'#6b6b80',maxTicksLimit:12}},grid:{{display:false}}}},
        y:{{min:0,max:100,ticks:{{color:'#6b6b80'}},grid:{{color:'rgba(255,255,255,.04)'}}}},
        yV:{{position:'right',display:false}}
      }},
      onClick: (_, elems) => {{ if (elems.length) jumpTo(elems[0].index); }}
    }}
  }});

  const binLabel = document.getElementById('replayBinLabel');
  if (binLabel) binLabel.textContent = 'Long-term trend (' + (r.bin_label || 'aggregated') + ')';
  const narrative = document.getElementById('replayNarrative');
  const phaseTitle = document.getElementById('replayPhaseTitle');
  const statsReadout = document.getElementById('replayStats');
  function labelDate(lab) {{
    if (!lab) return '';
    if (lab.length >= 10) return lab.slice(0, 10);
    if (lab.length === 7) return lab + '-15';
    return lab;
  }}
  function phaseAt(idx) {{
    const ld = labelDate(r.labels[idx]);
    if (!r.phases || !ld) return {{title:'', summary:''}};
    for (const p of r.phases) {{
      const s = (p.start || '').slice(0, 10);
      const e = (p.end || '').slice(0, 10);
      if (ld >= s && ld <= e) return {{title: p.title || '', summary: p.summary || ''}};
    }}
    return {{title:'', summary:''}};
  }}

  let timer = null;
  function highlight(idx) {{
    idx = Math.max(0, Math.min(r.labels.length - 1, idx));
    slider.value = idx;
    if (cursor) cursor.textContent = r.labels[idx];
    if (statsReadout) statsReadout.textContent = 'Warmth ' + r.warmth[idx] + ' · Connection ' + r.connection[idx] + ' · Msgs ' + r.volume[idx];
    const ph = phaseAt(idx);
    if (phaseTitle) phaseTitle.textContent = ph.title || '';
    if (narrative) narrative.textContent = ph.summary || '';
    chart.data.datasets[1].pointRadius = r.labels.map((_, i) => i === idx ? 8 : 0);
    chart.update('none');
    document.querySelectorAll('.event-card').forEach(c => {{
      const ci = +c.dataset.chartIdx;
      c.classList.toggle('active', Math.abs(ci - idx) <= 1);
    }});
  }}
  function jumpTo(idx, eventIdx) {{
    highlight(idx);
    if (eventIdx !== undefined) {{
      const card = eventList.children[eventIdx];
      if (card) card.scrollIntoView({{behavior:'smooth', block:'nearest'}});
    }}
  }}
  slider.addEventListener('input', () => highlight(+slider.value));
  function play() {{
    let i = +slider.value;
    playBtn.style.display = 'none';
    pauseBtn.style.display = 'inline-block';
    timer = setInterval(() => {{
      i++;
      if (i >= r.labels.length) {{ clearInterval(timer); playBtn.style.display='inline-block'; pauseBtn.style.display='none'; return; }}
      highlight(i);
    }}, 450);
  }}
  playBtn.addEventListener('click', play);
  pauseBtn.addEventListener('click', () => {{ clearInterval(timer); playBtn.style.display='inline-block'; pauseBtn.style.display='none'; }});
  highlight(0);
}})();"""


def build_chart_data(stats):
    trend = stats.get("daily_trend", [])
    trend_labels = [d["date"] for d in trend[-60:]]
    trend_data = [d["count"] for d in trend[-60:]]

    hours = stats.get("active_hours", {})
    hour_labels = [f"{i}" for i in range(24)]
    hour_data = [hours.get(str(i), 0) for i in range(24)]

    basic = stats.get("basic", {})
    pie_data = [basic.get("my_messages", 0), basic.get("their_messages", 0)]

    return {
        "trend_labels": trend_labels,
        "trend_data": trend_data,
        "hour_labels": hour_labels,
        "hour_data": hour_data,
        "pie_data": pie_data,
    }


def escape_html(s):
    if not isinstance(s, str):
        s = str(s)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def render_danger_warnings(danger_warnings):
    if not danger_warnings:
        return '<p style="color:var(--text-subtle);font-size:13px;">本次鉴定未发现明显危险信号</p>'

    level_colors = {
        "极高危": ("#ef4444", "rgba(239,68,68,.12)", "rgba(239,68,68,.25)"),
        "高危":   ("#f97316", "rgba(249,115,22,.12)", "rgba(249,115,22,.25)"),
        "中危":   ("#eab308", "rgba(234,179,8,.12)",  "rgba(234,179,8,.25)"),
        "低危":   ("#22c55e", "rgba(34,197,94,.12)",  "rgba(34,197,94,.25)"),
    }

    items = []
    for w in danger_warnings:
        wtype   = escape_html(w.get("type", ""))
        level   = w.get("level", "中危")
        evidence = escape_html(w.get("evidence", ""))
        color, bg, border = level_colors.get(level, ("#6b7280", "rgba(107,114,128,.12)", "rgba(107,114,128,.25)"))

        # 构建证据内容：优先使用 trigger_met / trigger_status 双阈值结构，回退到 evidence
        trigger_met = w.get("trigger_met") or w.get("trigger_status") or {}
        quantitative = escape_html(trigger_met.get("quantitative", ""))
        textual = escape_html(trigger_met.get("textual", ""))
        note = escape_html(w.get("note", ""))

        evidence_html = ""
        if quantitative or textual:
            evidence_html += f'<div class="warning-trigger"><span class="trigger-label">📊 量化</span>{quantitative}</div>' if quantitative else ""
            evidence_html += f'<div class="warning-trigger"><span class="trigger-label">💬 文本</span>{textual}</div>' if textual else ""
        elif evidence:
            evidence_html = f'<p class="warning-evidence">{evidence}</p>'
        if note:
            evidence_html += f'<p class="warning-note">{note}</p>'

        items.append(f"""
        <div class="warning-card" style="border-color:{border};background:{bg};">
          <div class="warning-header">
            <span class="warning-type">{wtype}</span>
            <span class="warning-badge" style="color:{color};background:{bg};border-color:{border};">{level}</span>
          </div>
          {evidence_html}
        </div>""")
    return "\n".join(items)


def render_sternberg(sternberg):
    passion    = sternberg.get("passion", 0)
    intimacy   = sternberg.get("intimacy", 0)
    commitment = sternberg.get("commitment", 0)
    love_type  = escape_html(sternberg.get("love_type", ""))
    signals_p = sternberg.get("passion_signals", [])
    signals_i = sternberg.get("intimacy_signals", [])
    signals_c = sternberg.get("commitment_signals", [])
    sig_html = ""
    if signals_p or signals_i or signals_c:
        def sig_list(title, items):
            if not items:
                return ""
            lis = "".join(f"<li>{escape_html(x)}</li>" for x in items[:4])
            return f'<div class="sternberg-signals"><span>{title}</span><ul>{lis}</ul></div>'
        sig_html = sig_list(L("激情信号","Passion signals"), signals_p) + sig_list(L("亲密信号","Intimacy signals"), signals_i) + sig_list(L("承诺信号","Commitment signals"), signals_c)
    return f"""
    <div class="sternberg-wrap">
      <div class="sternberg-row">
        <span class="sternberg-label">Passion</span>
        <div class="sternberg-track"><div class="sternberg-fill s-passion" style="width:{passion}%"></div></div>
        <span class="sternberg-val">{passion}</span>
      </div>
      <div class="sternberg-row">
        <span class="sternberg-label">Intimacy</span>
        <div class="sternberg-track"><div class="sternberg-fill s-intimacy" style="width:{intimacy}%"></div></div>
        <span class="sternberg-val">{intimacy}</span>
      </div>
      <div class="sternberg-row">
        <span class="sternberg-label">Commitment</span>
        <div class="sternberg-track"><div class="sternberg-fill s-commitment" style="width:{commitment}%"></div></div>
        <span class="sternberg-val">{commitment}</span>
      </div>
      <div class="sternberg-type">→ {love_type}</div>
      {sig_html}
    </div>"""


def render_gottman(gottman):
    ratio    = gottman.get("positive_negative_ratio", 0)
    horsemen = gottman.get("horsemen_detected", [])
    risk     = escape_html(gottman.get("risk_level", ""))
    ratio_pct = min(int(ratio / 10 * 100), 100)
    repair   = gottman.get("repair_attempts", {})

    horsemen_chips = "".join(
        f'<span class="horseman-chip">{escape_html(h)}</span>' for h in horsemen
    )
    if not horsemen_chips:
        horsemen_chips = f'<span style="color:var(--text-subtle);font-size:12px;">{L("未检测到四骑士信号","No Four Horsemen detected")}</span>'

    risk_color = {"高危": "#ef4444", "中危": "#eab308", "低危": "#22c55e", "High": "#ef4444", "Medium": "#eab308", "Low": "#22c55e"}.get(risk, "#6b7280")

    repair_html = ""
    if repair:
        who   = escape_html(repair.get("who_initiates", ""))
        who_label = L("你先低头","You reached out first") if who == "me" else (L("对方先低头","They reached out first") if who == "them" else escape_html(who))
        method = escape_html(repair.get("method", ""))
        resp   = escape_html(repair.get("partner_response", ""))
        rate   = escape_html(repair.get("success_rate", ""))
        repair_html = f"""
      <div class="repair-section">
        <div class="repair-label">{L("修复尝试分析","Repair attempts")}</div>
        <div class="repair-grid">
          {f'<div class="repair-item"><span class="repair-key">{L("主动低头","Who yielded")}</span><span class="repair-val">{who_label}</span></div>' if who_label else ''}
          {f'<div class="repair-item"><span class="repair-key">{L("修复方式","Repair style")}</span><span class="repair-val">{method}</span></div>' if method else ''}
          {f'<div class="repair-item"><span class="repair-key">{L("对方响应","Their response")}</span><span class="repair-val">{resp}</span></div>' if resp else ''}
          {f'<div class="repair-item"><span class="repair-key">{L("成功率","Success rate")}</span><span class="repair-val">{rate}</span></div>' if rate else ''}
        </div>
      </div>"""

    return f"""
    <div class="gottman-wrap">
      <div class="gottman-ratio-row">
        <div>
          <div class="gottman-ratio-val">{ratio}<span style="font-size:.5em;font-weight:500;color:var(--text-muted)">:1</span></div>
          <div class="gottman-ratio-label">{L("正负互动比（健康值 ≥ 5:1）","Positive:negative ratio (healthy ≥ 5:1)")}</div>
        </div>
        <div class="gottman-risk-badge" style="color:{risk_color};border-color:{risk_color}22;background:{risk_color}11;">{risk}</div>
      </div>
      <div class="gottman-bar-track"><div class="gottman-bar-fill" style="width:{ratio_pct}%;background:{risk_color};"></div></div>
      <div class="gottman-horsemen-label">{L("四骑士检测","Four Horsemen")}</div>
      <div class="gottman-horsemen">{horsemen_chips}</div>
      {repair_html}
    </div>"""


def render_personality(personality, contact_name):
    user_att    = escape_html(personality.get("user_attachment", ""))
    partner_att = escape_html(fmt_val(personality.get("partner_attachment")))
    user_comm   = escape_html(personality.get("user_communication", ""))
    partner_comm = escape_html(personality.get("partner_communication", ""))
    user_lang   = escape_html(personality.get("user_love_language", ""))
    partner_lang = escape_html(personality.get("partner_love_language", ""))
    pursue_dist = personality.get("pursue_distance_cycle", False)
    lang_mismatch = personality.get("love_language_mismatch", False)

    pursue_html = ""
    if pursue_dist:
        loop = personality.get("pursue_distance_loop", {})
        loop_html = ""
        if loop:
            trigger = escape_html(loop.get("trigger", ""))
            retreat = escape_html(loop.get("retreat", ""))
            escalation = escape_html(loop.get("escalation", ""))
            deterioration = escape_html(loop.get("deterioration", ""))
            loop_html = f"""
        <div class="loop-steps">
          {f'<div class="loop-step"><span class="loop-num">1</span><span class="loop-text">Trigger: {trigger}</span></div>' if trigger else ''}
          {f'<div class="loop-step"><span class="loop-num">2</span><span class="loop-text">Retreat: {retreat}</span></div>' if retreat else ''}
          {f'<div class="loop-step"><span class="loop-num">3</span><span class="loop-text">Escalation: {escalation}</span></div>' if escalation else ''}
          {f'<div class="loop-step"><span class="loop-num">4</span><span class="loop-text">Deterioration: {deterioration}</span></div>' if deterioration else ''}
        </div>"""
        pursue_html = f"""
      <div class="pursue-alert">
        ⚠️ <strong>Pursue–withdraw loop locked in</strong>: the harder you chase, the more they pull back — and your anxiety feeds the cycle.
        {loop_html}
      </div>"""

    # 情感可得性
    ea = personality.get("emotional_availability", {})
    ea_html = ""
    if ea:
        ea_level = ea.get("level", "")
        ea_evidence = escape_html(ea.get("evidence", ""))
        ea_risk = escape_html(ea.get("risk_note", ""))
        ea_color = {"高": "#22c55e", "中": "#eab308", "低": "#ef4444", "High": "#22c55e", "Medium": "#eab308", "Low": "#ef4444"}.get(ea_level, "#6b7280")
        ea_html = f"""
      <div class="ea-card">
        <div class="ea-header">
          <span class="ea-label">Emotional availability</span>
          <span class="ea-badge" style="color:{ea_color};border-color:{ea_color}33;background:{ea_color}11;">{ea_level}</span>
        </div>
        {f'<p class="ea-evidence">{ea_evidence}</p>' if ea_evidence else ''}
        {f'<p class="ea-risk">{ea_risk}</p>' if ea_risk else ''}
      </div>"""

    lang_mismatch_html = ""
    if lang_mismatch:
        lang_mismatch_html = f"""
      <div class="lang-mismatch-alert">
        💬 <strong>{L("爱的语言不匹配", "Love language mismatch")}</strong>: {L("你们表达爱的方式不同，导致给予了但对方感受不到。", "You show care in different currencies — effort given, warmth not received.")}
      </div>"""

    return f"""
    <div class="personality-table">
      <div class="pt-row pt-header">
        <div class="pt-cell"></div>
        <div class="pt-cell pt-you">{L("你","You")}</div>
        <div class="pt-cell pt-them">{escape_html(contact_name)}</div>
      </div>
      <div class="pt-row">
        <div class="pt-cell pt-label">{L("依恋类型","Attachment")}</div>
        <div class="pt-cell">{user_att}</div>
        <div class="pt-cell">{partner_att}</div>
      </div>
      <div class="pt-row">
        <div class="pt-cell pt-label">{L("沟通风格","Communication")}</div>
        <div class="pt-cell">{user_comm}</div>
        <div class="pt-cell">{partner_comm}</div>
      </div>
      <div class="pt-row">
        <div class="pt-cell pt-label">{L("爱的语言","Love language")}</div>
        <div class="pt-cell">{user_lang}</div>
        <div class="pt-cell">{partner_lang}</div>
      </div>
    </div>
    {pursue_html}
    {ea_html}
    {lang_mismatch_html}"""


def render_strategist(strategist):
    core    = escape_html(strategist.get("core_problem", ""))
    stops   = strategist.get("stop_doing", [])
    starts  = strategist.get("start_doing", [])
    roadmap = escape_html(strategist.get("roadmap", ""))
    walkaway = strategist.get("walkaway_point", {})

    def render_stop_item(s):
        if isinstance(s, dict):
            action = escape_html(s.get("action", ""))
            reason = escape_html(s.get("reason", ""))
            quote  = escape_html(s.get("quote", ""))
            html   = f'<li class="strategy-stop-item">❌ {action}'
            if reason:
                html += f'<div class="strategy-reason">{reason}</div>'
            if quote:
                html += f'<div class="strategy-quote">"{quote}"</div>'
            return html + '</li>'
        return f'<li class="strategy-stop-item">❌ {escape_html(str(s))}</li>'

    def render_start_item(s):
        if isinstance(s, dict):
            action = escape_html(s.get("action", ""))
            timing = escape_html(s.get("timing", ""))
            reason = escape_html(s.get("reason", ""))
            script = escape_html(s.get("script", ""))
            html   = f'<li class="strategy-start-item">✅ {action}'
            if timing:
                html += f'<div class="strategy-timing">⏰ {L("时机","Timing")}: {timing}</div>'
            if reason:
                html += f'<div class="strategy-reason">{reason}</div>'
            if script:
                html += f'<div class="strategy-script">{L("Script", "Script")}: "{script}"</div>'
            return html + '</li>'
        return f'<li class="strategy-start-item">✅ {escape_html(str(s))}</li>'

    stops_html  = "\n".join(render_stop_item(s) for s in stops)
    starts_html = "\n".join(render_start_item(s) for s in starts)

    walkaway_html = ""
    if walkaway and isinstance(walkaway, dict):
        wa_tf      = escape_html(walkaway.get("timeframe", ""))
        wa_trigger = escape_html(fmt_val(walkaway, key="trigger") or walkaway.get("trigger", ""))
        wa_reason  = escape_html(fmt_val(walkaway, key="reason") or walkaway.get("reason", ""))
        if wa_tf or wa_trigger or wa_reason:
            walkaway_html = f"""
      <div class="walkaway-card">
        <div class="walkaway-label">🚩 {L("止损红线","Walk-away point")}</div>
        {f'<p class="walkaway-trigger">If within <strong>{wa_tf}</strong> they still: {wa_trigger}</p>' if wa_trigger and wa_tf else ''}
        {f'<p class="walkaway-reason">{wa_reason}</p>' if wa_reason else ''}
      </div>"""

    return f"""
    <div class="strategist-wrap">
      <div class="core-problem-card">
        <div class="core-problem-label">{L("核心问题","Core issue")}</div>
        <p class="core-problem-text">{core}</p>
      </div>
      <div class="strategy-grid">
        <div class="strategy-col">
          <div class="strategy-col-title stop-title">{L("立即停止","Stop")}</div>
          <ul class="strategy-list">{stops_html}</ul>
        </div>
        <div class="strategy-col">
          <div class="strategy-col-title start-title">{L("立即开始","Start")}</div>
          <ul class="strategy-list">{starts_html}</ul>
        </div>
      </div>
      <div class="roadmap-card">
        <div class="roadmap-label">{L("推进路线图","Roadmap")}</div>
        <p class="roadmap-text">{roadmap}</p>
      </div>
      {walkaway_html}
    </div>"""


def render_key_findings(key_findings):
    if not key_findings:
        return f'<p style="color:var(--text-subtle);font-size:13px;">{L("暂无鉴定发现","No key findings yet.")}</p>'

    items = []
    for i, f in enumerate(key_findings):
        title    = escape_html(f.get("title", L(f"发现{i+1}", f"Finding {i+1}")))
        quote    = escape_html(f.get("quote", ""))
        analysis = escape_html(f.get("analysis", ""))
        items.append(f"""
        <div class="finding-card">
          <div class="finding-index">{i+1:02d}</div>
          <div class="finding-body">
            <div class="finding-title">{title}</div>
            {f'<blockquote class="finding-quote">"{quote}"</blockquote>' if quote else ''}
            <p class="finding-analysis">{analysis}</p>
          </div>
        </div>""")
    return "\n".join(items)


def render_relationship_stage(rel_stage):
    """渲染关系阶段时间线"""
    if not rel_stage:
        return ""
    stage       = rel_stage.get("stage", "")
    description = escape_html(rel_stage.get("stage_description", ""))
    is_situ     = rel_stage.get("is_situationship", False)
    situ_ev     = escape_html(rel_stage.get("situationship_evidence", ""))
    stage_risk  = escape_html(rel_stage.get("stage_risk", ""))
    adv_path    = escape_html(fmt_val(rel_stage.get("advancement_path"), key="reason"))

    stages = ["First contact", "Warming up", "Push-pull", "Pre-label", "Official", "Maintenance", "Cooling off"]
    current_idx = stages.index(stage) if stage in stages else -1

    nodes_html = ""
    for i, s in enumerate(stages):
        is_current = (i == current_idx)
        cls = "stage-node active" if is_current else "stage-node"
        label_cls = "stage-label active-label" if is_current else "stage-label"
        nodes_html += f'<div class="{cls}"><div class="stage-dot"></div><div class="{label_cls}">{escape_html(s)}</div></div>'

    situ_badge = ""
    if is_situ:
        situ_badge = f"""
      <div class="situ-badge">
        <span>⚠ Pre-label zone</span> · Everything but the title
      </div>
      {f'<p class="stage-evidence">Evidence: {situ_ev}</p>' if situ_ev else ''}"""

    risk_html = f'<div class="stage-risk-row"><span class="stage-risk-label">Current risk</span> <span class="stage-risk-text">{stage_risk}</span></div>' if stage_risk else ""
    adv_html  = f'<div class="stage-adv-row"><span class="stage-adv-label">Path forward</span> <span class="stage-adv-text">{adv_path}</span></div>' if adv_path else ""

    return f"""
    <div class="stage-wrap">
      <div class="stage-timeline">{nodes_html}</div>
      {situ_badge}
      <div class="stage-desc">{description}</div>
      {risk_html}
      {adv_html}
    </div>"""


def render_emotional_asymmetry(asym):
    """渲染情感不对称分析"""
    if not asym:
        return ""
    score       = asym.get("symmetry_score", 5)
    anchor      = asym.get("anchor_person", "me")
    anchor_desc = escape_html(asym.get("anchor_description", ""))
    conflict    = escape_html(asym.get("conflict_pattern", ""))
    power_dyn   = escape_html(asym.get("power_dynamics", ""))
    turning     = asym.get("key_turning_point", {})

    score_pct = int(score / 10 * 100)
    anchor_label = "You" if anchor == "me" else "Them"
    float_label  = "Them" if anchor == "me" else "You"

    score_color = "#a855f7" if score >= 7 else ("#eab308" if score >= 4 else "#ef4444")

    turning_html = ""
    if turning and turning.get("date"):
        t_date  = escape_html(turning.get("date", ""))
        t_event = escape_html(turning.get("event", ""))
        turning_html = f"""
      <div class="asym-turning">
        <span class="asym-turning-label">⚡ Key turning point</span>
        <span class="asym-turning-date">{t_date}</span>
        <p class="asym-turning-event">{t_event}</p>
      </div>"""

    power_html = f'<div class="asym-power"><span class="asym-power-label">Power dynamic</span> {power_dyn}</div>' if power_dyn else ""

    return f"""
    <div class="asym-wrap">
      <div class="asym-score-row">
        <div class="asym-score-info">
          <div class="asym-score-val" style="color:{score_color}">{score}<span style="font-size:.5em;font-weight:500;color:var(--text-muted)">/10</span></div>
          <div class="asym-score-label">Emotional symmetry</div>
        </div>
        <div class="asym-roles">
          <span class="asym-role anchor-role">⚓ {anchor_label} = anchor</span>
          <span class="asym-role float-role">🪁 {float_label} = float</span>
        </div>
      </div>
      <div class="asym-bar-track"><div class="asym-bar-fill" style="width:{score_pct}%;background:{score_color};"></div></div>
      {f'<p class="asym-anchor-desc">{anchor_desc}</p>' if anchor_desc else ''}
      {f'<div class="asym-conflict"><span class="asym-conflict-label">Conflict pattern</span> {conflict}</div>' if conflict else ''}
      {power_html}
      {turning_html}
    </div>"""


def render_personality_portrait(portrait, contact_name):
    """渲染人格深度画像"""
    if not portrait:
        return ""

    def render_person(person_data, label):
        if not person_data:
            return ""
        core_traits = person_data.get("core_traits", [])
        core_needs  = escape_html(person_data.get("core_needs", ""))
        defenses    = person_data.get("defense_mechanisms", [])
        b5          = person_data.get("big_five_sketch", {})
        trust       = escape_html(person_data.get("trust_architecture", ""))

        traits_html = "".join(f'<span class="trait-chip">{escape_html(t)}</span>' for t in core_traits)

        defenses_html = ""
        for d in defenses:
            dtype   = escape_html(d.get("type", ""))
            trigger = escape_html(d.get("trigger", ""))
            evidence= escape_html(d.get("evidence", ""))
            meaning = escape_html(d.get("real_meaning", ""))
            defenses_html += f"""
          <div class="defense-item">
            <div class="defense-type">{dtype}</div>
            <div class="defense-detail">Trigger: {trigger}</div>
            {f'<div class="defense-quote">"{evidence}"</div>' if evidence else ''}
            {f'<div class="defense-meaning">What it really means: {meaning}</div>' if meaning else ''}
          </div>"""

        b5_html = ""
        if b5:
            b5_map = {
                "conscientiousness": "Conscientiousness",
                "neuroticism": "Neuroticism",
                "agreeableness": "Agreeableness",
                "openness": "Openness",
                "extraversion": "Extraversion"
            }
            b5_rows = ""
            for key, label_cn in b5_map.items():
                val = escape_html(b5.get(key, ""))
                if val:
                    level = val.split(" ")[0] if " " in val or "—" in val else val[:1]
                    level_color = {"高": "#a855f7", "中": "#6b7280", "低": "#3b82f6", "High": "#a855f7", "Medium": "#6b7280", "Low": "#3b82f6"}.get(level, "#6b7280")
                    b5_rows += f'<div class="b5-row"><span class="b5-label">{label_cn}</span><span class="b5-val" style="color:{level_color}">{val}</span></div>'
            b5_html = f'<div class="b5-section">{b5_rows}</div>'

        return f"""
        <div class="portrait-person">
          <div class="portrait-person-title">{label}</div>
          <div class="portrait-traits">{traits_html}</div>
          {f'<div class="portrait-needs"><span class="needs-label">Core needs</span> {core_needs}</div>' if core_needs else ''}
          {f'<div class="portrait-defenses-title">Defense mechanisms</div>{defenses_html}' if defenses_html else ''}
          {b5_html}
          {f'<div class="portrait-trust"><span class="trust-label">Trust architecture</span> {trust}</div>' if trust else ''}
        </div>"""

    # 需求-行为解码
    needs_map_html = ""
    user_data    = portrait.get("user", {})
    partner_data = portrait.get("partner", {})
    partner_needs_map = partner_data.get("needs_behavior_map", [])
    if partner_needs_map:
        items = ""
        for m in partner_needs_map:
            behavior = escape_html(m.get("behavior", ""))
            need     = escape_html(m.get("need", ""))
            decode   = escape_html(m.get("decode", ""))
            items += f"""
        <div class="nbm-item">
          <div class="nbm-behavior">"{behavior}"</div>
          <div class="nbm-arrow">↓</div>
          <div class="nbm-need">{need}</div>
          {f'<div class="nbm-decode">{decode}</div>' if decode else ''}
        </div>"""
        needs_map_html = f'<div class="nbm-section"><div class="nbm-title">Behavior decode: what they actually needed</div><div class="nbm-list">{items}</div></div>'

    user_html    = render_person(user_data, "You")
    partner_html = render_person(partner_data, escape_html(contact_name))

    return f"""
    <div class="portrait-grid">
      {user_html}
      {partner_html}
    </div>
    {needs_map_html}"""


def render_language_patterns(lang_patterns, linguistic_stats, contact_name):
    """渲染语言模式分析"""
    if not lang_patterns:
        return ""
    hedging      = escape_html(lang_patterns.get("hedging_density", ""))
    future_ori   = escape_html(lang_patterns.get("future_orientation", ""))
    valence      = escape_html(lang_patterns.get("emotional_valence_ratio", ""))
    conditional  = escape_html(lang_patterns.get("conditional_density", ""))
    key_finding  = escape_html(lang_patterns.get("key_linguistic_finding", ""))

    density_color = {"高": "#ef4444", "中": "#eab308", "低": "#22c55e", "High": "#ef4444", "Medium": "#eab308", "Low": "#22c55e"}

    hedging_color     = density_color.get(hedging.split(" ")[0] if hedging else "", "#6b7280")
    conditional_color = density_color.get(conditional.split(" ")[0] if conditional else "", "#6b7280")

    future_color = {"真实期待": "#22c55e", "虚假承诺": "#ef4444", "中性": "#6b7280", "Real hope": "#22c55e", "Empty promise": "#ef4444", "Neutral": "#6b7280"}.get(future_ori, "#6b7280")

    # 从统计数据补充数值
    we_me    = linguistic_stats.get("pronoun_we_count", {}).get("me", 0)
    we_them  = linguistic_stats.get("pronoun_we_count", {}).get("them", 0)
    rev_me   = linguistic_stats.get("revoke_count", {}).get("me", 0)
    rev_them = linguistic_stats.get("revoke_count", {}).get("them", 0)

    return f"""
    <div class="lang-wrap">
      <div class="lang-cards">
        <div class="lang-card">
          <div class="lang-card-label">Hedging density</div>
          <div class="lang-card-val" style="color:{hedging_color}">{hedging or "—"}</div>
          <div class="lang-card-sub">maybe / might / feel / seems</div>
        </div>
        <div class="lang-card">
          <div class="lang-card-label">Conditional density</div>
          <div class="lang-card-val" style="color:{conditional_color}">{conditional or "—"}</div>
          <div class="lang-card-sub">if / when / suppose</div>
        </div>
        <div class="lang-card">
          <div class="lang-card-label">Future orientation</div>
          <div class="lang-card-val" style="color:{future_color};font-size:14px">{future_ori or "—"}</div>
          <div class="lang-card-sub">later / someday / waiting for you</div>
        </div>
        <div class="lang-card">
          <div class="lang-card-label">Emotional valence</div>
          <div class="lang-card-val" style="font-size:13px">{valence or "—"}</div>
          <div class="lang-card-sub">positive vs negative emotion words</div>
        </div>
      </div>
      <div class="lang-stats-row">
        <span class="lang-stat-item">"We/us": You {we_me} / Them {we_them}</span>
        <span class="lang-stat-sep">·</span>
        <span class="lang-stat-item">Unsent: You {rev_me} / Them {rev_them}</span>
      </div>
      {f'<div class="lang-finding"><span class="lang-finding-label">Linguistic insight</span><p>{key_finding}</p></div>' if key_finding else ''}
    </div>"""


def render_patriarch_wisdom(wisdom):
    """渲染祖师爷寄语（童锦程视角）"""
    if not wisdom:
        return ""

    situation = escape_html(wisdom.get("situation_read", ""))
    tactics   = wisdom.get("advance_tactics", [])
    fatal_mistake = wisdom.get("fatal_mistake", "")
    if isinstance(fatal_mistake, dict):
        mistake = escape_html(fatal_mistake.get("value") or fatal_mistake.get("reason", ""))
    else:
        mistake = escape_html(fatal_mistake)
    quote     = escape_html(wisdom.get("closing_quote", ""))

    tactics_html = ""
    for i, t in enumerate(tactics, 1):
        title  = escape_html(t.get("title", ""))
        logic  = escape_html(t.get("logic", ""))
        action = escape_html(t.get("action", ""))
        tactics_html += f"""
        <div class="patriarch-tactic">
          <div class="patriarch-tactic-num">{i:02d}</div>
          <div class="patriarch-tactic-body">
            <div class="patriarch-tactic-title">「{title}」</div>
            {f'<p class="patriarch-tactic-logic">{logic}</p>' if logic else ''}
            {f'<div class="patriarch-tactic-action">怎么做：{action}</div>' if action else ''}
          </div>
        </div>"""

    return f"""
    <div class="patriarch-wrap">
      <div class="patriarch-avatar-row">
        <div class="patriarch-avatar">👴</div>
        <div class="patriarch-identity">
          <div class="patriarch-name">童锦程 · 深情祖师爷</div>
          <div class="patriarch-subtitle">街头智慧 · 真诚才是最高级的套路</div>
        </div>
      </div>

      {f'<div class="patriarch-read"><span class="patriarch-read-label">读局</span><p class="patriarch-read-text">{situation}</p></div>' if situation else ''}

      {f'<div class="patriarch-tactics-title">三条实招</div><div class="patriarch-tactics">{tactics_html}</div>' if tactics_html else ''}

      {f'''<div class="patriarch-mistake">
        <div class="patriarch-mistake-label">⚠️ 必须改掉的一件事</div>
        <p class="patriarch-mistake-text">{mistake}</p>
      </div>''' if mistake else ''}

      {f'<blockquote class="patriarch-quote">「{quote}」</blockquote>' if quote else ''}
    </div>"""


def render_html(stats, analysis, contact_name):
    stats = normalize_stats(stats)
    scores    = stats.get("scores", {})
    simp      = scores.get("simp_index", 0)
    loved     = scores.get("loved_index", 0)
    cold      = scores.get("cold_index", 0)
    basic     = stats.get("basic", {})
    initiative = stats.get("initiative", stats.get("initiation", {}))
    reply     = stats.get("reply_speed", {})
    bombing   = stats.get("bombing", {})
    goodnight = stats.get("goodnight", {})
    msg_len   = stats.get("message_length", {})
    linguistic_stats = stats.get("linguistic", {})

    si = analysis.get("score_interpretation", {})
    relationship_type  = escape_html(analysis.get("relationship_type", analysis.get("title", L("未知", "Unknown"))))
    relationship_label = escape_html(analysis.get("relationship_label", analysis.get("title", "")))
    relationship_trend = escape_html(analysis.get("relationship_trend", ""))
    verdict            = escape_html(analysis.get("verdict", analysis.get("overall_verdict", "")))
    simp_description   = escape_html(analysis.get("simp_description") or si.get("pursuit", {}).get("read", ""))
    love_description   = escape_html(analysis.get("love_description") or si.get("investment", {}).get("read", ""))

    replay = build_replay_chart(stats, analysis)
    replay_js = json.dumps(replay, ensure_ascii=False) if replay else ""
    phases_html = render_macro_phases(replay.get("phases", []) if replay else [])
    headline = (replay or {}).get("headline", "")
    time_series_html = render_time_series_section(replay_js, phases_html, headline)
    time_series_script = render_time_series_script(replay_js)
    chapters_html = render_relationship_chapters(analysis.get("relationship_timeline", {}))

    sternberg_html         = render_sternberg(analysis.get("sternberg", {}))
    gottman_html           = render_gottman(analysis.get("gottman", {}))
    personality_html       = render_personality(analysis.get("personality", {}), contact_name)
    strategist_html        = render_strategist(analysis.get("strategist", {}))
    findings_html          = render_key_findings(analysis.get("key_findings", []))
    relationship_stage_html = render_relationship_stage(analysis.get("relationship_stage"))
    emotional_asym_html    = render_emotional_asymmetry(analysis.get("emotional_asymmetry"))
    portrait_html          = render_personality_portrait(analysis.get("personality_portrait"), contact_name)
    lang_patterns_html     = render_language_patterns(
        analysis.get("language_patterns"), linguistic_stats, contact_name
    )

    chart = build_chart_data(stats)
    chart_data_js = json.dumps(chart, ensure_ascii=False)
    date_str = datetime.now().strftime("%Y.%m.%d")

    date_range = basic.get("date_range", ["?", "?"])
    total_days = basic.get("total_days", 1)
    my_ratio   = int(basic.get("my_ratio", 0) * 100)
    their_ratio = int(basic.get("their_ratio", 0) * 100)
    speed_ratio = reply.get("speed_ratio", 1)

    trend_icon = {
        L("升温中", "Heating up"): "🔥",
        L("平稳维持", "Steady"): "➡️",
        L("逐渐降温", "Cooling off"): "❄️",
        L("已经凉透", "Gone cold"): "💀",
        "Heating up": "🔥", "Steady": "➡️", "Cooling off": "❄️", "Gone cold": "💀",
    }.get(analysis.get("relationship_trend", ""), "📊")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Relationship Ball Knower · {escape_html(contact_name)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
  :root {{
    --bg: #0a0a0f;
    --surface: #111118;
    --surface-2: #18181f;
    --border: rgba(255,255,255,0.06);
    --border-hover: rgba(255,255,255,0.12);
    --text: #f0f0f5;
    --text-muted: #6b6b80;
    --text-subtle: #3a3a4a;
    --accent-1: #a855f7;
    --accent-2: #ec4899;
    --accent-3: #3b82f6;
    --accent-warm: #f59e0b;
    --grad-love: linear-gradient(135deg, #a855f7, #ec4899);
    --grad-simp: linear-gradient(135deg, #f59e0b, #ef4444);
    --grad-cold: linear-gradient(135deg, #3b82f6, #06b6d4);
    --radius: 16px;
    --radius-sm: 10px;
  }}

  * {{ margin: 0; padding: 0; box-sizing: border-box; }}

  body {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    background: var(--bg);
    color: var(--text);
    min-height: 100vh;
    -webkit-font-smoothing: antialiased;
  }}

  /* ── Hero ── */
  .hero {{
    position: relative;
    overflow: hidden;
    padding: 80px 24px 64px;
    text-align: center;
    border-bottom: 1px solid var(--border);
  }}
  .hero::before {{
    content: '';
    position: absolute;
    inset: 0;
    background:
      radial-gradient(ellipse 60% 50% at 30% 0%, rgba(168,85,247,.18) 0%, transparent 70%),
      radial-gradient(ellipse 60% 50% at 70% 0%, rgba(236,72,153,.18) 0%, transparent 70%);
    pointer-events: none;
  }}
  .hero-eyebrow {{
    font-size: 11px;
    font-weight: 600;
    letter-spacing: .15em;
    text-transform: uppercase;
    color: var(--text-muted);
    margin-bottom: 20px;
  }}
  .hero-title {{
    font-size: clamp(48px, 10vw, 96px);
    font-weight: 900;
    line-height: 1;
    letter-spacing: -.03em;
    background: var(--grad-love);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    margin-bottom: 16px;
  }}
  .hero-contact {{
    font-size: 20px;
    font-weight: 500;
    color: var(--text-muted);
    margin-bottom: 8px;
  }}
  .hero-contact span {{ color: var(--text); font-weight: 700; }}
  .hero-date {{ font-size: 13px; color: var(--text-subtle); }}

  /* ── Layout ── */
  .container {{ max-width: 960px; margin: 0 auto; padding: 48px 24px 80px; }}
  .section {{ margin-bottom: 64px; }}
  .section-label {{
    font-size: 11px;
    font-weight: 600;
    letter-spacing: .12em;
    text-transform: uppercase;
    color: var(--text-subtle);
    margin-bottom: 20px;
  }}

  /* ── Score Hero Cards ── */
  .score-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }}
  .score-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 28px 20px;
    text-align: center;
    position: relative;
    overflow: hidden;
    transition: border-color .2s;
  }}
  .score-card:hover {{ border-color: var(--border-hover); }}
  .score-card::before {{
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 2px;
  }}
  .score-card.simp::before {{ background: var(--grad-simp); }}
  .score-card.loved::before {{ background: var(--grad-love); }}
  .score-card.cold::before {{ background: var(--grad-cold); }}
  .score-emoji {{ font-size: 24px; margin-bottom: 12px; }}
  .score-label {{ font-size: 11px; font-weight: 600; color: var(--text-muted); letter-spacing: .08em; text-transform: uppercase; margin-bottom: 8px; }}
  .score-value {{ font-size: 56px; font-weight: 900; line-height: 1; letter-spacing: -.04em; }}
  .score-card.simp .score-value {{ background: var(--grad-simp); -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text; }}
  .score-card.loved .score-value {{ background: var(--grad-love); -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text; }}
  .score-card.cold .score-value {{ background: var(--grad-cold); -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text; }}
  .score-bar {{
    margin-top: 16px;
    height: 3px;
    background: var(--surface-2);
    border-radius: 99px;
    overflow: hidden;
  }}
  .score-bar-fill {{ height: 100%; border-radius: 99px; }}
  .score-card.simp .score-bar-fill {{ background: var(--grad-simp); }}
  .score-card.loved .score-bar-fill {{ background: var(--grad-love); }}
  .score-card.cold .score-bar-fill {{ background: var(--grad-cold); }}

  /* ── 成分表 ── */
  .ingredient-list {{ display: flex; flex-direction: column; gap: 14px; }}
  .ingredient-row {{
    display: grid;
    grid-template-columns: 110px 1fr 52px;
    align-items: center;
    gap: 14px;
  }}
  .ingredient-name {{ font-size: 13px; font-weight: 500; color: var(--text-muted); }}
  .ingredient-track {{
    height: 6px;
    background: var(--surface-2);
    border-radius: 99px;
    overflow: hidden;
  }}
  .ingredient-fill {{ height: 100%; border-radius: 99px; }}
  .i-simp {{ background: var(--grad-simp); }}
  .i-loved {{ background: var(--grad-love); }}
  .i-cold {{ background: var(--grad-cold); }}
  .i-tool {{ background: linear-gradient(90deg, #374151, #6b7280); }}
  .ingredient-pct {{ font-size: 14px; font-weight: 700; text-align: right; }}

  /* ── Stat Grid ── */
  .stat-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }}
  @media(min-width:640px) {{ .stat-grid {{ grid-template-columns: repeat(4, 1fr); }} }}
  .stat-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    padding: 20px 16px;
    transition: border-color .2s;
  }}
  .stat-card:hover {{ border-color: var(--border-hover); }}
  .stat-meta {{ font-size: 11px; font-weight: 500; color: var(--text-subtle); letter-spacing: .05em; text-transform: uppercase; margin-bottom: 10px; }}
  .stat-main {{ font-size: 28px; font-weight: 800; letter-spacing: -.02em; line-height: 1; }}
  .stat-sub {{ font-size: 11px; color: var(--text-muted); margin-top: 6px; line-height: 1.5; }}

  /* ── Compare Bars ── */
  .compare-list {{ display: flex; flex-direction: column; gap: 20px; }}
  .compare-row {{ }}
  .compare-header {{
    display: flex;
    justify-content: space-between;
    font-size: 12px;
    font-weight: 600;
    color: var(--text-muted);
    margin-bottom: 8px;
  }}
  .compare-track {{
    position: relative;
    height: 8px;
    background: var(--surface-2);
    border-radius: 99px;
    overflow: hidden;
  }}
  .compare-you {{
    position: absolute;
    left: 0; top: 0; bottom: 0;
    border-radius: 99px;
    background: var(--grad-simp);
  }}
  .compare-them {{
    position: absolute;
    right: 0; top: 0; bottom: 0;
    border-radius: 99px;
    background: var(--grad-love);
  }}

  /* ── Danger Warnings ── */
  .warning-card {{
    border: 1px solid;
    border-radius: var(--radius-sm);
    padding: 18px 20px;
    margin-bottom: 12px;
  }}
  .warning-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 10px;
  }}
  .warning-type {{
    font-size: 14px;
    font-weight: 700;
    color: var(--text);
  }}
  .warning-badge {{
    font-size: 11px;
    font-weight: 700;
    border: 1px solid;
    border-radius: 99px;
    padding: 3px 10px;
    letter-spacing: .06em;
  }}
  .warning-evidence {{
    font-size: 13px;
    line-height: 1.7;
    color: var(--text-muted);
  }}

  /* ── Sternberg ── */
  .sternberg-wrap {{ display: flex; flex-direction: column; gap: 16px; }}
  .sternberg-row {{
    display: grid;
    grid-template-columns: 130px 1fr 40px;
    align-items: center;
    gap: 14px;
  }}
  .sternberg-label {{ font-size: 12px; font-weight: 600; color: var(--text-muted); }}
  .sternberg-track {{
    height: 8px;
    background: var(--surface-2);
    border-radius: 99px;
    overflow: hidden;
  }}
  .sternberg-fill {{ height: 100%; border-radius: 99px; }}
  .s-passion    {{ background: linear-gradient(90deg, #ec4899, #f97316); }}
  .s-intimacy   {{ background: linear-gradient(90deg, #a855f7, #3b82f6); }}
  .s-commitment {{ background: linear-gradient(90deg, #22c55e, #06b6d4); }}
  .sternberg-val {{ font-size: 14px; font-weight: 700; text-align: right; color: var(--text-muted); }}
  .sternberg-type {{
    margin-top: 8px;
    font-size: 14px;
    font-weight: 600;
    color: var(--accent-1);
    padding: 10px 16px;
    background: rgba(168,85,247,.08);
    border: 1px solid rgba(168,85,247,.15);
    border-radius: var(--radius-sm);
  }}

  /* ── Gottman ── */
  .gottman-wrap {{ display: flex; flex-direction: column; gap: 14px; }}
  .gottman-ratio-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .gottman-ratio-val {{
    font-size: 40px;
    font-weight: 900;
    letter-spacing: -.03em;
    color: var(--text);
  }}
  .gottman-ratio-label {{ font-size: 11px; color: var(--text-muted); margin-top: 4px; }}
  .gottman-risk-badge {{
    font-size: 12px;
    font-weight: 700;
    border: 1px solid;
    border-radius: 99px;
    padding: 6px 14px;
    letter-spacing: .06em;
  }}
  .gottman-bar-track {{
    height: 6px;
    background: var(--surface-2);
    border-radius: 99px;
    overflow: hidden;
  }}
  .gottman-bar-fill {{ height: 100%; border-radius: 99px; }}
  .gottman-horsemen-label {{ font-size: 11px; font-weight: 600; color: var(--text-subtle); letter-spacing: .08em; text-transform: uppercase; margin-top: 4px; }}
  .gottman-horsemen {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 4px; }}
  .horseman-chip {{
    font-size: 12px;
    font-weight: 600;
    color: #ef4444;
    background: rgba(239,68,68,.1);
    border: 1px solid rgba(239,68,68,.2);
    border-radius: 99px;
    padding: 4px 12px;
  }}

  /* ── Personality Table ── */
  .personality-table {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    overflow: hidden;
    margin-bottom: 16px;
  }}
  .pt-row {{
    display: grid;
    grid-template-columns: 90px 1fr 1fr;
    border-bottom: 1px solid var(--border);
  }}
  .pt-row:last-child {{ border-bottom: none; }}
  .pt-cell {{
    padding: 14px 16px;
    font-size: 13px;
    color: var(--text-muted);
    border-right: 1px solid var(--border);
  }}
  .pt-cell:last-child {{ border-right: none; }}
  .pt-header .pt-cell {{ font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--text-subtle); }}
  .pt-you   {{ color: #f59e0b !important; font-weight: 600; }}
  .pt-them  {{ color: #a855f7 !important; font-weight: 600; }}
  .pt-label {{ font-weight: 600; color: var(--text-subtle) !important; font-size: 11px !important; text-transform: uppercase; letter-spacing: .06em; }}
  .pursue-alert {{
    font-size: 13px;
    line-height: 1.7;
    color: #f97316;
    background: rgba(249,115,22,.08);
    border: 1px solid rgba(249,115,22,.2);
    border-radius: var(--radius-sm);
    padding: 14px 16px;
    margin-bottom: 12px;
  }}
  .lang-mismatch-alert {{
    font-size: 13px;
    line-height: 1.7;
    color: #eab308;
    background: rgba(234,179,8,.08);
    border: 1px solid rgba(234,179,8,.2);
    border-radius: var(--radius-sm);
    padding: 14px 16px;
  }}

  /* ── Strategist ── */
  .strategist-wrap {{ display: flex; flex-direction: column; gap: 16px; }}
  .core-problem-card {{
    background: rgba(168,85,247,.06);
    border: 1px solid rgba(168,85,247,.15);
    border-radius: var(--radius-sm);
    padding: 20px;
  }}
  .core-problem-label {{ font-size: 11px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: var(--accent-1); margin-bottom: 10px; }}
  .core-problem-text {{ font-size: 14px; line-height: 1.8; color: var(--text-muted); }}
  .strategy-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  @media(max-width:560px) {{ .strategy-grid {{ grid-template-columns: 1fr; }} }}
  .strategy-col {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    padding: 18px;
  }}
  .strategy-col-title {{ font-size: 11px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; margin-bottom: 14px; }}
  .stop-title  {{ color: #ef4444; }}
  .start-title {{ color: #22c55e; }}
  .strategy-list {{ list-style: none; display: flex; flex-direction: column; gap: 10px; }}
  .strategy-stop-item,
  .strategy-start-item {{ font-size: 13px; line-height: 1.7; color: var(--text-muted); }}
  .roadmap-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    padding: 20px;
  }}
  .roadmap-label {{ font-size: 11px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: var(--accent-3); margin-bottom: 10px; }}
  .roadmap-text {{ font-size: 14px; line-height: 1.9; color: var(--text-muted); }}

  /* ── Findings ── */
  .findings-list {{ display: flex; flex-direction: column; gap: 12px; }}
  .finding-card {{
    display: grid;
    grid-template-columns: 40px 1fr;
    gap: 16px;
    align-items: start;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    padding: 20px;
    transition: border-color .2s;
  }}
  .finding-card:hover {{ border-color: var(--border-hover); }}
  .finding-index {{
    font-size: 11px;
    font-weight: 700;
    color: var(--text-subtle);
    font-variant-numeric: tabular-nums;
    letter-spacing: .05em;
    padding-top: 2px;
  }}
  .finding-title {{ font-size: 14px; font-weight: 700; color: var(--text); margin-bottom: 10px; }}
  .finding-quote {{
    font-size: 13px;
    font-style: italic;
    color: var(--accent-1);
    border-left: 2px solid rgba(168,85,247,.4);
    padding-left: 12px;
    margin-bottom: 10px;
    line-height: 1.6;
  }}
  .finding-analysis {{ font-size: 13px; line-height: 1.7; color: var(--text-muted); }}

  /* ── Verdict ── */
  .verdict-card {{
    position: relative;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 48px 40px;
    text-align: center;
    overflow: hidden;
  }}
  .verdict-card::before {{
    content: '';
    position: absolute;
    inset: 0;
    background: radial-gradient(ellipse 80% 60% at 50% 100%, rgba(168,85,247,.08) 0%, transparent 70%);
    pointer-events: none;
  }}
  .verdict-meta-row {{
    display: flex;
    justify-content: center;
    gap: 10px;
    flex-wrap: wrap;
    margin-bottom: 20px;
  }}
  .verdict-type-badge {{
    display: inline-block;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: .12em;
    text-transform: uppercase;
    color: var(--accent-1);
    background: rgba(168,85,247,.12);
    border: 1px solid rgba(168,85,247,.2);
    border-radius: 99px;
    padding: 6px 14px;
  }}
  .verdict-trend-badge {{
    display: inline-block;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: .08em;
    color: var(--text-muted);
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-radius: 99px;
    padding: 6px 14px;
  }}
  .verdict-type {{
    font-size: clamp(32px, 6vw, 52px);
    font-weight: 900;
    letter-spacing: -.03em;
    background: var(--grad-love);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    margin-bottom: 8px;
  }}
  .verdict-label {{
    font-size: 15px;
    color: var(--text-muted);
    margin-bottom: 28px;
  }}
  .verdict-divider {{
    width: 40px;
    height: 1px;
    background: var(--border);
    margin: 0 auto 28px;
  }}
  .verdict-text {{
    font-size: 16px;
    line-height: 1.8;
    color: var(--text-muted);
    max-width: 600px;
    margin: 0 auto;
  }}

  /* ── Charts ── */
  .chart-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 28px;
  }}
  .chart-title {{ font-size: 13px; font-weight: 600; color: var(--text-muted); margin-bottom: 20px; }}
  .chart-wrap {{ position: relative; height: 180px; }}
  .intensity-ribbon {{
    display: none;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(8px, 1fr));
    gap: 2px;
    height: 28px;
    margin-top: 14px;
  }}
  .intensity-bar {{ border-radius: 6px; min-height: 8px; }}
  .macro-phases {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: 10px;
    margin-bottom: 18px;
  }}
  .phase-seg {{
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    padding: 12px;
  }}
  .phase-dates {{ font-size: 10px; color: var(--accent-warm); font-weight: 700; letter-spacing: .06em; }}
  .phase-title {{ font-size: 13px; font-weight: 800; margin: 6px 0 4px; line-height: 1.3; }}
  .phase-summary {{ font-size: 11px; color: var(--text-muted); line-height: 1.55; }}
  .replay-phase-title {{
    margin-top: 16px;
    font-size: 15px;
    font-weight: 800;
    color: var(--accent-1);
    letter-spacing: -.01em;
  }}
  .replay-narrative {{
    margin-top: 14px;
    font-size: 14px;
    line-height: 1.75;
    color: #e0dce8;
    font-style: italic;
    min-height: 2.5em;
    padding: 12px 14px;
    background: rgba(168,85,247,.06);
    border-radius: var(--radius-sm);
    border-left: 3px solid var(--accent-1);
  }}

  /* ── 理论卡片 ── */
  .theory-card {{
    background: rgba(168,85,247,.06);
    border: 1px solid rgba(168,85,247,.15);
    border-radius: var(--radius-sm);
    padding: 14px 16px;
    margin-bottom: 16px;
    font-size: 13px;
    line-height: 1.75;
    color: #d4d4e8;
  }}
  .theory-card-title {{ font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--accent-1); margin-bottom: 8px; }}
  .theory-card-body b {{ color: var(--text); }}

  /* ── 时间线回放 ── */
  .replay-layout {{ display: grid; grid-template-columns: 1fr 300px; gap: 16px; }}
  @media (max-width: 900px) {{ .replay-layout {{ grid-template-columns: 1fr; }} }}
  .replay-controls {{ display: flex; align-items: center; gap: 10px; margin-bottom: 12px; flex-wrap: wrap; }}
  .replay-btn {{ background: var(--grad-love); border: none; color: #fff; font-weight: 700; font-size: 12px; padding: 8px 14px; border-radius: 99px; cursor: pointer; }}
  .replay-btn.ghost {{ background: transparent; border: 1px solid var(--border); color: var(--text-muted); }}
  .replay-slider {{ flex: 1; min-width: 120px; accent-color: var(--accent-1); }}
  .replay-cursor {{ font-size: 11px; color: var(--text-muted); min-width: 88px; }}
  .replay-stats {{ font-size: 11px; color: var(--text-muted); margin-left: auto; white-space: nowrap; }}
  .replay-chart-wrap {{ height: 300px; }}
  .replay-events {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 14px; max-height: 420px; overflow-y: auto; }}
  .replay-events-title {{ font-size: 11px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: var(--text-subtle); margin-bottom: 12px; }}
  .event-list {{ display: flex; flex-direction: column; gap: 10px; }}
  .event-card {{ background: var(--surface-2); border: 1px solid var(--border); border-radius: var(--radius-sm); padding: 12px; cursor: pointer; transition: border-color .2s, transform .15s; }}
  .event-card:hover, .event-card.active {{ border-color: rgba(168,85,247,.45); transform: translateX(2px); }}
  .event-date {{ font-size: 11px; color: var(--accent-warm); font-weight: 700; }}
  .event-label {{ font-size: 14px; font-weight: 700; margin: 4px 0; }}
  .event-desc {{ font-size: 12px; color: var(--text-muted); line-height: 1.6; margin: 0; }}
  .event-quote {{ font-size: 12px; color: var(--text); border-left: 2px solid var(--accent-2); padding-left: 10px; margin: 8px 0 0; font-style: italic; }}

  /* ── 关系章节 ── */
  .section-intro {{ font-size: 15px; line-height: 1.8; color: var(--text-muted); margin: -8px 0 24px; }}
  .chapter-list {{ display: flex; flex-direction: column; gap: 0; }}
  .chapter-card {{ display: grid; grid-template-columns: 48px 1fr; gap: 16px; padding: 24px 0; border-top: 1px solid var(--border); }}
  .chapter-card:first-child {{ border-top: none; padding-top: 0; }}
  .chapter-num {{ font-size: 28px; font-weight: 900; color: var(--accent-1); line-height: 1; }}
  .chapter-range {{ font-size: 11px; letter-spacing: .08em; text-transform: uppercase; color: var(--text-subtle); margin-bottom: 6px; }}
  .chapter-title {{ font-size: 22px; font-weight: 800; margin: 0 0 10px; letter-spacing: -.02em; }}
  .chapter-narrative {{ font-size: 14px; line-height: 1.8; color: #d8d8e8; margin: 0 0 12px; }}
  .metric-pills {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }}
  .metric-pill {{ font-size: 11px; padding: 4px 10px; border-radius: 99px; background: rgba(168,85,247,.12); border: 1px solid rgba(168,85,247,.2); color: var(--accent-1); }}
  .chapter-quote {{ border-left: 2px solid var(--accent-2); padding: 8px 0 8px 14px; margin: 10px 0; font-size: 13px; line-height: 1.7; color: var(--text); }}
  .chapter-quote-meta {{ display: block; font-size: 10px; color: var(--text-subtle); margin-bottom: 4px; }}
  .chapter-quote em {{ display: block; font-style: normal; font-size: 12px; color: var(--text-muted); margin-top: 6px; }}
  .turning-card {{ margin-top: 20px; background: rgba(245,158,11,.06); border: 1px solid rgba(245,158,11,.2); border-radius: var(--radius); padding: 20px; }}
  .turning-head {{ font-size: 12px; font-weight: 800; color: var(--accent-warm); margin-bottom: 6px; }}
  .turning-label {{ font-size: 18px; font-weight: 800; margin-bottom: 10px; }}
  .turning-evidence {{ font-size: 13px; color: var(--text-muted); }}
  .turning-quote {{ font-size: 13px; line-height: 1.7; margin-top: 12px; color: #e8e0d8; border-left: 2px solid var(--accent-warm); padding-left: 12px; }}
  .sternberg-signals {{ margin-top: 12px; font-size: 12px; color: var(--text-muted); }}
  .sternberg-signals span {{ font-weight: 700; color: var(--text); display: block; margin-bottom: 4px; }}
  .sternberg-signals ul {{ margin: 0; padding-left: 18px; line-height: 1.6; }}
  .muted-inline {{ color: var(--text-subtle); font-size: 13px; }}
  .charts-row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}

  /* ── Analysis Row ── */
  .analysis-row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  @media(max-width:560px) {{ .analysis-row {{ grid-template-columns: 1fr; }} }}
  .analysis-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    padding: 24px;
  }}
  .analysis-card-title {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: .1em;
    text-transform: uppercase;
    color: var(--text-subtle);
    margin-bottom: 16px;
  }}

  /* ── Footer ── */
  .footer {{
    text-align: center;
    padding: 32px 24px;
    font-size: 11px;
    color: var(--text-subtle);
    border-top: 1px solid var(--border);
    letter-spacing: .03em;
  }}

  @media (max-width: 500px) {{
    .score-grid {{ grid-template-columns: 1fr; }}
    .charts-row {{ grid-template-columns: 1fr; }}
    .ingredient-row {{ grid-template-columns: 90px 1fr 40px; }}
    .verdict-card {{ padding: 32px 20px; }}
    .analysis-row {{ grid-template-columns: 1fr; }}
    .portrait-grid {{ grid-template-columns: 1fr; }}
    .lang-cards {{ grid-template-columns: repeat(2, 1fr); }}
  }}

  /* ── Score Description ── */
  .score-desc {{
    margin-top: 10px;
    font-size: 12px;
    color: var(--text-muted);
    line-height: 1.6;
    text-align: left;
  }}

  /* ── Relationship Stage Timeline ── */
  .stage-wrap {{ padding: 4px 0; }}
  .stage-timeline {{
    display: flex;
    align-items: flex-start;
    gap: 0;
    overflow-x: auto;
    padding-bottom: 12px;
    margin-bottom: 20px;
    scrollbar-width: none;
  }}
  .stage-timeline::-webkit-scrollbar {{ display: none; }}
  .stage-node {{
    display: flex;
    flex-direction: column;
    align-items: center;
    flex: 1;
    min-width: 80px;
    position: relative;
  }}
  .stage-node::before {{
    content: '';
    position: absolute;
    top: 8px;
    left: 50%;
    width: 100%;
    height: 2px;
    background: var(--surface-2);
    z-index: 0;
  }}
  .stage-node:last-child::before {{ display: none; }}
  .stage-dot {{
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: var(--surface-2);
    border: 2px solid var(--border);
    position: relative;
    z-index: 1;
    margin-bottom: 8px;
    transition: all .3s;
  }}
  .stage-node.active .stage-dot {{
    background: var(--accent-1);
    border-color: var(--accent-1);
    box-shadow: 0 0 12px rgba(168,85,247,.5);
    transform: scale(1.3);
  }}
  .stage-label {{
    font-size: 10px;
    color: var(--text-subtle);
    text-align: center;
    line-height: 1.4;
  }}
  .stage-node.active .active-label {{
    color: var(--accent-1);
    font-weight: 600;
    font-size: 11px;
  }}
  .situ-badge {{
    background: rgba(234,179,8,.08);
    border: 1px solid rgba(234,179,8,.2);
    border-radius: var(--radius-sm);
    padding: 10px 14px;
    font-size: 13px;
    color: #eab308;
    font-weight: 500;
    margin-bottom: 12px;
  }}
  .stage-evidence {{
    font-size: 12px;
    color: var(--text-muted);
    margin-top: 6px;
    margin-bottom: 12px;
  }}
  .stage-desc {{
    font-size: 13px;
    color: var(--text-muted);
    line-height: 1.7;
    margin-bottom: 12px;
  }}
  .stage-risk-row, .stage-adv-row {{
    display: flex;
    gap: 10px;
    font-size: 13px;
    margin-bottom: 8px;
    align-items: flex-start;
  }}
  .stage-risk-label {{ color: #ef4444; font-weight: 600; white-space: nowrap; }}
  .stage-adv-label  {{ color: #22c55e; font-weight: 600; white-space: nowrap; }}
  .stage-risk-text, .stage-adv-text {{ color: var(--text-muted); }}

  /* ── Emotional Asymmetry ── */
  .asym-wrap {{ padding: 4px 0; }}
  .asym-score-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 12px;
    gap: 16px;
  }}
  .asym-score-val {{ font-size: 48px; font-weight: 900; line-height: 1; letter-spacing: -.03em; }}
  .asym-score-label {{ font-size: 11px; color: var(--text-muted); font-weight: 500; margin-top: 4px; }}
  .asym-roles {{ display: flex; flex-direction: column; gap: 6px; }}
  .asym-role {{
    font-size: 12px;
    font-weight: 600;
    padding: 4px 10px;
    border-radius: 99px;
    border: 1px solid;
  }}
  .anchor-role {{ color: #a855f7; border-color: rgba(168,85,247,.3); background: rgba(168,85,247,.08); }}
  .float-role  {{ color: #6b7280; border-color: rgba(107,114,128,.3); background: rgba(107,114,128,.08); }}
  .asym-bar-track {{ height: 4px; background: var(--surface-2); border-radius: 99px; overflow: hidden; margin-bottom: 14px; }}
  .asym-bar-fill  {{ height: 100%; border-radius: 99px; transition: width .6s; }}
  .asym-anchor-desc {{ font-size: 13px; color: var(--text-muted); line-height: 1.7; margin-bottom: 10px; }}
  .asym-conflict {{ font-size: 13px; color: var(--text-muted); }}
  .asym-conflict-label {{ color: #eab308; font-weight: 600; margin-right: 8px; }}

  /* ── Language Patterns ── */
  .lang-wrap {{ padding: 4px 0; }}
  .lang-cards {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin-bottom: 14px;
  }}
  .lang-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    padding: 16px 12px;
    text-align: center;
  }}
  .lang-card-label {{ font-size: 10px; font-weight: 600; color: var(--text-subtle); letter-spacing: .05em; text-transform: uppercase; margin-bottom: 8px; }}
  .lang-card-val   {{ font-size: 18px; font-weight: 800; margin-bottom: 4px; }}
  .lang-card-sub   {{ font-size: 10px; color: var(--text-subtle); }}
  .lang-stats-row {{
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 12px;
    color: var(--text-muted);
    margin-bottom: 12px;
    flex-wrap: wrap;
  }}
  .lang-stat-sep {{ color: var(--text-subtle); }}
  .lang-finding {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-left: 3px solid var(--accent-1);
    border-radius: var(--radius-sm);
    padding: 14px 16px;
  }}
  .lang-finding-label {{ font-size: 10px; font-weight: 600; color: var(--accent-1); letter-spacing: .08em; text-transform: uppercase; margin-bottom: 8px; display: block; }}
  .lang-finding p {{ font-size: 13px; color: var(--text-muted); line-height: 1.7; }}

  /* ── Personality Portrait ── */
  .portrait-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 20px; }}
  .portrait-person {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 20px;
  }}
  .portrait-person-title {{ font-size: 13px; font-weight: 700; color: var(--text-muted); letter-spacing: .05em; text-transform: uppercase; margin-bottom: 12px; }}
  .portrait-traits {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 14px; }}
  .trait-chip {{
    font-size: 12px;
    font-weight: 600;
    padding: 4px 10px;
    border-radius: 99px;
    background: rgba(168,85,247,.12);
    border: 1px solid rgba(168,85,247,.25);
    color: #c084fc;
  }}
  .portrait-needs {{ font-size: 13px; color: var(--text-muted); margin-bottom: 14px; line-height: 1.6; }}
  .needs-label {{ color: var(--accent-1); font-weight: 600; margin-right: 6px; }}
  .portrait-defenses-title {{ font-size: 11px; font-weight: 600; color: var(--text-subtle); text-transform: uppercase; letter-spacing: .05em; margin-bottom: 10px; }}
  .defense-item {{
    background: var(--surface-2);
    border-radius: var(--radius-sm);
    padding: 10px 12px;
    margin-bottom: 8px;
  }}
  .defense-type {{ font-size: 12px; font-weight: 700; color: #f97316; margin-bottom: 4px; }}
  .defense-detail {{ font-size: 12px; color: var(--text-muted); margin-bottom: 4px; }}
  .defense-quote {{
    font-size: 12px;
    color: var(--text-muted);
    font-style: italic;
    padding: 4px 8px;
    border-left: 2px solid rgba(249,115,22,.3);
    margin: 6px 0;
  }}
  .defense-meaning {{ font-size: 12px; color: #6b7280; line-height: 1.6; margin-top: 4px; }}
  .b5-section {{ margin-top: 14px; }}
  .b5-row {{ display: flex; justify-content: space-between; align-items: center; padding: 5px 0; border-bottom: 1px solid var(--border); font-size: 12px; }}
  .b5-label {{ color: var(--text-muted); }}
  .b5-val {{ font-weight: 600; font-size: 11px; max-width: 60%; text-align: right; line-height: 1.4; }}
  .portrait-trust {{ font-size: 12px; color: var(--text-muted); margin-top: 12px; line-height: 1.6; }}
  .trust-label {{ color: #3b82f6; font-weight: 600; margin-right: 6px; }}

  /* ── Needs-Behavior Map ── */
  .nbm-section {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 20px;
  }}
  .nbm-title {{ font-size: 12px; font-weight: 700; color: var(--text-muted); text-transform: uppercase; letter-spacing: .06em; margin-bottom: 16px; }}
  .nbm-list {{ display: flex; flex-direction: column; gap: 14px; }}
  .nbm-item {{
    background: var(--surface-2);
    border-radius: var(--radius-sm);
    padding: 14px;
  }}
  .nbm-behavior {{ font-size: 13px; font-style: italic; color: var(--text); margin-bottom: 4px; }}
  .nbm-arrow {{ font-size: 18px; color: var(--accent-1); margin: 2px 0; }}
  .nbm-need {{ font-size: 13px; font-weight: 700; color: #c084fc; margin-bottom: 6px; }}
  .nbm-decode {{ font-size: 12px; color: var(--text-muted); line-height: 1.6; }}

  /* ── Strategy Quote/Script ── */
  .strategy-reason {{ font-size: 11px; color: var(--text-muted); margin-top: 4px; line-height: 1.5; }}
  .strategy-timing {{
    font-size: 11px;
    color: #a855f7;
    margin-top: 4px;
    font-weight: 500;
  }}
  .strategy-quote {{
    font-size: 11px;
    font-style: italic;
    color: #6b7280;
    padding: 4px 8px;
    border-left: 2px solid rgba(239,68,68,.4);
    margin-top: 6px;
  }}
  .strategy-script {{
    font-size: 11px;
    font-style: italic;
    color: #6b7280;
    padding: 4px 8px;
    border-left: 2px solid rgba(34,197,94,.4);
    margin-top: 6px;
  }}

  /* ── Walk-away Point ── */
  .walkaway-card {{
    background: rgba(239,68,68,.06);
    border: 1px solid rgba(239,68,68,.2);
    border-left: 3px solid #ef4444;
    border-radius: var(--radius-sm);
    padding: 18px 20px;
  }}
  .walkaway-label {{ font-size: 12px; font-weight: 700; color: #ef4444; letter-spacing: .06em; margin-bottom: 10px; }}
  .walkaway-trigger {{ font-size: 13px; color: var(--text-muted); line-height: 1.7; margin-bottom: 6px; }}
  .walkaway-reason {{ font-size: 12px; color: #6b7280; line-height: 1.6; }}

  /* ── Repair Attempts ── */
  .repair-section {{ margin-top: 14px; }}
  .repair-label {{ font-size: 11px; font-weight: 600; color: var(--text-subtle); text-transform: uppercase; letter-spacing: .07em; margin-bottom: 8px; }}
  .repair-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }}
  .repair-item {{ background: var(--surface-2); border-radius: 6px; padding: 8px 10px; display: flex; flex-direction: column; gap: 2px; }}
  .repair-key {{ font-size: 10px; color: var(--text-subtle); font-weight: 600; text-transform: uppercase; letter-spacing: .05em; }}
  .repair-val {{ font-size: 12px; color: var(--text-muted); line-height: 1.5; }}

  /* ── Emotional Availability ── */
  .ea-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    padding: 16px 18px;
    margin-top: 12px;
  }}
  .ea-header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }}
  .ea-label {{ font-size: 12px; font-weight: 700; color: var(--text-muted); }}
  .ea-badge {{ font-size: 11px; font-weight: 700; border: 1px solid; border-radius: 99px; padding: 3px 10px; letter-spacing: .05em; }}
  .ea-evidence {{ font-size: 13px; color: var(--text-muted); line-height: 1.7; margin-bottom: 6px; }}
  .ea-risk {{ font-size: 12px; color: #6b7280; line-height: 1.6; }}

  /* ── Pursue-Distance Loop Steps ── */
  .loop-steps {{ margin-top: 10px; display: flex; flex-direction: column; gap: 6px; }}
  .loop-step {{ display: flex; align-items: flex-start; gap: 8px; font-size: 12px; color: var(--text-muted); line-height: 1.5; }}
  .loop-num {{ min-width: 20px; height: 20px; border-radius: 50%; background: rgba(249,115,22,.2); color: #f97316; font-size: 11px; font-weight: 700; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }}

  /* ── Asymmetry Power/Turning ── */
  .asym-power {{ font-size: 12px; color: var(--text-muted); margin-top: 8px; line-height: 1.6; }}
  .asym-power-label {{ color: #3b82f6; font-weight: 600; margin-right: 6px; }}
  .asym-turning {{ margin-top: 12px; background: var(--surface-2); border-radius: var(--radius-sm); padding: 12px 14px; }}
  .asym-turning-label {{ font-size: 11px; font-weight: 600; color: #eab308; letter-spacing: .06em; }}
  .asym-turning-date {{ font-size: 11px; color: var(--text-subtle); margin-left: 8px; }}
  .asym-turning-event {{ font-size: 12px; color: var(--text-muted); margin-top: 6px; line-height: 1.6; }}

  /* ── Patriarch Wisdom ── */
  .patriarch-wrap {{
    background: linear-gradient(135deg, rgba(251,191,36,.05) 0%, rgba(245,158,11,.03) 100%);
    border: 1px solid rgba(251,191,36,.2);
    border-left: 3px solid #f59e0b;
    border-radius: var(--radius);
    padding: 28px;
    position: relative;
    overflow: hidden;
  }}
  .patriarch-wrap::before {{
    content: '';
    position: absolute;
    top: -40px; right: -40px;
    width: 120px; height: 120px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(251,191,36,.08) 0%, transparent 70%);
    pointer-events: none;
  }}
  .patriarch-avatar-row {{
    display: flex;
    align-items: center;
    gap: 14px;
    margin-bottom: 22px;
  }}
  .patriarch-avatar {{
    font-size: 36px;
    width: 56px;
    height: 56px;
    background: rgba(251,191,36,.1);
    border: 1px solid rgba(251,191,36,.25);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }}
  .patriarch-name {{
    font-size: 15px;
    font-weight: 700;
    color: #f59e0b;
    margin-bottom: 4px;
  }}
  .patriarch-subtitle {{
    font-size: 11px;
    color: var(--text-subtle);
    letter-spacing: .04em;
  }}
  .patriarch-read {{
    background: rgba(0,0,0,.2);
    border: 1px solid rgba(251,191,36,.12);
    border-radius: var(--radius-sm);
    padding: 16px 18px;
    margin-bottom: 20px;
  }}
  .patriarch-read-label {{
    font-size: 10px;
    font-weight: 700;
    letter-spacing: .1em;
    text-transform: uppercase;
    color: #f59e0b;
    margin-bottom: 8px;
    display: block;
  }}
  .patriarch-read-text {{
    font-size: 14px;
    color: var(--text);
    line-height: 1.8;
    font-style: italic;
  }}
  .patriarch-tactics-title {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: .1em;
    text-transform: uppercase;
    color: rgba(251,191,36,.6);
    margin-bottom: 12px;
  }}
  .patriarch-tactics {{
    display: flex;
    flex-direction: column;
    gap: 12px;
    margin-bottom: 20px;
  }}
  .patriarch-tactic {{
    display: grid;
    grid-template-columns: 36px 1fr;
    gap: 12px;
    align-items: start;
    background: rgba(0,0,0,.15);
    border: 1px solid rgba(251,191,36,.1);
    border-radius: var(--radius-sm);
    padding: 14px;
  }}
  .patriarch-tactic-num {{
    font-size: 11px;
    font-weight: 800;
    color: #f59e0b;
    font-variant-numeric: tabular-nums;
    padding-top: 2px;
  }}
  .patriarch-tactic-title {{
    font-size: 14px;
    font-weight: 700;
    color: var(--text);
    margin-bottom: 8px;
  }}
  .patriarch-tactic-logic {{
    font-size: 13px;
    color: var(--text-muted);
    line-height: 1.7;
    margin-bottom: 8px;
  }}
  .patriarch-tactic-action {{
    font-size: 12px;
    color: #f59e0b;
    background: rgba(245,158,11,.08);
    border: 1px solid rgba(245,158,11,.15);
    border-radius: 6px;
    padding: 8px 12px;
    line-height: 1.6;
  }}
  .patriarch-mistake {{
    background: rgba(239,68,68,.05);
    border: 1px solid rgba(239,68,68,.15);
    border-radius: var(--radius-sm);
    padding: 16px 18px;
    margin-bottom: 20px;
  }}
  .patriarch-mistake-label {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: .08em;
    color: #ef4444;
    margin-bottom: 8px;
  }}
  .patriarch-mistake-text {{
    font-size: 13px;
    color: var(--text-muted);
    line-height: 1.7;
  }}
  .patriarch-quote {{
    font-size: 15px;
    font-weight: 600;
    color: #f59e0b;
    font-style: italic;
    text-align: center;
    border: none;
    padding: 0;
    margin: 0;
    line-height: 1.7;
    opacity: .9;
  }}
</style>
</head>
<body>

<!-- Hero -->
<header class="hero">
  <p class="hero-eyebrow">Deep relationship analysis</p>
  <h1 class="hero-title">Relationship Ball Knower</h1>
  <p class="hero-contact">Chat history with <span>{escape_html(contact_name)}</span></p>
  <p class="hero-date">{date_range[0]} — {date_range[1]} · {total_days} days · {basic.get('total_messages', 0):,} messages</p>
</header>

<main class="container">

  <!-- Scorecard -->
  <section class="section">
    <p class="section-label">Scorecard</p>
    <div class="score-grid">
      <div class="score-card simp">
        <div class="score-emoji">🔥</div>
        <div class="score-label">Pursuit</div>
        <div class="score-value">{simp}</div>
        <div class="score-bar"><div class="score-bar-fill" style="width:{simp}%"></div></div>
        {f'<div class="score-desc">{simp_description}</div>' if simp_description else ''}
      </div>
      <div class="score-card loved">
        <div class="score-emoji">💜</div>
        <div class="score-label">Investment</div>
        <div class="score-value">{loved}</div>
        <div class="score-bar"><div class="score-bar-fill" style="width:{loved}%"></div></div>
        {f'<div class="score-desc">{love_description}</div>' if love_description else ''}
      </div>
      <div class="score-card cold">
        <div class="score-emoji">🧊</div>
        <div class="score-label">Distance</div>
        <div class="score-value">{cold}</div>
        <div class="score-bar"><div class="score-bar-fill" style="width:{cold}%"></div></div>
      </div>
    </div>
  </section>

  <!-- Mix -->
  <section class="section">
    <p class="section-label">Relationship mix</p>
    <div class="ingredient-list">
      <div class="ingredient-row">
        <span class="ingredient-name">🔥 Pursuit</span>
        <div class="ingredient-track"><div class="ingredient-fill i-simp" style="width:{simp}%"></div></div>
        <span class="ingredient-pct">{simp}%</span>
      </div>
      <div class="ingredient-row">
        <span class="ingredient-name">💜 Investment</span>
        <div class="ingredient-track"><div class="ingredient-fill i-loved" style="width:{loved}%"></div></div>
        <span class="ingredient-pct">{loved}%</span>
      </div>
      <div class="ingredient-row">
        <span class="ingredient-name">🧊 Distance</span>
        <div class="ingredient-track"><div class="ingredient-fill i-cold" style="width:{cold}%"></div></div>
        <span class="ingredient-pct">{cold}%</span>
      </div>
    </div>
  </section>

  <!-- Key stats -->
  <section class="section">
    <p class="section-label">Key stats</p>
    <div class="stat-grid">
      <div class="stat-card">
        <div class="stat-meta">Message share</div>
        <div class="stat-main">{my_ratio}<span style="font-size:.5em;font-weight:500;color:var(--text-muted)">%</span></div>
        <div class="stat-sub">You · Them {their_ratio}%</div>
      </div>
      <div class="stat-card">
        <div class="stat-meta">Conversations started</div>
        <div class="stat-main">{initiative.get('my_starts', 0)}</div>
        <div class="stat-sub">Them {initiative.get('their_starts', 0)}</div>
      </div>
      <div class="stat-card">
        <div class="stat-meta">Your reply speed</div>
        <div class="stat-main" style="font-size:20px;font-weight:800">{reply.get('my_avg_human', 'N/A')}</div>
        <div class="stat-sub">Them {reply.get('their_avg_human', 'N/A')}</div>
      </div>
      <div class="stat-card">
        <div class="stat-meta">Speed gap</div>
        <div class="stat-main">{speed_ratio}<span style="font-size:.45em;font-weight:500;color:var(--text-muted)">x</span></div>
        <div class="stat-sub">How many times slower they reply</div>
      </div>
      <div class="stat-card">
        <div class="stat-meta">Your double-text bursts</div>
        <div class="stat-main">{bombing.get('my_bomb_count', 0)}</div>
        <div class="stat-sub">Max streak {bombing.get('my_max_consecutive', 0)} msgs</div>
      </div>
      <div class="stat-card">
        <div class="stat-meta">Said goodnight first</div>
        <div class="stat-main">{goodnight.get('my_goodnight', 0)}</div>
        <div class="stat-sub">Them first {goodnight.get('their_goodnight', 0)}</div>
      </div>
      <div class="stat-card">
        <div class="stat-meta">Your avg length</div>
        <div class="stat-main">{msg_len.get('my_avg_chars', 0)}<span style="font-size:.4em;font-weight:500;color:var(--text-muted)"> chars</span></div>
        <div class="stat-sub">Them {msg_len.get('their_avg_chars', 0)} chars</div>
      </div>
      <div class="stat-card">
        <div class="stat-meta">Daily average</div>
        <div class="stat-main">{basic.get('avg_daily', 0)}</div>
        <div class="stat-sub">msgs / day</div>
      </div>
    </div>
  </section>

  <!-- Compare -->
  <section class="section">
    <p class="section-label">Side by side</p>
    <div class="compare-list">
      <div class="compare-row">
        <div class="compare-header">
          <span>You · volume {my_ratio}%</span>
          <span>{their_ratio}% · Them</span>
        </div>
        <div class="compare-track">
          <div class="compare-you" style="width:{my_ratio}%"></div>
          <div class="compare-them" style="width:{their_ratio}%"></div>
        </div>
      </div>
      <div class="compare-row">
        <div class="compare-header">
          <span>You · started {initiative.get('my_starts', 0)}</span>
          <span>{initiative.get('their_starts', 0)} · Them</span>
        </div>
        <div class="compare-track">
          <div class="compare-you" style="width:{int(initiative.get('my_starts',0)/(max(initiative.get('my_starts',0)+initiative.get('their_starts',0),1))*100)}%"></div>
          <div class="compare-them" style="width:{int(initiative.get('their_starts',0)/(max(initiative.get('my_starts',0)+initiative.get('their_starts',0),1))*100)}%"></div>
        </div>
      </div>
      <div class="compare-row">
        <div class="compare-header">
          <span>You · goodnight {goodnight.get('my_goodnight', 0)}</span>
          <span>{goodnight.get('their_goodnight', 0)} · Them</span>
        </div>
        <div class="compare-track">
          <div class="compare-you" style="width:{int(goodnight.get('my_goodnight',0)/(max(goodnight.get('my_goodnight',0)+goodnight.get('their_goodnight',0),1))*100)}%"></div>
          <div class="compare-them" style="width:{int(goodnight.get('their_goodnight',0)/(max(goodnight.get('my_goodnight',0)+goodnight.get('their_goodnight',0),1))*100)}%"></div>
        </div>
      </div>
    </div>
  </section>

  <!-- Charts -->
  <section class="section">
    <p class="section-label">Charts</p>
    <div class="chart-card" style="margin-bottom:12px">
      <div class="chart-title">Message trend (last 60 days)</div>
      <div class="chart-wrap"><canvas id="trendChart"></canvas></div>
    </div>
    <div class="charts-row">
      <div class="chart-card">
        <div class="chart-title">Active hours</div>
        <div class="chart-wrap"><canvas id="hourChart"></canvas></div>
      </div>
      <div class="chart-card">
        <div class="chart-title">Message share</div>
        <div class="chart-wrap"><canvas id="pieChart"></canvas></div>
      </div>
    </div>
  </section>

  {time_series_html}

  {chapters_html}

  <!-- Language patterns -->
  {f'''<section class="section">
    <p class="section-label">Language patterns</p>
    {lang_patterns_html}
  </section>''' if lang_patterns_html else ''}

  <!-- Relationship stage -->
  {f'''<section class="section">
    <p class="section-label">Relationship stage</p>
    {relationship_stage_html}
  </section>''' if relationship_stage_html else ''}

  <!-- Clinical read -->
  <section class="section">
    <p class="section-label">Clinical read</p>
    {render_theory_card("How to use these", "These frameworks are not labels — they <b>translate chat logs into language you can act on</b>. Read the scores, then decide whether to let go or move forward differently.")}
    <div class="analysis-row">
      <div class="analysis-card">
        <div class="analysis-card-title">Sternberg's triangle</div>
        {render_theory_card("What is the triangle?", STERNBERG_THEORY)}
        {sternberg_html}
      </div>
      <div class="analysis-card">
        <div class="analysis-card-title">Gottman health check</div>
        {render_theory_card("What is the ratio?", GOTTMAN_THEORY)}
        {gottman_html}
      </div>
    </div>
    {f'''<div class="analysis-card" style="margin-top:12px">
      <div class="analysis-card-title">Emotional asymmetry</div>
      {emotional_asym_html}
    </div>''' if emotional_asym_html else ''}
  </section>

  <!-- Personality -->
  <section class="section">
    <p class="section-label">Personality & attachment</p>
    {render_theory_card("What is attachment?", ATTACHMENT_THEORY)}
    {personality_html}
  </section>

  <!-- Portrait -->
  {f'''<section class="section">
    <p class="section-label">Personality portrait 🧬</p>
    {portrait_html}
  </section>''' if portrait_html else ''}

  <!-- Prescription -->
  <section class="section">
    <p class="section-label">🎯 Prescription</p>
    {strategist_html}
  </section>

  <!-- Findings -->
  <section class="section">
    <p class="section-label">Key findings</p>
    <div class="findings-list">
      {findings_html}
    </div>
  </section>

  <!-- Verdict -->
  <section class="section">
    <p class="section-label">Final verdict</p>
    <div class="verdict-card">
      <div class="verdict-meta-row">
        <span class="verdict-type-badge">Relationship Ball Knower · Deep report</span>
        {f'<span class="verdict-trend-badge">{trend_icon} {relationship_trend}</span>' if relationship_trend else ''}
      </div>
      <div class="verdict-type">{relationship_type}</div>
      <div class="verdict-label">{relationship_label}</div>
      <div class="verdict-divider"></div>
      <div class="verdict-text">{verdict}</div>
    </div>
  </section>

</main>

<footer class="footer">
  <p style="margin:0 0 14px;font-size:14px;line-height:1.9;color:var(--text-muted);max-width:620px;margin-left:auto;margin-right:auto;font-style:italic;opacity:.85;">
    You made it this far — that already says something.<br>
    Anyone willing to look honestly at a relationship deserves clarity, not shame.<br>
    The model can replay rhythm and ratios; it cannot hear the heartbeat behind the screen.<br>
    This report is a mirror for patterns — not a verdict on what you felt.<br><br>
    Close the tab when you're done. Real connection happens offline.
  </p>
  For reflection only · processed locally · <a href="https://github.com/ChenglinCai/relationship-ball-knower" target="_blank" style="color:inherit;opacity:.6;text-decoration:none;">Relationship Ball Knower on GitHub</a> · {date_str}
</footer>

<script>
const d = {chart_data_js};
const base = {{
  responsive: true,
  maintainAspectRatio: false,
  plugins: {{
    legend: {{ display: false }},
    tooltip: {{
      backgroundColor: '#18181f',
      borderColor: 'rgba(255,255,255,0.06)',
      borderWidth: 1,
      titleColor: '#f0f0f5',
      bodyColor: '#6b6b80',
      padding: 12,
    }}
  }}
}};

new Chart(document.getElementById('trendChart'), {{
  type: 'line',
  data: {{
    labels: d.trend_labels,
    datasets: [{{
      data: d.trend_data,
      borderColor: '#a855f7',
      backgroundColor: 'rgba(168,85,247,.08)',
      fill: true,
      tension: 0.4,
      pointRadius: 0,
      borderWidth: 2,
    }}]
  }},
  options: {{
    ...base,
    scales: {{
      x: {{ ticks: {{ color: '#3a3a4a', maxTicksLimit: 8, font: {{ size: 11 }} }}, grid: {{ color: 'rgba(255,255,255,0.03)' }}, border: {{ display: false }} }},
      y: {{ ticks: {{ color: '#3a3a4a', font: {{ size: 11 }} }}, grid: {{ color: 'rgba(255,255,255,0.03)' }}, border: {{ display: false }} }}
    }}
  }}
}});

new Chart(document.getElementById('hourChart'), {{
  type: 'bar',
  data: {{
    labels: d.hour_labels,
    datasets: [{{
      data: d.hour_data,
      backgroundColor: 'rgba(168,85,247,.5)',
      borderColor: 'rgba(168,85,247,.8)',
      borderWidth: 1,
      borderRadius: 3,
    }}]
  }},
  options: {{
    ...base,
    scales: {{
      x: {{ ticks: {{ color: '#3a3a4a', font: {{ size: 10 }}, maxTicksLimit: 8 }}, grid: {{ display: false }}, border: {{ display: false }} }},
      y: {{ ticks: {{ color: '#3a3a4a', font: {{ size: 10 }} }}, grid: {{ color: 'rgba(255,255,255,0.03)' }}, border: {{ display: false }} }}
    }}
  }}
}});

new Chart(document.getElementById('pieChart'), {{
  type: 'doughnut',
  data: {{
    labels: ['You', '{escape_html(contact_name)}'],
    datasets: [{{
      data: d.pie_data,
      backgroundColor: ['rgba(245,158,11,.8)', 'rgba(168,85,247,.8)'],
      borderColor: ['#f59e0b', '#a855f7'],
      borderWidth: 2,
    }}]
  }},
  options: {{
    ...base,
    plugins: {{
      ...base.plugins,
      legend: {{
        display: true,
        position: 'bottom',
        labels: {{ color: '#6b6b80', font: {{ size: 11 }}, padding: 16, boxWidth: 10 }}
      }}
    }},
    cutout: '65%'
  }}
}});
{time_series_script}
</script>
</body>
</html>"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stats", required=True)
    parser.add_argument("--analysis", required=True)
    parser.add_argument("--contact", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    stats = load_json(args.stats)
    analysis = load_json(args.analysis)

    html = render_html(stats, analysis, args.contact)

    os.makedirs(args.output, exist_ok=True)
    date_tag = datetime.now().strftime("%Y%m%d_%H%M")
    safe_name = re.sub(r'[^\w\-]', '_', args.contact) if args.contact else "contact"
    out_path = os.path.join(args.output, f"{safe_name}_{date_tag}.html")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"[+] Report written: {out_path}", file=sys.stderr)
    print(json.dumps({"status": "ok", "path": out_path}))


if __name__ == "__main__":
    main()
