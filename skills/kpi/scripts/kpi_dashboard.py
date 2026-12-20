"""
kpi_dashboard.py — the stored KPIs as one HTML page, kept with them in kpi.dir.

kpi.py calls write_dashboard: the page shows the latest month against the one before (tiles), the
months stored (one chart per measure), the index over time and the pages Google left out, the traffic
sources, the posts, and what to do next. It is self-contained (no script or font from the web), so
the author's figures never leave the machine; it follows the light or dark setting of the system.
"""

import html
import json
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from montaigne_posts import kpi_months, page_key  # noqa: E402
from montaigne_profile import Profile  # noqa: E402

MONTHS_SHOWN = 13  # a year and the same month of the year before

CSS = """
.viz-root {
  color-scheme: light;
  --page: #f9f9f9; --surface: #ffffff; --ink: #191919; --ink-2: #666666;
  --grid: #e7e7e7; --axis: #c2c2c2; --ring: rgba(11,11,11,0.10);
  --series-1: #257de0; --wash-1: rgba(37,125,224,0.10);
  --good: #006c10; --bad: #c62f30;
}
@media (prefers-color-scheme: dark) {
  .viz-root {
    color-scheme: dark;
    --page: #0b0b0b; --surface: #191919; --ink: #efefef; --ink-2: #9c9c9c;
    --grid: #303030; --axis: #474747; --ring: rgba(255,255,255,0.10);
    --series-1: #338ced; --wash-1: rgba(51,140,237,0.10);
    --good: #53c556; --bad: #eb6263;
  }
}
* { box-sizing: border-box; }
body { margin: 0; }
.viz-root { background: var(--page); color: var(--ink); min-height: 100vh;
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; padding: 28px 20px 60px; }
main { max-width: 1100px; margin: 0 auto; }
h1 { font-size: 22px; font-weight: 600; margin: 0 0 4px; }
h2 { font-size: 16px; font-weight: 600; margin: 36px 0 12px; }
h3 { font-size: 14px; font-weight: 600; margin: 0 0 8px; }
.sub { color: var(--ink-2); margin: 0; }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin-top: 20px; }
.card { background: var(--surface); border-radius: 10px; box-shadow: 0 0 0 1px var(--ring); padding: 14px 16px; }
.tile .label { color: var(--ink-2); font-size: 13px; }
.tile .value { font-size: 26px; font-weight: 600; margin: 2px 0; }
.tile .value small { font-size: 15px; font-weight: 500; color: var(--ink-2); }
.delta { font-size: 13px; color: var(--ink-2); }
.delta.good { color: var(--good); } .delta.bad { color: var(--bad); }
.grid2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 12px; }
svg { display: block; width: 100%; height: auto; overflow: visible; }
svg text { fill: var(--ink-2); font-size: 11px; font-variant-numeric: tabular-nums; }
svg .gridline { stroke: var(--grid); stroke-width: 1; }
svg .baseline { stroke: var(--axis); stroke-width: 1; }
svg .bar { fill: var(--series-1); }
svg .line { fill: none; stroke: var(--series-1); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
svg .area { fill: var(--wash-1); stroke: none; }
svg .dot { fill: var(--series-1); stroke: var(--surface); stroke-width: 2; }
svg .ref { stroke: var(--ink-2); stroke-width: 1.5; stroke-dasharray: 6 4; }
svg .hit { fill: transparent; cursor: default; }
svg .hit:focus { outline: none; }
svg .hit:focus-visible { stroke: var(--ink-2); stroke-width: 1; }
svg .label-strong { fill: var(--ink); font-weight: 600; }
.empty { color: var(--ink-2); font-size: 13px; padding: 30px 0; text-align: center; }
details { margin-top: 8px; }
summary { color: var(--ink-2); font-size: 13px; cursor: pointer; }
table { border-collapse: collapse; width: 100%; font-size: 13px; margin-top: 6px; }
th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--grid); vertical-align: top; }
th { color: var(--ink-2); font-weight: 500; }
td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; }
code { font: 12px ui-monospace, SFMono-Regular, Menlo, monospace; }
.status { white-space: nowrap; }
.status.yes { color: var(--good); } .status.no { color: var(--bad); }
.todo li { margin: 4px 0; }
.note { color: var(--ink-2); font-size: 13px; }
#tip { position: fixed; pointer-events: none; z-index: 9; background: var(--surface); color: var(--ink);
  box-shadow: 0 0 0 1px var(--ring), 0 4px 14px rgba(0,0,0,.12); border-radius: 8px; padding: 8px 10px;
  font-size: 12px; white-space: pre; display: none; }
#tip b { font-size: 14px; }
"""

JS = """
const tip = document.getElementById('tip');
function show(e, el) {
  const [value, ...rest] = el.dataset.tip.split('\\n');
  tip.textContent = '';
  const b = document.createElement('b'); b.textContent = value; tip.appendChild(b);
  if (rest.length) tip.appendChild(document.createTextNode('\\n' + rest.join('\\n')));
  tip.style.display = 'block';
  const r = el.getBoundingClientRect();
  const x = e && e.clientX ? e.clientX : r.left + r.width / 2;
  const y = e && e.clientY ? e.clientY : r.top;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = Math.min(window.innerWidth - w - 8, Math.max(8, x + 12)) + 'px';
  tip.style.top = Math.max(8, y - h - 12) + 'px';
}
document.querySelectorAll('[data-tip]').forEach(el => {
  el.addEventListener('pointermove', e => show(e, el));
  el.addEventListener('focus', () => show(null, el));
  el.addEventListener('pointerleave', () => tip.style.display = 'none');
  el.addEventListener('blur', () => tip.style.display = 'none');
});
"""


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def compact(value) -> str:
    """1,284 / 12.9K / 4.2M."""
    if value is None:
        return "—"
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f}M".replace(".0M", "M")
    if abs(value) >= 10_000:
        return f"{value / 1000:.1f}K".replace(".0K", "K")
    if isinstance(value, float) and not value.is_integer():
        return f"{value:.1f}"
    return f"{int(value):,}"


def month_label(month: str, year: bool = False) -> str:
    stamp = datetime.strptime(month, "%Y-%m")
    return stamp.strftime("%b %Y" if year else "%b %y")


def months_range(last: str, count: int) -> list[str]:
    year, number = map(int, last.split("-"))
    out = []
    for back in range(count - 1, -1, -1):
        index = year * 12 + number - 1 - back
        out.append(f"{index // 12:04d}-{index % 12 + 1:02d}")
    return out


def nice_max(value: float) -> float:
    if value <= 0:
        return 1
    magnitude = 10 ** (len(str(int(value))) - 1)
    for step in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if step * magnitude >= value:
            return step * magnitude
    return 10 * magnitude


# ------------------------------------------------------------------------------------------ charts


def column_chart(title: str, months: list[str], values: dict[str, float | None], unit: str = "") -> str:
    """One measure by month: columns on one baseline, a tooltip on each, the table view under it."""
    width, height, left, right, top, bottom = 480, 190, 40, 8, 10, 26
    plot_w, plot_h = width - left - right, height - top - bottom
    present = [v for v in values.values() if v is not None]
    if not present:
        return f'<div class="card"><h3>{esc(title)}</h3><p class="empty">No month stored yet.</p></div>'
    top_value = nice_max(max(present))
    slot = plot_w / len(months)
    bar = min(24, slot * 0.6)
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)} by month">']
    for step in range(5):
        y = top + plot_h - plot_h * step / 4
        parts.append(f'<line class="gridline" x1="{left}" x2="{width - right}" y1="{y:.1f}" y2="{y:.1f}"/>')
        parts.append(f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end">{compact(top_value * step / 4)}</text>')
    every = 1 if len(months) <= 7 else 2
    last = months[-1]
    for i, month in enumerate(months):
        cx = left + slot * i + slot / 2
        value = values.get(month)
        if value is not None and value > 0:
            h = max(1.0, plot_h * value / top_value)
            x, y, r = cx - bar / 2, top + plot_h - h, min(4, h, bar / 2)
            parts.append(
                f'<path class="bar" d="M{x:.1f},{top + plot_h} V{y + r:.1f} Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f} '
                f'H{x + bar - r:.1f} Q{x + bar:.1f},{y:.1f} {x + bar:.1f},{y + r:.1f} V{top + plot_h} Z"/>'
            )
        tip = (
            f"{compact(value)}{unit}\n{month_label(month, True)}"
            if value is not None
            else (f"not stored\n{month_label(month, True)}")
        )
        parts.append(
            f'<rect class="hit" x="{cx - slot / 2:.1f}" y="{top}" width="{slot:.1f}" height="{plot_h}" '
            f'tabindex="0" data-tip="{esc(tip)}"/>'
        )
        if i % every == (len(months) - 1) % every:
            cls = ' class="label-strong"' if month == last else ""
            parts.append(
                f'<text{cls} x="{cx:.1f}" y="{height - 8}" text-anchor="middle">{esc(month_label(month))}</text>'
            )
    parts.append(f'<line class="baseline" x1="{left}" x2="{width - right}" y1="{top + plot_h}" y2="{top + plot_h}"/>')
    parts.append("</svg>")
    rows = "".join(
        f"<tr><td>{month_label(m, True)}</td><td class='n'>{compact(values[m])}</td></tr>"
        for m in months
        if values.get(m) is not None
    )
    table = (
        f"<details><summary>Data</summary><table><tr><th>Month</th><th class='n'>{esc(title)}</th></tr>"
        f"{rows}</table></details>"
    )
    return f'<div class="card"><h3>{esc(title)}</h3>{"".join(parts)}{table}</div>'


def index_chart(runs: list[dict]) -> str:
    """Indexed pages at each check, a line over its wash, and the pages of the sitemap as a dashed reference."""
    by_day: dict[str, dict] = {}
    for run in runs:
        by_day[run["date"][:10]] = run  # the last check of each day
    points = list(by_day.items())
    if not points:
        return '<p class="empty">No check yet: run <code>kpi.py index</code>.</p>'
    width, height, left, right, top, bottom = 960, 220, 40, 120, 14, 26
    plot_w, plot_h = width - left - right, height - top - bottom
    total = max(p["total"] for _, p in points)
    top_value = nice_max(total)
    days = [date.fromisoformat(d) for d, _ in points]
    span = max(1, (days[-1] - days[0]).days)

    def x_of(day: date) -> float:
        return left + (plot_w * (day - days[0]).days / span if len(days) > 1 else plot_w / 2)

    def y_of(value: float) -> float:
        return top + plot_h - plot_h * value / top_value

    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Indexed pages at each check">']
    for step in range(5):
        y = y_of(top_value * step / 4)
        parts.append(f'<line class="gridline" x1="{left}" x2="{left + plot_w}" y1="{y:.1f}" y2="{y:.1f}"/>')
        parts.append(f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end">{compact(top_value * step / 4)}</text>')
    coords = [(x_of(day), y_of(run["indexed"])) for day, (_, run) in zip(days, points)]
    if len(coords) > 1:
        line = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
        area = f"{coords[0][0]:.1f},{top + plot_h} {line} {coords[-1][0]:.1f},{top + plot_h}"
        parts.append(f'<polygon class="area" points="{area}"/>')
        parts.append(f'<polyline class="line" points="{line}"/>')
    ref_y = y_of(total)
    parts.append(f'<line class="ref" x1="{left}" x2="{left + plot_w}" y1="{ref_y:.1f}" y2="{ref_y:.1f}"/>')
    parts.append(f'<text x="{left + plot_w + 8}" y="{ref_y + 4:.1f}">In the sitemap {total}</text>')
    for (x, y), day, (_, run) in zip(coords, days, points):
        parts.append(f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="4.5"/>')
        tip = f"{run['indexed']} of {run['total']} indexed\n{day.strftime('%d %b %Y')}"
        parts.append(f'<circle class="hit" cx="{x:.1f}" cy="{y:.1f}" r="12" tabindex="0" data-tip="{esc(tip)}"/>')
    last_x, last_y = coords[-1]
    parts.append(
        f'<text class="label-strong" x="{left + plot_w + 8}" y="{max(last_y + 4, ref_y + 20):.1f}">'
        f"Indexed {points[-1][1]['indexed']}</text>"
    )
    labels = [0, len(days) - 1] if len(days) > 1 else [0]
    for i in labels:
        parts.append(
            f'<text x="{coords[i][0]:.1f}" y="{height - 8}" text-anchor="middle">{days[i].strftime("%d %b")}</text>'
        )
    parts.append(f'<line class="baseline" x1="{left}" x2="{left + plot_w}" y1="{top + plot_h}" y2="{top + plot_h}"/>')
    parts.append("</svg>")
    rows = "".join(
        f"<tr><td>{d}</td><td class='n'>{r['indexed']}</td><td class='n'>{r['total']}</td></tr>" for d, r in points
    )
    table = (
        "<details><summary>Data</summary><table><tr><th>Check</th><th class='n'>Indexed</th>"
        f"<th class='n'>In the sitemap</th></tr>{rows}</table></details>"
    )
    return "".join(parts) + table


def bar_list(rows: list[tuple[str, float]], unit: str = "") -> str:
    """A ranked list as horizontal bars, the value at each bar's end."""
    if not rows:
        return '<p class="empty">No data.</p>'
    width, row_h, label_w, right = 480, 26, 110, 50
    height = row_h * len(rows) + 4
    top_value = max(v for _, v in rows) or 1
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Sessions by source">']
    for i, (name, value) in enumerate(rows):
        y = i * row_h + 4
        w = max(1.0, (width - label_w - right) * value / top_value)
        bar = min(16, row_h - 8)
        r = min(4, w)
        x0 = label_w
        parts.append(f'<text x="{label_w - 8}" y="{y + bar / 2 + 4:.1f}" text-anchor="end">{esc(name)}</text>')
        parts.append(
            f'<path class="bar" d="M{x0},{y} H{x0 + w - r:.1f} Q{x0 + w:.1f},{y} {x0 + w:.1f},{y + r} '
            f'V{y + bar - r} Q{x0 + w:.1f},{y + bar} {x0 + w - r:.1f},{y + bar} H{x0} Z"/>'
        )
        parts.append(f'<text x="{x0 + w + 6:.1f}" y="{y + bar / 2 + 4:.1f}">{compact(value)}{unit}</text>')
        parts.append(
            f'<rect class="hit" x="0" y="{y - 4}" width="{width}" height="{row_h}" tabindex="0" '
            f'data-tip="{esc(f"{compact(value)} sessions{chr(10)}{name}")}"/>'
        )
    parts.append(f'<line class="baseline" x1="{label_w}" x2="{label_w}" y1="0" y2="{height}"/>')
    parts.append("</svg>")
    return "".join(parts)


# ------------------------------------------------------------------------------------------- parts


def tile(
    label: str,
    value: str,
    now,
    before,
    period: str,
    lower_is_better: bool = False,
    absolute: bool = False,
    empty: str = "no month to compare with",
):
    delta = ""
    if now is not None and before is not None:
        if absolute:
            change = now - before
            text = f"{change:+.1f}" if isinstance(change, float) else f"{change:+,}"
        elif before:
            change = (now - before) / before
            text = f"{change:+.0%}"
        else:
            change, text = None, ""
        if change is not None and text:
            good = (change < 0) if lower_is_better else (change > 0)
            cls = "" if change == 0 else (" good" if good else " bad")
            arrow = "" if change == 0 else ("▲ " if change > 0 else "▼ ")
            delta = f'<div class="delta{cls}">{arrow}{esc(text)} vs {esc(period)}</div>'
    if not delta:
        delta = f'<div class="delta">{esc(empty)}</div>'
    return f'<div class="card tile"><div class="label">{esc(label)}</div><div class="value">{value}</div>{delta}</div>'


def reading(seconds: int) -> str:
    return f"{seconds // 60}:{seconds % 60:02d}"


def write_dashboard(profile: Profile, index: dict, index_summary) -> Path:
    """
    Write <kpi.dir>/dashboard.html from the stored months and the index checks.

    Args:
        profile: The blog's profile
        index: The index checks, as kpi.py keeps them
        index_summary: kpi.py's function that counts the indexed pages of an index

    Returns:
        The page's path
    """
    folder = profile.path_of("kpi.dir", ".montaigne/kpi")
    stored = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in kpi_months(profile)}
    title = str(profile.get("blog.title") or profile.get("blog.url") or "The blog")
    base = str(profile.get("blog.url") or "").rstrip("/")
    summary = index_summary(index) if index.get("runs") else None

    body = [f"<h1>{esc(title)} — KPIs</h1>"]
    if not stored and not summary:
        body.append(
            '<p class="sub">Nothing stored yet: run <code>kpi.py fetch</code> and <code>kpi.py index</code>.</p>'
        )
    latest = max(stored) if stored else None
    month = stored.get(latest, {}) if latest else {}
    analysis = month.get("analysis", {})
    totals = analysis.get("totals", {})
    previous = (analysis.get("compare") or {}).get("previous_month") or {}
    prev_label = month_label(months_range(latest, 2)[0]) if latest else ""
    sub = []
    if latest:
        sub.append(f"Latest month {month_label(latest, True)}")
    if summary:
        sub.append(f"index checked {summary['checked'][:10]}")
    sub.append(f"page written {date.today().isoformat()}")
    body.append(f'<p class="sub">{" · ".join(sub)}</p>')

    # Tiles: the latest month against the one before, and the index now.
    tiles = []
    if latest:
        for key, label in (
            ("sessions", "Sessions"),
            ("views", "Views"),
            ("clicks", "Search clicks"),
            ("impressions", "Search impressions"),
        ):
            if totals.get(key) is not None:
                tiles.append(tile(label, compact(totals[key]), totals[key], previous.get(key), prev_label))
        if totals.get("position"):
            tiles.append(
                tile(
                    "Average position",
                    f"{totals['position']:.1f}",
                    totals["position"],
                    previous.get("position"),
                    prev_label,
                    lower_is_better=True,
                    absolute=True,
                )
            )
    if summary:
        runs = index.get("runs", [])
        before = None
        today = runs[-1]["date"][:10]
        for run in reversed(runs[:-1]):
            if run["date"][:10] != today:
                before = run
                break
        share = summary["indexed"] / summary["total"] if summary["total"] else 0
        period = f"check of {before['date'][5:10]}" if before else ""
        tiles.append(
            tile(
                "Indexed pages",
                f"{summary['indexed']} <small>of {summary['total']} · {share:.0%}</small>",
                summary["indexed"],
                before["indexed"] if before else None,
                period,
                absolute=True,
                empty="first check: the next one says what changed",
            )
        )
    if tiles:
        body.append(f'<div class="tiles">{"".join(tiles)}</div>')

    # The index: over time, and the pages left out by reason.
    if summary:
        body.append("<h2>Pages on Google</h2>")
        body.append(f'<div class="card">{index_chart(index.get("runs", []))}')
        waiting = [(u, p) for u, p in index["urls"].items() if p.get("in_sitemap") and not p.get("indexed")]
        if waiting:
            groups: dict[str, list] = {}
            for url, page in waiting:
                groups.setdefault(page.get("state") or "Unknown", []).append((url, page))
            body.append("<h3 style='margin-top:16px'>Not indexed, by reason</h3>")
            for state, pages in sorted(groups.items(), key=lambda kv: -len(kv[1])):
                rows = "".join(
                    f"<tr><td><a href='{esc(url)}'>{esc(page_key(url))}</a></td>"
                    f"<td>{esc(p.get('last_crawl') or 'never')}</td><td>{esc(p.get('since') or '—')}</td>"
                    f"<td>{esc(_other_canonical(url, p))}</td></tr>"
                    for url, p in sorted(pages, key=lambda item: item[1].get("last_crawl") or "")
                )
                body.append(
                    f"<details><summary><b>{len(pages)}</b> · {esc(state)}</summary><table><tr><th>Page</th>"
                    "<th>Last crawl</th><th>Since</th><th>Google's canonical, when another</th></tr>"
                    f"{rows}</table></details>"
                )
        else:
            body.append("<p class='note'>Every page of the sitemap is on Google.</p>")
        body.append("</div>")

    # The months stored, one chart per measure.
    if stored:
        months = months_range(latest, min(MONTHS_SHOWN, _months_between(min(stored), latest)))
        series = {m: stored[m].get("analysis", {}).get("totals", {}) if m in stored else {} for m in months}
        body.append("<h2>Month by month</h2><div class='grid2'>")
        for key, label in (
            ("sessions", "Sessions"),
            ("views", "Views"),
            ("clicks", "Search clicks"),
            ("impressions", "Search impressions"),
        ):
            body.append(column_chart(label, months, {m: series[m].get(key) for m in months}))
        indexed = {m: series[m].get("indexed") for m in months}
        if any(v is not None for v in indexed.values()):
            body.append(column_chart("Indexed pages, at the month's check", months, indexed))
        body.append("</div>")

        # Sources and posts of the latest month.
        channels = [(c["channel"], c["sessions"]) for c in analysis.get("channels", []) if c["sessions"]]
        body.append(f"<h2>{month_label(latest, True)}</h2><div class='grid2'>")
        body.append(f"<div class='card'><h3>Sessions by source</h3>{bar_list(channels[:10])}</div>")
        todo = _todo(analysis, summary, index)
        body.append(f"<div class='card'><h3>What to do</h3><ul class='todo'>{todo}</ul></div></div>")

        posts = [p for p in analysis.get("posts", []) if p["views"] or p["impressions"]][:20]
        status = {page_key(u): p for u, p in index.get("urls", {}).items()}
        rows = []
        for p in posts:
            on = status.get(p["page"])
            mark = ""
            if on is not None:
                mark = (
                    "<span class='status yes'>✓ indexed</span>"
                    if on.get("indexed")
                    else "<span class='status no'>✕ not indexed</span>"
                )
            end = f"{p['read_to_end']:.0%}" if p.get("read_to_end") is not None else "—"
            rows.append(
                f"<tr><td><a href='{esc(base + p['page'] + '/')}'>{esc(p['title'] or p['slug'])}</a></td>"
                f"<td class='n'>{compact(p['views'])}</td><td class='n'>{reading(p['reading_seconds'])}</td>"
                f"<td class='n'>{end}</td><td class='n'>{compact(p['clicks'])}</td>"
                f"<td class='n'>{compact(p['impressions'])}</td>"
                f"<td class='n'>{p['position'] if p.get('position') else '—'}</td><td>{mark}</td></tr>"
            )
        body.append(
            "<div class='card' style='margin-top:12px'><h3>Posts</h3><table><tr><th>Post</th><th class='n'>Views</th>"
            "<th class='n'>Reading</th><th class='n'>Read to the end</th><th class='n'>Clicks</th>"
            "<th class='n'>Impressions</th><th class='n'>Position</th><th>Google</th></tr>"
            + "".join(rows)
            + "</table></div>"
        )

    page = (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<meta name='robots' content='noindex'><title>{esc(title)} — KPIs</title><style>{CSS}</style></head>"
        f"<body><div class='viz-root'><main>{''.join(body)}</main></div><div id='tip' role='tooltip'></div>"
        f"<script>{JS}</script></body></html>"
    )
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "dashboard.html"
    path.write_text(page, encoding="utf-8")
    return path


def _other_canonical(url: str, page: dict) -> str:
    """The canonical Google chose for a page, when it is another URL."""
    canonical = page.get("google_canonical") or ""
    return canonical if canonical and canonical.rstrip("/") != url.rstrip("/") else ""


def _months_between(first: str, last: str) -> int:
    a, b = (int(x[:4]) * 12 + int(x[5:7]) for x in (first, last))
    return b - a + 1


def _todo(analysis: dict, summary: dict | None, index: dict) -> str:
    """The actions the figures call for, each with the skill that does it."""
    items = []
    if summary and summary["total"] > summary["indexed"]:
        crawled = sum(n for s, n in summary["not_indexed"].items() if s.lower().startswith("crawled"))
        items.append(
            f"<li><b>{summary['total'] - summary['indexed']}</b> pages of the sitemap are not on Google"
            + (f", {crawled} of them crawled and left out" if crawled else "")
            + ": request indexing for the best ones, link them from related posts, "
            "and improve or merge the thin ones (<code>/montaigne:advisor</code>).</li>"
        )
    for d in analysis.get("decay", [])[:5]:
        items.append(
            f"<li>Losing clicks: <code>{esc(d['slug'])}</code> → <code>/montaigne:refresh {esc(d['slug'])}</code></li>"
        )
    for q in analysis.get("opportunities", {}).get("low_ctr_queries", [])[:3]:
        items.append(
            f"<li>“{esc(q['query'])}”: {compact(q['impressions'])} impressions, {q['clicks']} clicks: a title "
            "or excerpt that answers it (<code>/montaigne:refresh</code>)</li>"
        )
    for s in analysis.get("opportunities", {}).get("striking_distance", [])[:3]:
        items.append(
            f"<li>Close to page one: <code>{esc(s['slug'] or s['page'])}</code> (position {s['position']}): "
            "links from related posts and a refresh</li>"
        )
    promoted_nobody = sorted(
        {c for p in analysis.get("posts", []) for c, n in p.get("promoted_on", {}).items() if not n}
    )
    if promoted_nobody:
        items.append(
            f"<li>Posts promoted on {esc(', '.join(promoted_nobody))} that got no visit from there: "
            "the channel strategy "
            "(<code>/montaigne:advisor</code>)</li>"
        )
    return "".join(items) or "<li>Nothing urgent.</li>"


if __name__ == "__main__":
    print("Run it through kpi.py: uv run kpi.py dashboard [--open]", file=sys.stderr)
    sys.exit(1)
