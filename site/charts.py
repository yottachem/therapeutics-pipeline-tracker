"""Server-rendered SVG charts: no JavaScript, readable without CSS, colors from the page's tokens.
Copied from lifesci-tools-tracker site/charts.py (line, bar, spark); change_bars is this site's own.

Every chart takes year-keyed series. The partial current year is drawn dashed and labeled, so a
half-year never reads as a decline.
"""
import math
from html import escape

FONT = 'font-family="var(--font-data)"'


def fmt(v, kind="n"):
    if v is None:
        return "–"
    if kind == "usd0":  # exact dollars, for per-unit costs
        return f"${v:,.0f}"
    if kind == "usd":
        return f"${v / 1e9:,.1f}B" if abs(v) >= 1e9 else f"${v / 1e6:,.0f}M" if abs(v) >= 1e6 else f"${v / 1e3:,.0f}K"
    if kind == "pct":  # one decimal under 10%, so 9.6% does not read as 10%
        return f"{v:.1%}" if abs(v) < 0.1 and v else f"{v:.0%}"
    if kind == "rate":
        return f"{v:,.1f}" if v < 100 else f"{v:,.0f}"
    return f"{v:,.0f}"


def scale(d0, d1, r0, r1):
    """Linear map from the domain [d0, d1] to the range [r0, r1]."""
    k = (r1 - r0) / (d1 - d0) if d1 != d0 else 0
    return lambda v: r0 + (v - d0) * k


def nice_ticks(lo, hi, n=4, min_step=0):
    """Ticks from lo to at least hi; min_step=1 keeps count axes on whole numbers."""
    if hi <= lo:
        hi = lo + 1
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = max(min_step, next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw))
    t, out = math.floor(lo / step) * step, []
    while not out or out[-1] < hi - step * 0.001:  # last tick at or above hi
        out.append(round(t, 10))
        t += step
    return out


def tick_label(v, kind):
    if kind == "usd":
        return f"${v / 1e9:g}B" if v >= 1e9 else f"${v / 1e6:g}M" if v >= 1e6 else f"${v:g}"
    if kind == "pct":
        return f"{v:.0%}"
    return f"{v / 1000:g}K" if v >= 10000 else f"{v:,.0f}" if v >= 1 or v == 0 else f"{v:g}"


def line_chart(series, years, *, partial=None, kind="n", width=640, height=230, label_w=150, ymax=None, desc=""):
    """series: [{"name", "values": {year: v}, "emph": 0|1|2}] - emph 1 = accent, 2 = second accent, 0 = gray."""
    top, bottom, left = 14, 26, 44
    right = label_w if any(s.get("label", True) for s in series) else 12
    w, h = width - left - right, height - top - bottom
    ys = [y for y in years]
    vals = [v for s in series for y, v in s["values"].items() if v is not None and y in ys]
    hi = ymax if ymax is not None else max(vals or [1])
    ticks = nice_ticks(0, hi, min_step=1 if kind == "n" else 0)
    hi = ticks[-1]
    x = scale(ys[0], max(ys[-1], ys[0] + 1), left, left + w)
    y = scale(0, hi, top + h, top)
    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(desc)}" class="chart">']
    for t in ticks:
        out.append(f'<line x1="{left}" x2="{left + w}" y1="{y(t):.1f}" y2="{y(t):.1f}" class="grid"/>'
                   f'<text x="{left - 6}" y="{y(t) + 3.5:.1f}" text-anchor="end" class="tick">{tick_label(t, kind)}</text>')
    for yr in ys:
        if yr % 5 == 0 or yr == ys[0] or (yr == ys[-1] and yr % 5 >= 2):
            out.append(f'<text x="{x(yr):.1f}" y="{height - 8}" text-anchor="middle" class="tick">{yr}</text>')
    if partial in ys:
        out.append(f'<rect x="{x(partial - 0.5):.1f}" y="{top}" width="{x(partial) - x(partial - 0.5) + 6:.1f}" height="{h}" class="partial"/>')
    labels = []
    for s in sorted(series, key=lambda s: s.get("emph", 0)):
        cls = {0: "s-g", 1: "s-1", 2: "s-2", 3: "s-3", 4: "s-4"}.get(s.get("emph", 0), "s-g")
        pts = [(yr, s["values"].get(yr)) for yr in ys if s["values"].get(yr) is not None]
        full = [(a, b) for a, b in pts if a != partial]
        if len(full) > 1:
            d = " ".join(f"{'M' if i == 0 else 'L'}{x(a):.1f},{y(b):.1f}" for i, (a, b) in enumerate(full))
            out.append(f'<path d="{d}" class="ln {cls}"><title>{escape(s["name"])}</title></path>')
        if partial and full and pts[-1][0] == partial:
            a, b = full[-1]
            out.append(f'<path d="M{x(a):.1f},{y(b):.1f} L{x(partial):.1f},{y(pts[-1][1]):.1f}" class="ln dash {cls}"/>'
                       f'<circle cx="{x(partial):.1f}" cy="{y(pts[-1][1]):.1f}" r="2.6" class="pt-open {cls}"/>')
        if full and s.get("label", True):
            a, b = full[-1]
            labels.append([y(b), s["name"], fmt(b, kind), cls, x(ys[-1])])  # labels clear of the partial year
    labels.sort()
    for i in range(1, len(labels)):  # nudge overlapping end labels apart
        labels[i][0] = max(labels[i][0], labels[i - 1][0] + 13)
    for ly, name, val, cls, lx in labels:
        out.append(f'<text x="{lx + 6:.1f}" y="{ly + 3.5:.1f}" class="end {cls}-t">{escape(name)} <tspan class="v">{val}</tspan></text>')
    if partial in ys:
        out.append(f'<text x="{x(partial):.1f}" y="{top - 3}" text-anchor="end" class="note">{partial} partial</text>')
    out.append("</svg>")
    return "".join(out)


def bar_chart(values, years, *, partial=None, kind="n", width=640, height=200, desc="", lagged=()):
    top, bottom, left, right = 14, 26, 44, 12
    w, h = width - left - right, height - top - bottom
    ticks = nice_ticks(0, max([v for v in values.values() if v] or [1]), min_step=1 if kind == "n" else 0)
    hi = ticks[-1]
    bw = w / len(years)
    y = scale(0, hi, top + h, top)
    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(desc)}" class="chart">']
    for t in ticks:
        out.append(f'<line x1="{left}" x2="{left + w}" y1="{y(t):.1f}" y2="{y(t):.1f}" class="grid"/>'
                   f'<text x="{left - 6}" y="{y(t) + 3.5:.1f}" text-anchor="end" class="tick">{tick_label(t, kind)}</text>')
    for i, yr in enumerate(years):
        v = values.get(yr) or 0
        cls = "bar part" if yr == partial or yr in lagged else "bar"
        out.append(f'<rect x="{left + i * bw + 1:.1f}" y="{y(v):.1f}" width="{bw - 2:.1f}" height="{top + h - y(v):.1f}" class="{cls}">'
                   f'<title>{yr}: {fmt(v, kind)}</title></rect>')
        if yr % 5 == 0 or (yr == years[-1] and yr % 5 >= 2):
            out.append(f'<text x="{left + (i + .5) * bw:.1f}" y="{height - 8}" text-anchor="middle" class="tick">{yr}</text>')
    out.append("</svg>")
    return "".join(out)


def spark(values, years, *, partial=None, width=150, height=34, cls="s-1"):
    pts = [(yr, values.get(yr)) for yr in years if values.get(yr) is not None and yr != partial]
    if len(pts) < 2:
        return '<svg class="spark" viewBox="0 0 150 34"></svg>'
    hi = max(v for _, v in pts) or 1
    x = scale(years[0], years[-1], 2, width - 2)
    y = scale(0, hi, height - 3, 5)
    d = " ".join(f"{'M' if i == 0 else 'L'}{x(a):.1f},{y(b):.1f}" for i, (a, b) in enumerate(pts))
    a, b = pts[-1]
    return (f'<svg class="spark" viewBox="0 0 {width} {height}" aria-hidden="true"><path d="{d}" class="ln {cls}"/>'
            f'<circle cx="{x(a):.1f}" cy="{y(b):.1f}" r="2.4" class="pt {cls}"/></svg>')


def change_bars(rows, *, width=1000, label_w=None, value_w=210, desc=""):
    """rows: [{"label", "href", "change" (fraction or None), "strength", "recent", "early"}]. One horizontal bar per
    row from zero to the change, accent for growth and gray for decline; the value column states the change and
    the counts it compares, so no figure stands without what it counts.
    label_w defaults to the longest label at the 12px monospace axis font, so no name is clipped."""
    row_h, top, bottom = 32, 22, 26
    if label_w is None:
        label_w = max(250, round(max(len(r["label"]) for r in rows) * 7.3) + 16)
    height = top + bottom + row_h * len(rows)
    w = width - label_w - value_w
    vals = [r["change"] for r in rows if r["change"] is not None]
    lo, hi = min(0, *vals), max(0, *vals)
    base = nice_ticks(0, max(-lo, hi), 4)
    step = base[1] - base[0]
    ticks = [round(step * i, 10) for i in range(math.floor(lo / step), math.ceil(hi / step) + 1)]
    x = scale(ticks[0], ticks[-1], label_w, label_w + w)
    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(desc)}" class="chart bars">']
    for t in ticks:
        out.append(f'<line x1="{x(t):.1f}" x2="{x(t):.1f}" y1="{top - 4}" y2="{height - bottom}" class="grid{" zero" if t == 0 else ""}"/>'
                   f'<text x="{x(t):.1f}" y="{height - bottom + 16}" text-anchor="middle" class="tick">{t:+.0%}</text>')
    out.append(f'<text x="{label_w + w + 12}" y="{top - 8}" class="note">2016-20 to 2021-25</text>')
    for i, r in enumerate(rows):
        cy = top + row_h * i + row_h / 2
        out.append(f'<a href="{r["href"]}"><text x="{label_w - 10}" y="{cy + 4:.1f}" text-anchor="end" class="axis lab">{escape(r["label"])}</text></a>')
        c = r["change"]
        if c is None:
            out.append(f'<text x="{x(0) + 6:.1f}" y="{cy + 4:.1f}" class="note">base under 15 trials</text>')
        else:
            x0, x1 = sorted((x(0), x(c)))
            cls = "bar" if c >= 0 else "bar neg"
            out.append(f'<rect x="{x0:.1f}" y="{cy - 9:.1f}" width="{max(x1 - x0, 1):.1f}" height="18" class="{cls}">'
                       f'<title>{escape(r["label"])}: {c:+.0%} ({r["early"]:,} to {r["recent"]:,} trials)</title></rect>')
        star = "*" if r.get("strength") == "lower" else ""
        val = "" if c is None else f"{c:+.0%}{star}"
        out.append(f'<text x="{label_w + w + 12}" y="{cy + 4:.1f}" class="end"><tspan class="s-1-t">{val}</tspan>'
                   f' <tspan class="v">{r["early"]:,} to {r["recent"]:,}</tspan></text>')
    out.append("</svg>")
    return "".join(out)
