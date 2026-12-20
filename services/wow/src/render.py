"""HTML building blocks shared by the report pages and the index. Every page is one
self-contained file: inline CSS, inline sort script, no external assets."""

from __future__ import annotations

import html
from collections.abc import Iterable, Sequence

from analysis import mmss

CLASS_COLORS = {
    "Druid": "#FF7C0A",
    "Hunter": "#AAD372",
    "Mage": "#3FC7EB",
    "Paladin": "#F48CBA",
    "Priest": "#FFFFFF",
    "Rogue": "#FFF468",
    "Shaman": "#0070DD",
    "Warlock": "#8788EE",
    "Warrior": "#C69B6D",
}

CSS = """
:root { color-scheme: dark; }
body { background:#16171b; color:#dcddde; font:14px/1.45 system-ui, sans-serif; margin:0; }
header, section { max-width:1400px; margin:0 auto; padding:12px 20px; }
header h1 { margin:8px 0 2px; font-size:24px; }
nav { position:sticky; top:0; background:#1e1f24; border-bottom:1px solid #333; padding:8px 0; z-index:2; }
.nav-in { max-width:1400px; margin:0 auto; padding:0 20px; }
.home-btn { display:inline-block; margin-top:10px; padding:4px 12px; background:#1e1f24; border:1px solid #2e2f35; border-radius:6px; text-decoration:none; font-size:13px; }
.home-btn:hover { background:#25262b; }
.incomplete { margin:12px 0 0; padding:8px 12px; border:1px solid #e8833a; border-left-width:4px; border-radius:6px; background:#2a1f16; color:#f0c8a6; font-size:13px; }
.incomplete b { color:#e8833a; }
.incomplete ul { margin:4px 0 0; padding-left:20px; }
.warn-badge { font-size:11px; font-weight:700; color:#16171b; background:#e8833a; border-radius:4px; padding:1px 5px; margin-left:6px; }
a.cal-warn { color:#e8833a; }
.wip { font-size:11px; font-weight:700; letter-spacing:0.5px; color:#16171b; background:#e6c34a; border-radius:4px; padding:2px 6px; vertical-align:middle; }
nav a { color:#9aa4ff; margin-right:16px; text-decoration:none; }
h2 { border-bottom:1px solid #333; padding-bottom:4px; margin-top:28px; }
h3 { margin:20px 0 6px; color:#b9bbbe; font-size:15px; }
a { color:#9aa4ff; }
.scroll { overflow-x:auto; }
table { border-collapse:collapse; margin:6px 0 14px; white-space:nowrap; }
th { background:#25262b; cursor:pointer; text-align:left; padding:5px 9px; position:sticky; top:0; font-weight:600; user-select:none; }
th:hover { background:#30323a; }
td { padding:4px 9px; border-top:1px solid #2a2b30; }
tbody tr:hover { background:#202127; }
tfoot td { border-top:2px solid #444; font-weight:600; }
.good { background:#1f4d2b; } .ok { background:#5a4a12; } .bad { background:#5c1f22; }
.good-t { color:#5fd37a; } .bad-t { color:#ff6b6b; } .ok-t { color:#e6c34a; }
.muted { color:#6d6f78; }
.small { font-size:12px; color:#9a9ca5; }
.cards { display:flex; flex-wrap:wrap; gap:10px; margin:10px 0; }
.card { background:#1e1f24; border:1px solid #2e2f35; border-radius:6px; padding:8px 14px; }
.card b { display:block; font-size:20px; }
.cal-months { display:flex; flex-wrap:wrap; gap:24px; }
.cal-month h3 { margin:8px 0 6px; }
table.cal { table-layout:fixed; white-space:normal; }
table.cal th { cursor:default; text-align:center; width:96px; }
table.cal td { vertical-align:top; height:64px; padding:4px 6px; border:1px solid #2a2b30; }
table.cal td.cal-out { background:#131417; }
table.cal td.cal-has { background:#1c2a20; }
table.cal td.cal-today { outline:2px solid #9aa4ff; outline-offset:-2px; }
.cal-day { font-size:12px; color:#9a9ca5; }
.cal-raid { display:block; font-size:12px; line-height:1.3; margin-top:2px; }
"""

SORT_JS = """
document.querySelectorAll('table:not(.cal) th').forEach(th => th.addEventListener('click', () => {
  const body = th.closest('table').tBodies[0];
  const i = [...th.parentNode.children].indexOf(th);
  const asc = th.dataset.asc !== '1';
  th.dataset.asc = asc ? '1' : '0';
  const key = c => c.dataset.sort ?? c.textContent;
  [...body.rows].sort((a, b) => {
    const x = key(a.cells[i]), y = key(b.cells[i]);
    const nx = parseFloat(x), ny = parseFloat(y);
    const r = !isNaN(nx) && !isNaN(ny) ? nx - ny : x.localeCompare(y);
    return asc ? r : -r;
  }).forEach(r => body.appendChild(r));
}));
"""


def esc(s: object) -> str:
    return html.escape(str(s))


def td(content: str, sort: object = None, css: str = "", title: str | None = None) -> str:
    attrs = ""
    if sort is not None:
        attrs += f' data-sort="{esc(sort)}"'
    if css:
        attrs += f' class="{css}"'
    if title:
        attrs += f' title="{esc(title)}"'
    return f"<td{attrs}>{content}</td>"


def none_td(title: str | None = None) -> str:
    """An empty cell that sorts below every value."""
    return td("—", sort=-1, css="muted", title=title)


def cards(items: Iterable[tuple[str, object]]) -> str:
    """Headline numbers: (label, value) pairs."""
    body = "".join(f'<div class="card"><b>{esc(v)}</b>{esc(k)}</div>' for k, v in items)
    return f'<div class="cards">{body}</div>'


def pct_td(value: float | None, expected: bool = True, title: str | None = None) -> str:
    if value is None or (not value and not expected):
        return none_td(title)
    css = "good" if value >= 0.9 else "ok" if value >= 0.6 else "bad"
    return td(f"{value:.0%}", sort=f"{value:.4f}", css=css, title=title)


def secs_td(ms: float | None) -> str:
    if ms is None:
        return none_td()
    return td(f"{ms / 1000:.1f}s", sort=f"{ms:.0f}")


def gap_td(ms: int | None) -> str:
    """A gap between fights as m:ss; — for none (the first pull)."""
    if ms is None:
        return none_td()
    return td(mmss(ms / 1000), sort=ms)


def count_td(n: int, bad_if_zero: bool = False) -> str:
    if not n:
        return td("0" if bad_if_zero else "·", sort=0, css="bad" if bad_if_zero else "muted")
    return td(str(n), sort=n)


def table(
    headers: Sequence[str],
    rows: Sequence[Iterable[str]],
    foot: Iterable[str] | None = None,
    cls: str = "",
) -> str:
    if not rows:
        return '<p class="muted">Nothing recorded.</p>'
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join(f"<tr>{''.join(r)}</tr>" for r in rows)
    tfoot = f"<tfoot><tr>{''.join(foot)}</tr></tfoot>" if foot else ""
    return (
        f'<div class="scroll"><table class="{cls}"><thead><tr>{head}</tr></thead>'
        f"<tbody>{body}</tbody>{tfoot}</table></div>"
    )


def page(title: str, header: str, body: str, nav: str = "") -> str:
    nav_html = f'<nav><div class="nav-in">{nav}</div></nav>' if nav else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title><style>{CSS}</style></head>
<body><header>{header}</header>
{nav_html}
{body}
<script>{SORT_JS}</script></body></html>
"""
