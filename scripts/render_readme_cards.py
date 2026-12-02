#!/usr/bin/env python3
"""Render thelistener29's GitHub profile README as a stack of animated SVG cards.

Every card is a self-contained SVG: inline CSS keyframes (with a
prefers-reduced-motion off-switch), one SMIL gradient sweep where CSS can't
reach, and JetBrains Mono embedded as a base64 WOFF2 data URI.  GitHub strips
scripts from README HTML, but SVG shown through <img> keeps its own <style>.

Usage:
    python3 scripts/render_readme_cards.py          # animated cards
    STATIC=1 python3 scripts/render_readme_cards.py # final frame (screenshots)
"""
from __future__ import annotations

import base64
import html
import json
import os
from collections import OrderedDict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CARD_DIR = ROOT / "cards"
FONT_PATH = ROOT / "scripts" / "fonts" / "jetbrains-mono-latin.woff2"
DATA_PATH = ROOT / "scripts" / "data" / "contributions.json"

STATIC = os.environ.get("STATIC", "").strip().lower() in {"1", "true", "yes"}

# ---------------------------------------------------------------------------
# Theme — lifted from the existing crimson / terminal profile
# ---------------------------------------------------------------------------
BG = "#0D1117"
PANEL = "#10151E"
GRID = "#1B222E"
BORDER = "#262D3A"
TEXT = "#E8E8E8"
MUTED = "#C9D1D9"
DIM = "#7D8590"
CRIMSON = "#B91C1C"
RED = "#E11D48"
RED_BRIGHT = "#F43F5E"
AMBER = "#F5B942"
CYAN = "#22D3EE"

HEAT = ["#161B22", "#4A1522", "#8B1730", "#C81E3D", "#F43F5E"]

USER = "thelistener29"
FONT_B64 = base64.b64encode(FONT_PATH.read_bytes()).decode()

COMMON_CSS = """
@font-face{font-family:'JBM';src:url(data:font/woff2;base64,__FONT__) format('woff2');font-weight:400 800;font-style:normal}
text{font-family:'JBM',ui-monospace,SFMono-Regular,monospace}
.rise{animation:rise .75s cubic-bezier(.22,.85,.25,1) both}
@keyframes rise{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:translateY(0)}}
.fadein{animation:fadein .8s ease both}
@keyframes fadein{from{opacity:0}to{opacity:1}}
.print{animation:printin .3s ease both;animation-delay:calc(var(--i)*18ms)}
@keyframes printin{from{opacity:0;transform:translateX(-7px)}to{opacity:1;transform:translateX(0)}}
.bar{transform-box:fill-box;transform-origin:bottom;animation:grow .85s cubic-bezier(.2,.9,.2,1) both;animation-delay:calc(var(--i)*85ms)}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
.cell{transform-box:fill-box;transform-origin:center;animation:cellin .35s ease-out both;animation-delay:calc(var(--i)*6ms)}
@keyframes cellin{from{opacity:0;transform:scale(.15)}to{opacity:1;transform:scale(1)}}
.tile{animation:tilein 1s cubic-bezier(.18,1.25,.3,1) both;animation-delay:calc(var(--d)*1s)}
@keyframes tilein{0%{opacity:0;transform:translateY(70px) rotate(-8deg) scale(.92)}68%{opacity:1;transform:translateY(-10px) rotate(3deg) scale(1.03)}100%{opacity:1;transform:translateY(0) rotate(0) scale(1)}}
.ring{opacity:0;transform-box:fill-box;transform-origin:center;animation:ring 3s ease-out infinite;animation-delay:calc(var(--d)*1s + 1s)}
@keyframes ring{0%{opacity:0;transform:scale(.3)}25%{opacity:.5}100%{opacity:0;transform:scale(2.5)}}
.nudge{animation:nudge 2s ease-in-out infinite}
@keyframes nudge{0%,100%{transform:translateX(0)}50%{transform:translateX(5px)}}
.cursor{animation:blink 1s step-end infinite}
@keyframes blink{50%{opacity:0}}
.dot{animation:dotpulse 2s ease-in-out infinite}
@keyframes dotpulse{0%,100%{opacity:1}50%{opacity:.3}}
.count-static{animation-name:fadein;animation-duration:.12s;animation-timing-function:ease;animation-fill-mode:both;animation-delay:var(--cd,1.4s)}
.count-smil text{opacity:0}
.card.static *{animation:none!important}
.card.static .count-smil,.card.static .shine,.card.static .ring{display:none}
@media(prefers-reduced-motion:reduce){*{animation:none!important}.count-smil{display:none}.shine{display:none}.ring{display:none}}
"""


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def load_contributions() -> list[dict]:
    if DATA_PATH.exists():
        payload = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        days = payload.get("contributions", payload.get("days", []))
        if days:
            return days
    # Graceful fallback so the script never fails in a fresh checkout.
    start = date.today() - timedelta(days=364)
    return [
        {"date": (start + timedelta(days=i)).isoformat(), "count": 0, "level": 0}
        for i in range(365)
    ]


def compute_stats(days: list[dict]) -> dict:
    months: OrderedDict[str, int] = OrderedDict()
    for d in days:
        key = str(d["date"])[:7]
        months[key] = months.get(key, 0) + int(d["count"])

    busiest = max(days, key=lambda d: int(d["count"]))
    streak = 0
    for d in reversed(days):
        if int(d["count"]) == 0:
            if streak == 0 and d["date"] == days[-1]["date"]:
                continue  # today is still in progress
            break
        streak += 1

    month_keys = list(months)[-12:]
    return {
        "total": sum(int(d["count"]) for d in days),
        "active": sum(1 for d in days if int(d["count"]) > 0),
        "streak": streak,
        "busiest": busiest,
        "months": [(k, months[k]) for k in month_keys],
        "best_month": max(months.items(), key=lambda kv: kv[1]),
    }


def counter(
    target: int,
    x: float,
    y: float,
    *,
    size: int = 34,
    weight: int = 800,
    fill: str = TEXT,
    anchor: str = "start",
    delay: float = 0.8,
    duration: float = 0.6,
    frames: int = 18,
    suffix: str = "",
    prefix: str = "c",
) -> tuple[str, str]:
    """Count-up text: discrete frames animated in CSS + a static fallback."""
    values = [int(round(target * i / (frames - 1))) for i in range(frames)]
    values[-1] = target
    texts = "".join(
        f'<text class="{prefix}f{i}" x="{x}" y="{y}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">'
        f"{v}{esc(suffix)}</text>"
        for i, v in enumerate(values)
    )
    static = (
        f'<text class="count-static" x="{x}" y="{y}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" '
        f'style="--cd:{delay + duration:.2f}s">{target}{esc(suffix)}</text>'
    )
    step = 100.0 / frames
    lines = []
    for i in range(frames):
        p1, p2 = i * step, (i + 1) * step
        if i == 0:
            body = (
                f"0%{{opacity:0}} 0.01%,{p2:.3f}%{{opacity:1}} "
                f"{p2 + 0.01:.3f}%,100%{{opacity:0}}"
            )
        else:
            body = (
                f"0%,{p1:.3f}%{{opacity:0}} {p1 + 0.01:.3f}%,{p2:.3f}%{{opacity:1}} "
                f"{p2 + 0.01:.3f}%,100%{{opacity:0}}"
            )
        lines.append(f"@keyframes {prefix}k{i}{{{body}}}")
        lines.append(
            f".{prefix}f{i}{{animation-name:{prefix}k{i};animation-duration:{duration}s;"
            f"animation-timing-function:linear;animation-fill-mode:both;"
            f"animation-delay:{delay}s}}"
        )
    return f'<g class="count-smil">{texts}</g>{static}', "\n".join(lines)


def shine_gradient(gid: str, dur: float, begin: float) -> str:
    """CSS can't animate gradientTransform, so this one sweep uses SMIL."""
    return (
        f'<linearGradient id="{gid}" x1="-1" y1="0" x2="0" y2="0">'
        f'<stop offset="0" stop-color="#fff" stop-opacity="0"/>'
        f'<stop offset="0.5" stop-color="#fff" stop-opacity="0.55"/>'
        f'<stop offset="1" stop-color="#fff" stop-opacity="0"/>'
        f'<animate attributeName="x1" values="-1;1.2;1.2" keyTimes="0;0.13;1" '
        f'dur="{dur}s" begin="{begin}s" repeatCount="indefinite"/>'
        f'<animate attributeName="x2" values="0;2.2;2.2" keyTimes="0;0.13;1" '
        f'dur="{dur}s" begin="{begin}s" repeatCount="indefinite"/>'
        f"</linearGradient>"
    )


def svg(
    width: int,
    height: int,
    defs: str,
    body: str,
    extra_css: str = "",
) -> str:
    css = COMMON_CSS.replace("__FONT__", FONT_B64)
    if extra_css:
        css += "\n" + extra_css
    root_class = "card static" if STATIC else "card"
    head = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" class="{root_class}">'
    )
    return head + "<defs>" + defs + "</defs>" + "<style><![CDATA[" + css + "]]></style>" + body + "</svg>"


GRID_DEF = (
    '<pattern id="grid" width="22" height="22" patternUnits="userSpaceOnUse">'
    f'<path d="M22 0H0V22" fill="none" stroke="{GRID}" stroke-width="1"/>'
    "</pattern>"
)


# ---------------------------------------------------------------------------
# 1. Hero — name, tagline, terminal badge that prints in row by row
# ---------------------------------------------------------------------------
BADGE = [
    "+----------------------+",
    "|  ID  : TL29 / ROOT   |",
    "+----------------------+",
    "|     .----------.     |",
    "|   .'            '.   |",
    "|  /   [ LOCKED ]   \\  |",
    "| |      /  \\       | |",
    "|  \\     \\__/      /  |",
    "|   '.            .'   |",
    "|     '----------'     |",
    "+----------------------+",
]


def hero_card() -> str:
    defs = GRID_DEF + shine_gradient("nameShine", 5.5, 1.8)
    parts = [
        f'<rect width="880" height="430" rx="18" fill="{BG}"/>',
        '<rect width="880" height="430" rx="18" fill="url(#grid)" opacity=".45"/>',
        f'<rect x=".75" y=".75" width="878.5" height="428.5" rx="17.25" fill="none" stroke="{BORDER}" stroke-width="1.5"/>',
    ]
    # window chrome
    for cx, color in ((28, CRIMSON), (45, "#8B949E"), (62, AMBER)):
        parts.append(f'<circle cx="{cx}" cy="27" r="4" fill="{color}"/>')
    parts.append(
        f'<text x="80" y="32" font-size="11" fill="{DIM}" letter-spacing="1">'
        f"{USER} ~ % whoami</text>"
    )
    parts.append(f'<circle class="dot" cx="730" cy="27" r="4" fill="{RED_BRIGHT}"/>')
    parts.append(
        f'<text x="852" y="31" font-size="10" fill="{MUTED}" text-anchor="end" '
        f'letter-spacing="1.2">STATUS: ACTIVE</text>'
    )
    parts.append(f'<line x1="24" y1="48" x2="856" y2="48" stroke="{BORDER}"/>')

    # ascii badge
    for i, row in enumerate(BADGE):
        parts.append(
            f'<text class="print" style="--i:{i}" x="36" y="{84 + i * 19}" '
            f'font-size="12.5" fill="{RED}" opacity=".9">{esc(row)}</text>'
        )
    parts.append(
        f'<text class="fadein" x="36" y="305" font-size="9" fill="{DIM}" '
        f'letter-spacing="2.2">// OPERATOR PROFILE</text>'
    )
    parts.append(
        f'<text class="fadein" x="36" y="326" font-size="9" fill="{DIM}" '
        f'letter-spacing="2.2">// SECTOR 29 :: CLASSIFIED</text>'
    )

    # identity
    parts.append(
        f'<text class="rise" style="animation-delay:.15s" x="350" y="104" '
        f'font-size="12" fill="{CRIMSON}" letter-spacing="2">> IDENTITY</text>'
    )
    parts.append(
        f'<text class="rise" style="animation-delay:.28s" x="350" y="164" '
        f'font-size="46" font-weight="800" letter-spacing="-1.5" fill="{TEXT}">{USER}</text>'
    )
    parts.append(
        f'<text class="shine" x="350" y="164" font-size="46" font-weight="800" '
        f'letter-spacing="-1.5" fill="url(#nameShine)">{USER}</text>'
    )
    parts.append(
        f'<text class="rise" style="animation-delay:.42s" x="350" y="198" '
        f'font-size="14" fill="{MUTED}">Cybersecurity Engineer &#183; Reverse Engineering</text>'
    )
    parts.append(
        f'<text class="rise" style="animation-delay:.54s" x="350" y="220" '
        f'font-size="14" fill="{MUTED}">Secure Software Development</text>'
    )
    parts.append(
        f'<line x1="350" y1="242" x2="846" y2="242" stroke="{CRIMSON}" stroke-opacity=".55"/>'
    )
    boot = [
        "[+] tracing execution flow &amp; binary behaviour",
        "[+] hardening software from first principles",
        "[+] learning why trusted systems fail",
    ]
    for i, line in enumerate(boot):
        parts.append(
            f'<text class="print" style="--i:{50 + i * 12}" x="350" y="{270 + i * 22}" '
            f'font-size="11.5" fill="{DIM}">{line}</text>'
        )
    parts.append(
        f'<text class="cursor" x="350" y="352" font-size="15" fill="{RED_BRIGHT}">&#9608;</text>'
    )
    parts.append(f'<line x1="24" y1="372" x2="856" y2="372" stroke="{BORDER}"/>')
    parts.append(
        f'<text class="fadein" x="36" y="397" font-size="9" fill="{DIM}" '
        f'letter-spacing="1.6">EST. 2025   //   SIGNAL: LOCKED   //   CLEARANCE: ROOT</text>'
    )
    parts.append(
        f'<text class="fadein" x="846" y="397" font-size="9" fill="{CRIMSON}" '
        f'text-anchor="end" letter-spacing="1.6">SCROLL TO DECODE</text>'
    )
    return svg(880, 430, defs, "".join(parts))


# ---------------------------------------------------------------------------
# 2. Heatmap — crimsom contribution grid, square by square
# ---------------------------------------------------------------------------
def heatmap_card(days: list[dict], stats: dict) -> str:
    cell, gap, step = 10, 3, 13
    x0, y0 = 46, 82

    start = date.fromisoformat(str(days[0]["date"]))
    lead = (start.weekday() + 1) % 7  # Sunday-first column padding
    cells: list[dict | None] = [None] * lead + list(days)
    while len(cells) % 7:
        cells.append(None)
    weeks = len(cells) // 7

    parts = [
        f'<rect width="880" height="210" rx="18" fill="{BG}"/>',
        '<rect width="880" height="210" rx="18" fill="url(#grid)" opacity=".35"/>',
        f'<rect x=".75" y=".75" width="878.5" height="208.5" rx="17.25" fill="none" stroke="{BORDER}" stroke-width="1.5"/>',
        f'<text x="32" y="38" font-size="15" font-weight="700" fill="{TEXT}" letter-spacing="1.5">CONTRIBUTION SIGNAL</text>',
        f'<text x="32" y="58" font-size="10.5" fill="{DIM}">{stats["total"]} commits in the last year &#183; {stats["active"]} active days</text>',
        f'<text x="848" y="38" font-size="10" fill="{CRIMSON}" text-anchor="end" letter-spacing="1.4">LAST 365 DAYS</text>',
    ]

    # month labels — skip buckets that would collide with the previous label
    prev = ""
    last_x = -100
    for w in range(weeks):
        d = cells[w * 7]
        if d is None:
            continue
        key = str(d["date"])[:7]
        lx = x0 + w * step
        if key != prev and lx - last_x >= 26:
            label = date.fromisoformat(str(d["date"])).strftime("%b").upper()
            parts.append(
                f'<text class="fadein" x="{lx}" y="74" font-size="9" '
                f'fill="{DIM}">{label}</text>'
            )
            last_x = lx
        prev = key

    # weekday labels
    for row, label in ((1, "MON"), (3, "WED"), (5, "FRI")):
        parts.append(
            f'<text x="12" y="{y0 + row * step + 8}" font-size="8.5" fill="{DIM}">{label}</text>'
        )

    # cells
    for idx, d in enumerate(cells):
        col, row = divmod(idx, 7)
        if d is None:
            continue
        lvl = max(0, min(4, int(d.get("level", 0))))
        parts.append(
            f'<rect class="cell" style="--i:{col}" x="{x0 + col * step}" '
            f'y="{y0 + row * step}" width="{cell}" height="{cell}" rx="2.5" '
            f'fill="{HEAT[lvl]}"><title>{esc(d["date"])}: {int(d["count"])} contributions</title></rect>'
        )

    grid_end = x0 + weeks * step - gap
    # legend
    ly = 190
    parts.append(f'<text x="{x0}" y="{ly + 8}" font-size="9" fill="{DIM}">LESS</text>')
    for i, color in enumerate(HEAT):
        parts.append(
            f'<rect x="{x0 + 36 + i * 14}" y="{ly}" width="10" height="10" rx="2.5" fill="{color}"/>'
        )
    parts.append(
        f'<text x="{x0 + 112}" y="{ly + 8}" font-size="9" fill="{DIM}">MORE</text>'
    )
    parts.append(
        f'<text x="{grid_end}" y="{ly + 8}" font-size="9" fill="{CRIMSON}" '
        f'text-anchor="end" letter-spacing="1.2">STAY IN THE RED</text>'
    )
    return svg(880, 210, GRID_DEF, "".join(parts))


# ---------------------------------------------------------------------------
# 3. Activity — monthly bars + headline stats
# ---------------------------------------------------------------------------
def activity_card(stats: dict) -> str:
    defs = GRID_DEF + shine_gradient("statShine", 6, 2.4)
    months = stats["months"]
    n = max(1, len(months))
    left, right = 60, 848
    baseline, top = 190, 82
    slot = (right - left) / n
    bw = min(40, slot - 16)
    peak = max(1, max(v for _, v in months))
    best_key = stats["best_month"][0]

    parts = [
        f'<rect width="880" height="280" rx="18" fill="{BG}"/>',
        '<rect width="880" height="280" rx="18" fill="url(#grid)" opacity=".35"/>',
        f'<rect x=".75" y=".75" width="878.5" height="278.5" rx="17.25" fill="none" stroke="{BORDER}" stroke-width="1.5"/>',
        f'<text x="32" y="36" font-size="15" font-weight="700" fill="{TEXT}" letter-spacing="1.5">MONTHLY VELOCITY</text>',
        f'<text x="32" y="56" font-size="10.5" fill="{DIM}">commits per month &#183; last {n} months</text>',
        f'<line x1="{left}" y1="{baseline}" x2="{right}" y2="{baseline}" stroke="{BORDER}"/>',
    ]

    for i, (key, value) in enumerate(months):
        is_best = key == best_key
        h = max(7, (value / peak) * (baseline - top))
        x = left + i * slot + (slot - bw) / 2
        y = baseline - h
        fill = RED_BRIGHT if is_best else "#8B1730"
        parts.append(
            f'<rect class="bar" style="--i:{i}" x="{x:.1f}" y="{y:.1f}" '
            f'width="{bw:.1f}" height="{h:.1f}" rx="4" fill="{fill}"/>'
        )
        parts.append(
            f'<text class="fadein" x="{x + bw / 2:.1f}" y="{y - 9:.1f}" font-size="10" '
            f'fill="{RED_BRIGHT if is_best else MUTED}" text-anchor="middle">{value}</text>'
        )
        label = date.fromisoformat(f"{key}-01").strftime("%b").upper()
        parts.append(
            f'<text x="{x + bw / 2:.1f}" y="{baseline + 18}" font-size="9" '
            f'fill="{DIM}" text-anchor="middle">{label}</text>'
        )

    # stats strip
    parts.append(f'<line x1="32" y1="220" x2="848" y2="220" stroke="{BORDER}"/>')
    busiest = stats["busiest"]
    bday = date.fromisoformat(str(busiest["date"]))
    stat_items = [
        ("s1", stats["total"], "", "TOTAL COMMITS", TEXT),
        ("s2", stats["active"], "", "ACTIVE DAYS", MUTED),
        ("s3", stats["streak"], "", "CURRENT STREAK", RED_BRIGHT),
    ]
    col_w = 816 / 4
    extra_css = ""
    for i, (prefix, target, suffix, label, color) in enumerate(stat_items):
        cx = 32 + i * col_w
        block, css = counter(
            target,
            cx,
            255,
            size=24,
            fill=color,
            delay=1.25 + i * 0.12,
            prefix=prefix,
            suffix=suffix,
        )
        parts.append(block)
        parts.append(
            f'<text class="fadein" x="{cx}" y="271" font-size="8.5" fill="{DIM}" '
            f'letter-spacing="1.3">{label}</text>'
        )
        extra_css += "\n" + css
    # 4th stat is a date, not a counter
    cx = 32 + 3 * col_w
    parts.append(
        f'<text x="{cx}" y="255" font-size="22" font-weight="800" fill="{RED_BRIGHT}">'
        f'{bday.day:02d} {bday.strftime("%b").upper()}</text>'
    )
    parts.append(
        f'<text x="{cx}" y="271" font-size="8.5" fill="{DIM}" letter-spacing="1.3">'
        f'BUSIEST DAY &#183; {int(busiest["count"])} COMMITS</text>'
    )
    return svg(880, 280, defs, "".join(parts), extra_css)


# ---------------------------------------------------------------------------
# 4. Three linked tiles
# ---------------------------------------------------------------------------
TILES = [
    {
        "file": "reverse.svg",
        "num": "01",
        "tag": "// REVERSE",
        "title": "Tear it apart.",
        "lines": ["Static &amp; dynamic analysis,", "debugging, decompilation."],
        "stat": 88,
        "stat_label": "RE ENGINEERING",
        "accent": RED,
        "url": "https://github.com/thelistener29?tab=repositories",
        "delay": 0.2,
    },
    {
        "file": "secure.svg",
        "num": "02",
        "tag": "// SECURE",
        "title": "Build it safe.",
        "lines": ["Security as a foundation,", "never an afterthought."],
        "stat": 85,
        "stat_label": "C / C++ SYSTEMS",
        "accent": CYAN,
        "url": "https://github.com/thelistener29/thelistener29",
        "delay": 0.45,
    },
    {
        "file": "research.svg",
        "num": "03",
        "tag": "// RESEARCH",
        "title": "Learn the why.",
        "lines": ["Vulnerabilities, failure modes,", "and how trusted systems break."],
        "stat": 80,
        "stat_label": "SECURITY / NET",
        "accent": AMBER,
        "url": "https://github.com/thelistener29?tab=overview",
        "delay": 0.7,
    },
]


def tile_card(tile: dict) -> str:
    accent = tile["accent"]
    delay = tile["delay"]
    defs = shine_gradient(f"tileShine{tile['num']}", 6.5, delay + 1.6)
    cblock, ccss = counter(
        tile["stat"],
        22,
        182,
        size=36,
        fill=accent,
        delay=delay + 0.55,
        prefix=f"t{tile['num']}",
        suffix="%",
    )
    parts = [
        f'<rect width="320" height="240" rx="16" fill="{BG}"/>',
        f'<rect x=".75" y=".75" width="318.5" height="238.5" rx="15.25" fill="none" stroke="{accent}" stroke-opacity=".35"/>',
        f'<path d="M16 0H304A16 16 0 0 1 320 16V18H0V16A16 16 0 0 1 16 0Z" fill="{accent}"/>',
    ]
    body = [
        f'<text x="298" y="96" font-size="132" font-weight="800" fill="{accent}" '
        f'opacity=".07" text-anchor="end">{tile["num"]}</text>',
        f'<text x="22" y="46" font-size="10.5" fill="{accent}" letter-spacing="2">{esc(tile["tag"])}</text>',
        f'<text x="22" y="80" font-size="19" font-weight="700" fill="{TEXT}">{esc(tile["title"])}</text>',
    ]
    for i, line in enumerate(tile["lines"]):
        body.append(
            f'<text x="22" y="{104 + i * 18}" font-size="10.5" fill="{DIM}">{line}</text>'
        )
    body.extend(
        [
            f'<line x1="22" y1="138" x2="298" y2="138" stroke="{BORDER}"/>',
            cblock,
            f'<text x="22" y="202" font-size="8.5" fill="{DIM}" letter-spacing="1.4">{esc(tile["stat_label"])}</text>',
            f'<circle class="ring" style="--d:{delay}" cx="298" cy="46" r="9" fill="none" '
            f'stroke="{accent}" stroke-width="1.5"/>',
            f'<circle cx="298" cy="46" r="3" fill="{accent}"/>',
            '<g class="nudge">'
            f'<text x="298" y="180" font-size="19" fill="{accent}" text-anchor="end">&#8594;</text>'
            "</g>",
            f'<text x="298" y="210" font-size="9" fill="{accent}" text-anchor="end" '
            f'letter-spacing="1.6">EXPLORE</text>',
        ]
    )
    parts.append(f'<g class="tile" style="--d:{delay}">' + "".join(body) + "</g>")
    parts.append(
        f'<rect class="shine" x="0" y="0" width="320" height="240" rx="16" '
        f'fill="url(#tileShine{tile["num"]})" opacity=".55"/>'
    )
    return svg(320, 240, defs, "".join(parts), ccss)


# ---------------------------------------------------------------------------
# 5. Featured repository
# ---------------------------------------------------------------------------
def repo_card() -> str:
    defs = GRID_DEF + shine_gradient("repoShine", 7, 2.2)
    parts = [
        f'<rect width="880" height="180" rx="18" fill="{BG}"/>',
        '<rect width="880" height="180" rx="18" fill="url(#grid)" opacity=".35"/>',
        f'<rect x=".75" y=".75" width="878.5" height="178.5" rx="17.25" fill="none" stroke="{BORDER}" stroke-width="1.5"/>',
        f'<text class="fadein" x="32" y="36" font-size="10" fill="{CRIMSON}" letter-spacing="2">// FEATURED REPOSITORY</text>',
        f'<text class="rise" style="animation-delay:.15s" x="32" y="78" font-size="28" font-weight="800" fill="{TEXT}">{USER}/{USER}</text>',
        f'<text class="rise" style="animation-delay:.3s" x="32" y="104" font-size="11.5" fill="{MUTED}">Profile README, generated SVG cards &amp; the source of truth for this page.</text>',
    ]
    pills = [("PUBLIC", CRIMSON), ("PYTHON", CYAN), ("AUTO-REFRESHED DAILY", AMBER)]
    px = 32
    for label, color in pills:
        w = len(label) * 6.2 + 18
        parts.append(
            f'<rect x="{px:.1f}" y="120" width="{w:.1f}" height="22" rx="11" fill="{color}" fill-opacity=".12" stroke="{color}" stroke-opacity=".5"/>'
        )
        parts.append(
            f'<text x="{px + w / 2:.1f}" y="135" font-size="8.5" fill="{color}" '
            f'text-anchor="middle" letter-spacing="1">{label}</text>'
        )
        px += w + 10
    parts.append(
        f'<text class="fadein" x="32" y="163" font-size="9" fill="{DIM}" letter-spacing="1.2">MAINTAINED IN THE OPEN   //   BRANCH: MAIN</text>'
    )
    parts.append(
        '<g class="nudge">'
        f'<text x="826" y="92" font-size="42" fill="{RED_BRIGHT}" text-anchor="end">&#8594;</text>'
        "</g>"
    )
    parts.append(
        f'<text x="826" y="118" font-size="9" fill="{CRIMSON}" text-anchor="end" '
        f'letter-spacing="1.6">VIEW REPO</text>'
    )
    return svg(880, 180, defs, "".join(parts))


# ---------------------------------------------------------------------------
def main() -> None:
    CARD_DIR.mkdir(parents=True, exist_ok=True)
    days = load_contributions()
    stats = compute_stats(days)

    outputs = {
        "hero.svg": hero_card(),
        "heatmap.svg": heatmap_card(days, stats),
        "activity.svg": activity_card(stats),
        "repo.svg": repo_card(),
    }
    for tile in TILES:
        outputs[tile["file"]] = tile_card(tile)

    for name, markup in outputs.items():
        (CARD_DIR / name).write_text(markup, encoding="utf-8")
        print(f"{'static ' if STATIC else ''}wrote cards/{name} ({len(markup) // 1024} KB)")


if __name__ == "__main__":
    main()
