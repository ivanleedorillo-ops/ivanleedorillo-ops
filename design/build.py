#!/usr/bin/env python3
"""Build the artwork for the GitHub profile README.

    python design/build.py            (run from the repository root)

Writes to assets/profile/:
    hero.svg       animated header; every letter is a vector path
    footer.svg     animated horizon line
    card-*.webp    the four project cards
    loadout.webp   stack and workflow panel

Needs Python 3.10+, `pip install fonttools uharfbuzz pillow`, and Google Chrome or
Microsoft Edge. GitHub serves repository SVGs with `default-src 'none'`, so an
SVG here cannot load fonts or images. That is why the hero's text is converted
to paths and the cards (which show screenshots) are rendered to WebP instead.

To update the profile, edit the CONTENT section below and run the script again.
"""

from __future__ import annotations

import html
import io
import os
import math
import random
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DESIGN = ROOT / "design"
FONTS = DESIGN / "fonts"
MEDIA = DESIGN / "media"
OUT = ROOT / "assets" / "profile"

# ---------------------------------------------------------------- CONTENT --

HERO = {
    "status": "OPEN TO INTERNSHIPS",
    "place": "PHILIPPINES  ·  UTC+08",
    "name": "Ivan Lee Dorillo",
    "motto": "AI-assisted dev.",
    "foot_left": "BSIT  ·  YEAR 03",
    "foot_right": "SELECTED WORK  ↓",
}

# Logo row under the motto: groups of (Simple Icons slug in design/icons/, color).
# Colors are each brand's own, brightened where the original is too dark on black.
TOOLBELT = [
    [("php", "#8892BF"), ("laravel", "#FF2D20"), ("mysql", "#5B9BD5"), ("javascript", "#F7DF1E"),
     ("html5", "#E34F26"), ("css", "#A274E8"), ("alpinedotjs", "#8BC0D0"), ("python", "#5A9FD4")],
    [("git", "#F03C2E"), ("github", "#F0F3F6"), ("visualstudiocode", "#23A9F2"), ("vite", "#9499FF")],
    [("googlegemini", "url(#gemini)"), ("openai", "#F0F3F6"), ("claude", "#D97757")],
]

CARDS = [
    {
        "slug": "horizondownload",
        "index": "01",
        "tags": "LARAVEL 12 · FFMPEG · QUEUES",
        "title": "HorizonDownload",
        "desc": "Queue-powered media downloader for public YouTube, TikTok and Facebook links.",
        "stat": "222 PHPUNIT TESTS  ·  90 BROWSER RUNS",
        "accent": "#3FD0FF",
        "visual": ("screenshot", "horizondownload.jpg"),
    },
    {
        "slug": "horizonbias",
        "index": "02",
        "tags": "LARAVEL 12 · DUAL-AI · ALPINE.JS",
        "title": "HorizonBias",
        "desc": "Gold market bias engine. Seven timeframes scored in PHP: AI advises, Laravel decides.",
        "stat": "7 TIMEFRAMES  ·  2 AI MODELS  ·  0 TRADE SIGNALS",
        "accent": "#F5C451",
        "visual": ("screenshot", "horizonbias.jpg"),
    },
    {
        "slug": "hypothestick",
        "index": "03",
        "tags": "CANVAS · GLSL · NEURAL TTS",
        "title": "HypotheStick Studio",
        "desc": "A browser animation studio for YouTube. Every video is code, played live at 60 fps.",
        "stat": "46 SHORTS  ·  4 LONG VIDEOS  ·  YTA-V2",
        "accent": "#B794FF",
        "visual": ("thumbs", ["yta-speed.jpg", "yta-blackhole.jpg", "yta-hole.jpg", "yta-moon.jpg"]),
    },
    {
        "slug": "php-learning-journey",
        "index": "04",
        "tags": "PHP · MYSQL · XAMPP",
        "title": "PHP Learning Journey",
        "desc": "Core PHP from the first variable to MySQL, one lesson at a time, in public.",
        "stat": "LESSON 04 / 27  ·  LEARNING IN PUBLIC",
        "accent": "#4ADE80",
        "visual": ("progress", {"done": ["variables", "arithmetic", "get-post", "math"], "total": 27}),
    },
]

LOADOUT = [
    ("ROLE", "Full-stack web developer  ·  BSIT, 3rd year"),
    ("BACKEND", "PHP 8  ·  Laravel 12  ·  MySQL  ·  queues & schedulers"),
    ("FRONTEND", "Alpine.js  ·  JavaScript  ·  HTML  ·  CSS  ·  Vite"),
    ("QUALITY", "PHPUnit  ·  Playwright  ·  CSP  ·  rate limiting"),
    ("CREATIVE", "Canvas 2D  ·  GLSL shaders  ·  Three.js  ·  Python TTS"),
    ("WORKFLOW", "AI writes the first draft  <b>→</b>  tests decide what ships"),
    ("STATUS", '<i class="dot"></i>Open to internships & collaborations'),
]

# ------------------------------------------------------------ TYPOGRAPHY --


class Face:
    """A font instance that can turn a line of text into one SVG path."""

    def __init__(self, filename: str, weight: float | None = None):
        font = TTFont(FONTS / filename)
        if weight is not None and "fvar" in font:
            font = instancer.instantiateVariableFont(font, {"wght": weight})
        buffer = io.BytesIO()
        font.save(buffer)
        data = buffer.getvalue()
        self.font = TTFont(io.BytesIO(data))
        self.glyphs = self.font.getGlyphSet()
        self.order = self.font.getGlyphOrder()
        self.upem = self.font["head"].unitsPerEm
        self.hb = hb.Font(hb.Face(data))

    def _shape(self, text: str):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf, {"kern": True, "liga": True})
        return buf.glyph_infos, buf.glyph_positions

    def width(self, text: str, size: float, tracking: float = 0) -> float:
        infos, positions = self._shape(text)
        scale = size / self.upem
        return sum(p.x_advance for p in positions) * scale + tracking * size * (len(infos) - 1)

    def path(self, text: str, x: float, y: float, size: float, tracking: float = 0, anchor: str = "start") -> str:
        infos, positions = self._shape(text)
        scale = size / self.upem
        total = self.width(text, size, tracking)
        if anchor == "middle":
            x -= total / 2
        elif anchor == "end":
            x -= total
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        cursor = x
        for info, pos in zip(infos, positions):
            glyph = self.glyphs[self.order[info.codepoint]]
            transform = (scale, 0, 0, -scale, cursor + pos.x_offset * scale, y - pos.y_offset * scale)
            glyph.draw(TransformPen(pen, transform))
            cursor += pos.x_advance * scale + tracking * size
        return pen.getCommands()


# ------------------------------------------------------------------ SVGs --

MOTION_CSS = """
@keyframes breathe { 0%, 100% { opacity: .72 } 50% { opacity: 1 } }
@keyframes sweep { 0% { transform: translateX(0) } 100% { transform: translateX(1540px) } }
@keyframes pulse { 0%, 100% { opacity: 1 } 50% { opacity: .2 } }
@keyframes twinkle { 0%, 100% { opacity: .15 } 50% { opacity: .7 } }
@keyframes emit { 0% { transform: translateY(10px); opacity: 0 } 4% { opacity: .85 } 24% { transform: translateY(-28px); opacity: 0 } 100% { transform: translateY(-28px); opacity: 0 } }
.emit { animation: emit 10s ease-out infinite; opacity: 0 }
.breathe { animation: breathe 7s ease-in-out infinite }
.sweep { animation: sweep 6.5s cubic-bezier(.55, 0, .45, 1) infinite }
.pulse { animation: pulse 2.2s ease-in-out infinite }
.twinkle { animation: twinkle 4s ease-in-out infinite }
@media (prefers-reduced-motion: reduce) { * { animation: none !important } }
"""


def horizon_defs(width: int, peak: float = 0.5) -> str:
    """Shared gradients. `peak` is where along the line (0-1) the light is brightest."""
    return f"""
    <linearGradient id="line" x1="0" x2="1" y1="0" y2="0">
      <stop offset="0" stop-color="#FF5A2E" stop-opacity="0"/>
      <stop offset="{peak * 0.44:.3f}" stop-color="#FF6A3D" stop-opacity=".5"/>
      <stop offset="{peak:.3f}" stop-color="#FFE7B8"/>
      <stop offset="{peak + (1 - peak) * 0.56:.3f}" stop-color="#FF6A3D" stop-opacity=".5"/>
      <stop offset="1" stop-color="#FF5A2E" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="spark" x1="0" x2="1">
      <stop offset="0" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset=".5" stop-color="#FFFFFF"/>
      <stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="sun" cx=".5" cy=".5" r=".5">
      <stop offset="0" stop-color="#FF8A4C" stop-opacity=".62"/>
      <stop offset=".45" stop-color="#FF5A2E" stop-opacity=".2"/>
      <stop offset="1" stop-color="#FF5A2E" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="core" cx=".5" cy=".5" r=".5">
      <stop offset="0" stop-color="#FFD9A0" stop-opacity=".55"/>
      <stop offset="1" stop-color="#FFB26B" stop-opacity="0"/>
    </radialGradient>
    <filter id="soft" x="-20%" y="-200%" width="140%" height="500%"><feGaussianBlur stdDeviation="6"/></filter>"""


def horizon_layer(width: int, y: float, glow: bool = True, cx: float | None = None) -> str:
    assert width == 1280, "the sweep keyframes travel 1540px (width + 260)"
    cx = width / 2 if cx is None else cx
    parts = []
    if glow:
        parts.append(
            f'<g class="breathe">'
            f'<ellipse cx="{cx}" cy="{y + 6}" rx="{width * 0.46:.0f}" ry="150" fill="url(#sun)"/>'
            f'<ellipse cx="{cx}" cy="{y}" rx="{width * 0.2:.0f}" ry="26" fill="url(#core)"/>'
            f"</g>"
        )
    parts.append(f'<rect x="0" y="{y - 3}" width="{width}" height="6" fill="url(#line)" opacity=".7" filter="url(#soft)"/>')
    parts.append(f'<rect x="0" y="{y - 0.75}" width="{width}" height="1.5" fill="url(#line)"/>')
    parts.append(
        f'<rect class="sweep" x="-260" y="{y - 1.25}" width="260" height="2.5" '
        f'fill="url(#spark)" opacity=".9"/>'
    )
    return "\n  ".join(parts)


SPARKLE = "M0 -1C.11 -.22 .22 -.11 1 0C.22 .11 .11 .22 0 1C-.11 .22 -.22 .11 -1 0C-.22 -.11 -.11 -.22 0 -1Z"


def sparkle(x: float, y: float, size: float, fill: str, extra: str = "") -> str:
    return f'<path d="{SPARKLE}" transform="translate({x} {y}) scale({size})" fill="{fill}"{extra}/>'


LOOP = 10  # seconds; every hero animation repeats on this shared timeline
EASE = ".42 0 .58 1"
EASE_IN = ".55 0 .9 .55"  # speeds up, like a fall
EASE_OUT = ".1 .45 .45 1"  # slows down, like a throw
LINEAR = "0 0 1 1"

CAT_X, HORIZON = 1060, 432
ROW_LEFT, ROW_TOP, ICON_SIZE, ICON_STEP, GROUP_GAP = 80, 371, 34, 52, 22

# The Desert Eagle is drawn pointing along -x. Gun-local (0, 0) is the paw on its grip.
GUN_SCALE, GRIP = 0.9, (6, 8)


def gun_point(x: float, y: float) -> tuple[float, float]:
    """Pistol drawing coordinates -> gun-local coordinates."""
    return ((x - GRIP[0]) * GUN_SCALE, (y - GRIP[1]) * GUN_SCALE)


MUZZLE, PORT = gun_point(-120, -22.5), gun_point(-27, -26)
MAG_IN, MAG_PAW = gun_point(13, 30), gun_point(18, 58)  # magazine centre in the grip; paw under the grip

# Cat-local poses: (0, 0) is the middle of the laptop's bottom edge on the horizon, -y is up.
SHOULDERS = ((-56, -108), (56, -108))
LID_PAWS = ((-46, -140), (46, -140))
UP_PAWS = ((-110, -208), (112, -210))  # the laptop flip
REST_PAWS = ((-84, -62), (84, -62))
HOLSTER = (-50, -62)  # paw on the grip of the holstered pistol (mirrored, barrel to the right)
RELOAD_POSE = ((-72, -122), 45.0)  # muzzle up, clear of the name
SMOKE_POSE = ((-142, -170), 90.0)
POUCH = (42, -52)

# Timeline in seconds. Shot, reload and holster times come from shot_plan().
FLIP, HELMET_ON, GRAB, DRAWN = 1.30, 1.86, 2.12, 2.42
FIRST_SHOT, SHOT_GAP, MAG_SIZE = 2.70, 0.22, 8  # .50 AE: seven in the magazine plus one chambered
RESPAWN, RESPAWN_GAP = 7.55, 0.06
HELMET_OFF, LAPTOP_DROP, LAPTOP_BACK = 8.58, 8.72, 9.18


def rot(p: tuple[float, float], deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))


def add(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    return (a[0] + b[0], a[1] + b[1])


def xy(p: tuple[float, float]) -> str:
    return f"{p[0]:.1f} {p[1]:.1f}"


def animate(kind: str, frames: list[tuple], ease: bool = True, transform: bool = True) -> str:
    """One SMIL animation on the shared LOOP timeline.

    frames: (seconds, value) or (seconds, value, keySpline of the segment that ends there), from 0 to LOOP.
    """
    times = [round(f[0], 3) for f in frames]
    assert times[0] == 0 and times[-1] == LOOP, frames
    assert all(a < b for a, b in zip(times, times[1:])), frames
    key_times = ";".join(f"{t / LOOP:.4f}" for t in times)
    values = ";".join(f[1] for f in frames)
    if ease:
        mode = f'calcMode="spline" keySplines="{";".join(f[2] if len(f) > 2 else EASE for f in frames[1:])}"'
    else:
        mode = 'calcMode="linear"'
    target = f'attributeName="transform" type="{kind}"' if transform else f'attributeName="{kind}"'
    return f'<animate{"Transform" if transform else ""} {target} dur="{LOOP}s" repeatCount="indefinite" keyTimes="{key_times}" values="{values}" {mode}/>'


def fade(frames: list[tuple]) -> str:
    return animate("opacity", frames, ease=False, transform=False)


def flash(start: float, rise: float, end: float, peak: str = "1", fall: float | None = None) -> list[tuple]:
    """Opacity frames: hidden, visible from `start` (+rise), hidden again after `end` (+fall)."""
    return [(0, "0"), (start, "0"), (start + rise, peak), (end, peak), (end + (rise if fall is None else fall), "0"), (LOOP, "0")]


def windows(spans: list[tuple[float, float]], rise: float = 0.03, on: str = "1", off: str = "0") -> list[tuple]:
    """Opacity frames that are `on` inside each (start, end) span and `off` elsewhere. Spans may touch 0 or LOOP."""
    frames = [(0, on if spans[0][0] == 0 else off)]
    for start, end in spans:
        if start > 0:
            frames += [(start, off), (start + rise, on)]
        if end < LOOP:
            frames += [(end, on), (end + rise, off)]
    if frames[-1][0] != LOOP:
        frames.append((LOOP, on if spans[-1][1] >= LOOP else off))
    return frames


def toolbelt_layout() -> list[dict]:
    items, x = [], ROW_LEFT
    for group_index, group in enumerate(TOOLBELT):
        for slug, color in group:
            svg = (DESIGN / "icons" / f"{slug}.svg").read_text(encoding="utf-8")
            items.append({
                "slug": slug, "color": color, "group": group_index, "x": x,
                "cx": x + ICON_SIZE / 2, "cy": ROW_TOP + ICON_SIZE / 2,
                "d": re.search(r'<path d="([^"]+)"', svg).group(1),
                "name": html.unescape(re.search(r"<title>(.*?)</title>", svg).group(1)),
                "spark": "#A88BFA" if color.startswith("url(") else color,
            })
            x += ICON_STEP
        x += GROUP_GAP
    return items


def aim_pivot(item: dict) -> tuple[float, float]:
    """Where the paw holds the pistol: high for the nearest logos so the barrel clears them, low for far ones
    so the gun stays under the name."""
    reach = (CAT_X - 112 - item["cx"]) / (CAT_X - 112 - ROW_LEFT)
    return (-112.0, -194 + 56 * math.sqrt(min(1, max(0, reach))))


def aim_angle(pivot: tuple[float, float], target: tuple[float, float]) -> float:
    """Rotation that puts the barrel axis through the target. The axis runs along gun-local y = MUZZLE[1]
    (above the paw), so in gun-local coordinates the target must sit at (-something, MUZZLE[1])."""
    dx, dy = target[0] - CAT_X - pivot[0], target[1] - HORIZON - pivot[1]
    distance = math.hypot(dx, dy)
    assert distance * 0.9 > math.hypot(*MUZZLE), "target too close to the paw"
    return math.degrees(math.atan2(dy, dx)) - 180 + math.degrees(math.asin(MUZZLE[1] / distance))


def shot_plan(items: list[dict]) -> dict:
    """Nearest logo first: a full magazine, a reload, then the rest. Logos respawn left to right."""
    fight, shots, t = {}, [], FIRST_SHOT
    for k, item in enumerate(reversed(items)):
        if k == MAG_SIZE:
            fight["mag_drop"] = shots[-1]["t"] + 0.27
            fight["insert"] = fight["mag_drop"] + 0.225
            fight["release"] = fight["insert"] + 0.10
            t = fight["insert"] + 0.36
        pivot = aim_pivot(item)
        angle = aim_angle(pivot, (item["cx"], item["cy"]))
        item["hit"] = t + 0.06
        shots.append({"k": k, "t": t, "pivot": pivot, "angle": angle, "item": item,
                      "muzzle": add((CAT_X, HORIZON), add(pivot, rot(MUZZLE, angle)))})
        t += SHOT_GAP
    assert len(shots) > MAG_SIZE
    fight["shots"] = shots
    fight["holster"] = shots[-1]["t"] + 1.07  # barrel up and smoking in between
    for i, item in enumerate(items):
        item["respawn"] = RESPAWN + i * RESPAWN_GAP
    return fight


def build_toolbelt(items: list[dict]) -> str:
    """The logo row. Each logo pops when it is hit and bounces back in at respawn."""
    out, scale = [], ICON_SIZE / 24
    for prev, item in zip(items, items[1:]):
        if item["group"] != prev["group"]:
            mid = (prev["x"] + ICON_SIZE + item["x"]) / 2
            out.append(f'<rect x="{mid - 0.5:.1f}" y="{ROW_TOP + 3}" width="1" height="{ICON_SIZE - 6}" fill="#FFF" opacity=".16"/>')
    for item in items:
        h, r = item["hit"], item["respawn"]
        opacity = [(0, "1"), (h + 0.05, "1"), (h + 0.16, "0"), (r, "0"), (r + 0.06, "1"), (LOOP, "1")]
        size = [(0, "1"), (h, "1"), (h + 0.09, "1.45"), (h + 0.17, ".3"), (r - 0.01, ".2"), (r + 0.12, "1.18"), (r + 0.22, "1"), (LOOP, "1")]
        out.append(
            f'<g transform="translate({item["cx"]} {item["cy"]})"><g>'
            f'{fade(opacity)}{animate("scale", size)}'
            f'<path d="{item["d"]}" transform="translate({-ICON_SIZE / 2} {-ICON_SIZE / 2}) scale({scale})" fill="{item["color"]}"/>'
            "</g></g>"
        )
    return "\n  ".join(out)


def build_gunfx(shots: list[dict]) -> str:
    """Drawn above the logos: crosshair, tracers and impact sparks (absolute coordinates)."""
    out = []
    for shot in shots:
        t, (mx, my), item = shot["t"], shot["muzzle"], shot["item"]
        tx, ty = item["cx"], item["cy"]
        length = math.hypot(tx - mx, ty - my)
        line = f'x1="{mx:.1f}" y1="{my:.1f}" x2="{tx:.1f}" y2="{ty:.1f}"'
        out.append(
            f'<g opacity="0">{fade(flash(t, 0.015, t + 0.08))}'
            f'<line {line} stroke="#FF8A4C" stroke-width="8" stroke-linecap="round" opacity=".55" filter="url(#iconGlow)"/>'
            f'<line {line} stroke="#FFE7B8" stroke-width="3" stroke-linecap="round" stroke-dasharray="{length:.0f} {length:.0f}">'
            f'{animate("stroke-dashoffset", [(0, f"{length:.0f}"), (t, f"{length:.0f}"), (t + 0.05, "0"), (LOOP, "0")], ease=False, transform=False)}'
            "</line></g>"
        )
        h = item["hit"]
        rays = "".join(
            f'<line x1="{12 * math.cos(math.radians(a)):.1f}" y1="{12 * math.sin(math.radians(a)):.1f}" '
            f'x2="{22 * math.cos(math.radians(a)):.1f}" y2="{22 * math.sin(math.radians(a)):.1f}"/>'
            for a in range(0, 360, 45)
        )
        dots = "".join(
            f'<circle cx="{27 * math.cos(math.radians(a)):.1f}" cy="{27 * math.sin(math.radians(a)):.1f}" r="2.2"/>'
            for a in range(22, 360, 90)
        )
        out.append(
            f'<g transform="translate({tx} {ty})"><g opacity="0">'
            f'{fade([(0, "0"), (h, "0"), (h + 0.02, "1"), (h + 0.3, "0"), (LOOP, "0")])}'
            f'{animate("scale", [(0, ".4"), (h, ".4"), (h + 0.3, "1.5"), (LOOP, "1.5")])}'
            f'<g>{fade([(0, "1"), (h + 0.05, "1"), (h + 0.11, "0"), (LOOP, "0")])}<circle r="10" fill="#FFF3DC"/></g>'
            f'<g stroke="{item["spark"]}" stroke-width="3" stroke-linecap="round">{rays}</g>'
            f'<g fill="{item["spark"]}">{dots}</g></g></g>'
        )

    first, last = shots[0], shots[-1]
    move = [(0, f'{first["item"]["cx"]} {first["item"]["cy"]}')]
    size = [(0, "1.3")]
    for prev, shot in zip([None] + shots, shots):
        t, pos = shot["t"], f'{shot["item"]["cx"]} {shot["item"]["cy"]}'
        if prev is not None:
            move += [(prev["t"] + 0.08, f'{prev["item"]["cx"]} {prev["item"]["cy"]}'), (t - 0.05, pos)]
        size += [(t - 0.05, "1.3"), (t - 0.005, "1"), (t + 0.1, "1")]
    move += [(LOOP, f'{last["item"]["cx"]} {last["item"]["cy"]}')]
    size += [(LOOP, "1.3")]
    ticks = "".join(
        f'<line x1="{14 * dx}" y1="{14 * dy}" x2="{27 * dx}" y2="{27 * dy}"/>' for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
    )
    out.append(
        f'<g>{animate("translate", move)}<g opacity="0">'
        f'{fade(flash(first["t"] - 0.3, 0.15, last["t"] + 0.12))}'
        f'<g>{animate("scale", size)}'
        f'<circle r="21" fill="none" stroke="#FF5A4E" stroke-width="2"/>'
        f'<g stroke="#FF5A4E" stroke-width="2" stroke-linecap="round">{ticks}</g>'
        f'<circle r="2.6" fill="#FF5A4E"/></g></g></g>'
    )
    return "\n  ".join(out)


def build_hud(mono: Face, fight: dict) -> str:
    """Footer readout during the fight: hits so far and the rounds left in the magazine."""
    shots, insert = fight["shots"], fight["insert"]
    total, hits = len(shots), [shot["item"]["hit"] for shot in shots]
    show, hide = GRAB, fight["holster"] + 0.25
    y, size, track, step = 510, 15, 0.16, 11
    label_w, count_w, pips_w = mono.width("PERFECT", size, track), mono.width(f"{total}/{total}", size, track), MAG_SIZE * step - 6
    x0 = 640 - (label_w + 14 + count_w + 22 + pips_w) / 2
    label_end, count_x = x0 + label_w, x0 + label_w + 14
    pips_x = count_x + count_w + 22

    out = [
        f'<g opacity="0">{fade(flash(show, 0.15, hits[-1] - 0.02, fall=0.02))}'
        f'<path d="{mono.path("HITS", label_end, y, size, tracking=track, anchor="end")}" fill="#8B8F98"/></g>',
        f'<g opacity="0">{fade(flash(hits[-1], 0.02, hide, fall=0.2))}'
        f'<path d="{mono.path("PERFECT", label_end, y, size, tracking=track, anchor="end")}" fill="#3DDC84"/></g>',
    ]
    for count in range(total + 1):
        start = show if count == 0 else hits[count - 1]
        end = hits[count] - 0.02 if count < total else hide
        color = "#3DDC84" if count == total else "#FFC75A"
        out.append(
            f'<g opacity="0">{fade(flash(start, 0.15 if count == 0 else 0.02, end, fall=0.2 if count == total else 0.02))}'
            f'<path d="{mono.path(f"{count:02d}/{total}", count_x, y, size, tracking=track)}" fill="{color}"/></g>'
        )

    pip = "M0 13V4.5Q0 0 2.5 0Q5 0 5 4.5V13Z"
    outlines = "".join(
        f'<path d="{pip}" transform="translate({pips_x + i * step:.1f} {y - 12})" fill="none" stroke="#4A4D55" stroke-width="1.2"/>'
        for i in range(MAG_SIZE)
    )
    out.append(f'<g opacity="0">{fade(flash(show, 0.15, hide, fall=0.2))}{outlines}</g>')
    for i in range(MAG_SIZE):
        # eight rounds (seven plus one chambered) leave right to left; the fresh magazine brings back seven
        fired = shots[MAG_SIZE - 1 - i]["t"]
        frames = [(0, "0"), (show, "0"), (show + 0.15, "1"), (fired, "1"), (fired + 0.02, "0")]
        second = 2 * MAG_SIZE - 2 - i
        if i < MAG_SIZE - 1 and second < total:
            frames += [(insert, "0"), (insert + 0.03, "1"), (shots[second]["t"], "1"), (shots[second]["t"] + 0.02, "0")]
        frames.append((LOOP, "0"))
        out.append(f'<path d="{pip}" transform="translate({pips_x + i * step:.1f} {y - 12})" fill="#FFC75A" opacity="0">{fade(frames)}</path>')

    blink = [(0, "0")]
    t = shots[MAG_SIZE - 1]["t"] + 0.08
    while t + 0.18 < insert:
        blink += [(t, "0"), (t + 0.01, "1"), (t + 0.09, "1"), (t + 0.1, "0")]
        t += 0.18
    blink.append((LOOP, "0"))
    out.append(
        f'<g opacity="0">{fade(blink)}'
        f'<path d="{mono.path("RELOAD", pips_x + pips_w + 18, y, size, tracking=track)}" fill="#FF5A4E"/></g>'
    )
    return "\n  ".join(out)


def deagle(slide: str = "", mag: str = "") -> str:
    """Desert Eagle side view in drawing coordinates, barrel along -x. slide/mag: optional SMIL children."""
    edge = "#2A2D35"
    rail_cuts = "".join(f'<rect x="{cx}" y="-35.6" width="6" height="2.2" fill="{edge}"/>' for cx in range(-108, -50, 12))
    serrations = "".join(f'<line x1="{sx}" y1="-31" x2="{sx}" y2="-16"/>' for sx in range(1, 16, 3))
    dots = "".join(f'<circle cx="{gx + gy * 0.28:.1f}" cy="{gy}" r=".9"/>' for gy in range(8, 40, 5) for gx in range(0, 15, 4))
    return f"""
      <path d="M-8 -3H15Q19 -3 20 2L31 40Q32 46 26 47L7 48Q2 48 1 43L-9 4Z" fill="#16171B" stroke="#FFB27A" stroke-opacity=".45" stroke-width="1.2"/>
      <path d="M-3 3H13L23 39L9 40Z" fill="#23252B"/><g fill="#34373F">{dots}</g>
      <g fill="#F49AB0" transform="translate(16 31) rotate(-16)"><ellipse cy="2.4" rx="3.6" ry="3"/>
        <circle cx="-3.6" cy="-2.6" r="1.5"/><circle cy="-4" r="1.5"/><circle cx="3.6" cy="-2.6" r="1.5"/></g>
      <g>{mag}<path d="M2 44L28 42L29.5 49Q30 52 27 52L5 53Q2 53 2 50Z" fill="#BFC5CF" stroke="{edge}" stroke-width="1"/></g>
      <path d="M-44 -4L-47 12Q-48 21 -40 21H-16Q-10 21 -9 15L-7 -4" fill="none" stroke="#AEB4BE" stroke-width="4.4" stroke-linejoin="round"/>
      <path d="M-47.5 11L-53 13" stroke="#AEB4BE" stroke-width="3.6" stroke-linecap="round"/>
      <path d="M-25 -2Q-19 6 -24 14" fill="none" stroke="{edge}" stroke-width="3.4" stroke-linecap="round"/>
      <path d="M-88 -14H12L13 -3H-42L-58 -7H-82Z" fill="#A9AFBA" stroke="{edge}" stroke-width="1.2" stroke-linejoin="round"/>
      <circle cx="21" cy="-27" r="4.4" fill="none" stroke="#7B828E" stroke-width="2.8"/>
      <path d="M-120 -33H-44V-13H-115Q-120 -13 -120 -18Z" fill="url(#deagleSteel)" stroke="{edge}" stroke-width="1.2"/>
      <rect x="-112" y="-26" width="50" height="2" rx="1" fill="#5C626D" opacity=".75"/>
      <rect x="-115" y="-37.5" width="68" height="4.5" rx="1" fill="#9097A3" stroke="{edge}" stroke-width="1"/>{rail_cuts}
      <path d="M-115 -37L-113 -42H-107L-106 -37Z" fill="{edge}"/>
      <rect x="-50" y="-32" width="58" height="19" fill="#6D7480"/>
      <g>{slide}
        <path d="M-48 -36H15Q19 -36 19 -32V-15Q19 -12 16 -12H-48Z" fill="url(#deagleSteel)" stroke="{edge}" stroke-width="1.2"/>
        <rect x="-46" y="-35" width="60" height="2" rx="1" fill="#FFF" opacity=".6"/>
        <rect x="-37" y="-30" width="19" height="8" rx="1.5" fill="{edge}"/>
        <g stroke="#4B515C" stroke-width="1.3">{serrations}</g>
        <rect x="9" y="-41" width="8" height="5" rx="1" fill="{edge}"/>
      </g>
      <rect x="-31" y="-13" width="17" height="3.4" rx="1.7" fill="#5A606B"/>"""


def camo(seed: int, box: tuple[float, float, float, float], count: int) -> str:
    rng = random.Random(seed)
    colors = ["#5B5A3C", "#9A8C64", "#4A4532", "#6E7A4C", "#A89A70"]
    x0, y0, x1, y1 = box
    out = []
    for i in range(count):
        cx, cy = rng.uniform(x0, x1), rng.uniform(y0, y1)
        out.append(
            f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rng.uniform(5, 13):.1f}" ry="{rng.uniform(3.5, 8):.1f}" '
            f'transform="rotate({rng.uniform(-40, 40):.0f} {cx:.1f} {cy:.1f})" fill="{colors[i % len(colors)]}"/>'
        )
    return "".join(out)


VEST = "M-56 -118C-71 -104 -78 -80 -79 -50L-79 -38H79L79 -50C78 -80 71 -104 56 -118Z"
HELMET = "M-109 -230C-112 -266 -82 -301 0 -303C82 -301 112 -266 109 -230C72 -239 -72 -239 -109 -230Z"


def build_cat(x: float, y: float, fight: dict) -> str:
    """A black chibi cat in sunglasses at a laptop on the horizon at (x, y).

    Local coordinates: (0, 0) is the middle of the laptop's bottom edge, negative y is up.
    One LOOP: vibe and type; flip the laptop away to show the plate carrier; a helmet
    drops on; draw the Desert Eagle from the chest holster; shoot a magazine, reload,
    shoot the rest; barrel up, smoke, holster; peek over the shades with a wink; flick
    the helmet off as the laptop falls back into place. Outlines get an amber rim
    light by drawing each shape slightly wider in amber underneath the black.
    """
    ink, rim = "#0B0C0F", "#FFB27A"
    ears = ["-92,-222 -70,-318 -20,-262", "92,-222 70,-318 20,-262"]
    cheeks = ["-94,-196 -116,-166 -84,-150", "94,-196 116,-166 84,-150"]
    shots, holster = fight["shots"], fight["holster"]
    drop, insert, release = fight["mag_drop"], fight["insert"], fight["release"]
    first, last, eighth = shots[0], shots[-1], shots[MAG_SIZE - 1]

    def twitch(side: int) -> str:
        """Ear flick: out and back twice, around the base of the ear."""
        pivot = f"{56 * side} -242"
        frames = [(0, f"0 {pivot}")]
        for t in ((0.62, 4.62, 9.5) if side < 0 else (0.98, 3.3, 8.2)):
            frames += [(t, f"0 {pivot}"), (t + 0.06, f"{13 * side} {pivot}"), (t + 0.13, f"0 {pivot}"),
                       (t + 0.19, f"{9 * side} {pivot}"), (t + 0.27, f"0 {pivot}")]
        frames.append((LOOP, f"0 {pivot}"))
        return animate("rotate", frames)

    flicks = {ears[0]: twitch(-1), ears[1]: twitch(1)}

    def silhouette(color: str, grow: float, parts: list[str], head: bool = True) -> str:
        shapes = [f'<ellipse cx="0" cy="-192" rx="{100 + grow}" ry="{80 + grow}" fill="{color}"/>'] if head else []
        for points in parts:
            shapes.append(
                f'<polygon points="{points}" fill="{color}" stroke="{color}" '
                f'stroke-width="{10 + grow * 2}" stroke-linejoin="round">{flicks.get(points, "")}</polygon>'
            )
        return "".join(shapes)

    pink_ears = "".join(
        f'<polygon points="{points}" fill="#F49AB0" opacity=".42" stroke="#F49AB0" stroke-width="5" stroke-linejoin="round">{twitch(side)}</polygon>'
        for side, points in ((-1, "-82,-238 -70,-296 -42,-262"), (1, "82,-238 70,-296 42,-262"))
    )

    # ---- eyes and shades
    peek = holster + 0.04  # peek over the shades and wink

    def eye(ex: float, wink: bool) -> str:
        blink = [(0, "1 1"), (peek + 0.07, "1 1"), (peek + 0.17, "1 .08"), (peek + 0.29, "1 1")]
        if wink:
            blink += [(peek + 0.47, "1 1"), (peek + 0.59, "1 .08"), (peek + 0.79, "1 .08"), (peek + 0.91, "1 1")]
        blink += [(LOOP, "1 1")]
        look = [(0, "0 0"), (peek + 0.05, "0 0"), (peek + 0.35, "2 -6"), (peek + 0.82, "2 -6"), (peek + 1.0, "0 0"), (LOOP, "0 0")]
        return (
            f'<g transform="translate({ex} -206)"><g>{animate("scale", blink, ease=False)}'
            '<ellipse rx="22" ry="25" fill="url(#catEye)"/>'
            f'<g>{animate("translate", look)}'
            f'<ellipse cx="-6" cy="3" rx="13" ry="17" fill="{ink}"/>'
            '<circle cx="-12" cy="-8" r="6.5" fill="#FFF"/>'
            '<circle cx="5" cy="11" r="2.6" fill="#FFF" opacity=".85"/>'
            "</g></g></g>"
        )

    lens = [(-73, -229), (11, -229)]  # x, y of each 62 x 48 lens
    glint_x = [(0, "-120 0"), (0.55, "-120 0"), (1.05, "120 0"), (1.1, "-120 0"), (DRAWN + 0.03, "-120 0"), (DRAWN + 0.48, "120 0"), (LOOP, "120 0")]
    glint_o = [(0, "0"), (0.53, "0"), (0.6, ".7"), (1.0, ".7"), (1.06, "0"), (DRAWN + 0.01, "0"), (DRAWN + 0.08, ".85"),
               (DRAWN + 0.43, ".85"), (DRAWN + 0.49, "0"), (LOOP, "0")]
    slide = [(0, "0 0"), (peek, "0 0"), (peek + 0.27, "0 30"), (peek + 0.8, "0 30"), (peek + 1.0, "0 0"), (LOOP, "0 0")]
    shades = f"""
      <g>{animate("translate", slide)}
        <g stroke="#08080A" stroke-width="5">{"".join(f'<rect x="{lx}" y="{ly}" width="62" height="48" rx="15" fill="url(#lens)"/>' for lx, ly in lens)}</g>
        <g clip-path="url(#lensClip)"><rect x="-20" y="-245" width="26" height="80" fill="url(#glint)" transform="skewX(-24)">
          {animate("translate", glint_x, ease=False)}{fade(glint_o)}</rect></g>
        {"".join(f'<path d="M{lx + 11} {ly + 11}q8 -4 18 -3" fill="none" stroke="#FFF" stroke-opacity=".55" stroke-width="3" stroke-linecap="round"/>' for lx, ly in lens)}
        <rect x="-81" y="-236" width="162" height="10" rx="5" fill="#141418"/>
        <rect x="-75" y="-236" width="150" height="1.5" rx=".75" fill="#FFF" opacity=".3"/>
        <rect x="-12" y="-220" width="24" height="5" rx="2.5" fill="#141418"/>
      </g>"""

    # ---- helmet: drops on after the flip, flicked off before the laptop comes back
    helmet_drop = [(0, "0 -560"), (HELMET_ON - 0.33, "0 -340"), (HELMET_ON, "0 0", ".3 0 .7 .5"), (HELMET_ON + 0.08, "0 -12", EASE_OUT),
                   (HELMET_ON + 0.16, "0 0", EASE_IN), (HELMET_OFF, "0 0"), (HELMET_OFF + 0.5, "-70 -560", ".3 .4 .7 1"), (LOOP, "0 -560")]
    helmet_spin = [(0, "-16 0 -266"), (HELMET_ON - 0.33, "-16 0 -266"), (HELMET_ON, "0 0 -266"), (HELMET_OFF, "0 0 -266"),
                   (HELMET_OFF + 0.5, "-50 0 -266", ".3 .4 .7 1"), (LOOP, "-16 0 -266")]
    squash = [(0, "1 1"), (HELMET_ON, "1 1"), (HELMET_ON + 0.04, "1.07 .88"), (HELMET_ON + 0.14, "1 1"), (LOOP, "1 1")]
    flag = (
        '<g transform="translate(26 -287) rotate(9)"><rect width="28" height="16" rx="2" fill="#0038A8"/>'
        '<rect y="8" width="28" height="8" fill="#CE1126"/><path d="M0 0L13.9 8L0 16Z" fill="#FFF"/>'
        '<circle cx="4.6" cy="8" r="2.2" fill="#FCD116"/></g>'
    )
    helmet = f"""
      <g>{animate("translate", helmet_drop)}<g>{animate("rotate", helmet_spin)}
        <g transform="translate(0 -232)"><g>{animate("scale", squash)}<g transform="translate(0 232)">
          <path d="{HELMET}" fill="{rim}" opacity=".8" stroke="{rim}" stroke-width="4.4"/>
          <path d="{HELMET}" fill="#77704F"/>
          <g clip-path="url(#helmetClip)">{camo(5, (-112, -305, 112, -228), 34)}</g>
          <path d="M-109 -230C-72 -239 72 -239 109 -230" fill="none" stroke="#3A3727" stroke-width="6" stroke-linecap="round"/>
          <rect x="-105" y="-263" width="21" height="10" rx="2.5" fill="#2A2B26"/><rect x="84" y="-263" width="21" height="10" rx="2.5" fill="#2A2B26"/>
          <g fill="#55574F"><rect x="-101" y="-260" width="4" height="4" rx="1"/><rect x="-93" y="-260" width="4" height="4" rx="1"/>
            <rect x="89" y="-260" width="4" height="4" rx="1"/><rect x="97" y="-260" width="4" height="4" rx="1"/></g>
          <path d="M-15 -299H15L12 -283H-12Z" fill="#2A2B26"/><circle cx="0" cy="-291" r="2.6" fill="#6B6E64"/>
          {flag}
          <path d="M-74 -284C-44 -299 30 -300 64 -291" fill="none" stroke="#FFF" stroke-opacity=".28" stroke-width="3" stroke-linecap="round"/>
        </g></g></g>
      </g></g>
      <g opacity="0">{fade(flash(HELMET_ON - 0.01, 0.01, HELMET_OFF, fall=0.01))}
        <g opacity=".8">{silhouette(rim, 2.2, ears, head=False)}</g>{silhouette(ink, 0, ears, head=False)}{pink_ears}
      </g>"""

    # ---- head motion
    bob = [(0, "0 0"), (0.3, "0 8"), (0.6, "0 0"), (0.9, "0 8"), (1.12, "0 0"), (1.26, "0 6"), (1.38, "0 -8"), (1.6, "0 0"),
           (HELMET_ON, "0 0"), (HELMET_ON + 0.05, "0 9"), (HELMET_ON + 0.2, "0 0")]
    for shot in shots:
        bob += [(shot["t"], "0 0"), (shot["t"] + 0.04, "0 4"), (shot["t"] + 0.15, "0 0")]
    bob += [(HELMET_OFF - 0.04, "0 0"), (HELMET_OFF, "0 4"), (HELMET_OFF + 0.08, "0 -7"), (HELMET_OFF + 0.25, "0 0"),
            (LAPTOP_BACK, "0 0"), (LAPTOP_BACK + 0.06, "0 5"), (LAPTOP_BACK + 0.18, "0 0"), (9.55, "0 8"), (9.8, "0 0"), (LOOP, "0 0")]
    tilt = [(0, "0 0 -190"), (2.2, "0 0 -190"), (DRAWN, "-6 0 -190"), (last["t"] + 0.12, "-6 0 -190"), (last["t"] + 0.34, "4 0 -190"),
            (holster, "4 0 -190"), (holster + 0.18, "-9 0 -190"), (peek + 0.8, "-9 0 -190"), (peek + 1.0, "0 0 -190"), (9.3, "0 0 -190"),
            (9.5, "6 0 -190"), (9.8, "6 0 -190"), (LOOP, "0 0 -190")]
    screen = [(0, "1"), (FLIP, "1"), (FLIP + 0.15, "0"), (LAPTOP_BACK - 0.05, "0"), (LAPTOP_BACK + 0.1, "1"), (LOOP, "1")]

    def blush(cx: float) -> str:
        lines = "".join(f'<line x1="{cx + dx - 2}" y1="-166" x2="{cx + dx + 2}" y2="-174"/>' for dx in (-7, 0, 7))
        return (f'<ellipse cx="{cx}" cy="-170" rx="15" ry="8" fill="#FF7A9A" opacity=".36"/>'
                f'<g stroke="#FF9BB3" stroke-opacity=".8" stroke-width="1.8" stroke-linecap="round">{lines}</g>')

    shout = [(FLIP - 0.06, FLIP + 0.3), (HELMET_ON - 0.02, HELMET_ON + 0.22)]  # open mouth
    blep = [(0, 1.0), (peek + 0.48, peek + 1.1), (9.4, LOOP)]  # tongue out: typing, and with the wink
    mouth = f"""
      <g>{fade(windows(shout, on="0", off="1"))}
        <path d="M-12 -161Q-6 -154 0 -161Q6 -154 12 -161" fill="none" stroke="#D5D8DE" stroke-opacity=".75" stroke-width="2.4" stroke-linecap="round"/></g>
      <g opacity="0">{fade(windows(shout))}
        <path d="M-10 -163Q0 -159 10 -163Q9 -148 0 -147Q-9 -148 -10 -163Z" fill="#2A0F18" stroke="#D5D8DE" stroke-opacity=".5" stroke-width="1.4"/>
        <ellipse cx="0" cy="-151.5" rx="5" ry="3" fill="#F27D9A"/></g>
      <g opacity="0">{fade(windows(blep))}
        <path d="M-4 -159.5V-154Q-4 -149.5 0 -149.5Q4 -149.5 4 -154V-159.5Z" fill="#F27D9A"/>
        <line x1="0" y1="-157" x2="0" y2="-153" stroke="#D9607F" stroke-width="1" stroke-linecap="round"/></g>"""

    sweat = f"""
      <g transform="translate(100 -222)"><g opacity="0">{fade(flash(drop - 0.14, 0.05, insert + 0.05, fall=0.12))}
        {animate("translate", [(0, "0 -4"), (drop - 0.14, "0 -4"), (insert + 0.17, "0 8"), (LOOP, "0 8")])}
        <path d="M0 -9C3 -4 6.5 0 6.5 3.8C6.5 7.4 3.6 9.6 0 9.6C-3.6 9.6 -6.5 7.4 -6.5 3.8C-6.5 0 -3 -4 0 -9Z" fill="#8FD8FF" stroke="{ink}" stroke-width="1.2"/>
        <ellipse cx="-2.2" cy="3" rx="1.6" ry="2.6" fill="#FFF" opacity=".8"/></g></g>"""

    pops = "".join(  # sparkles when the helmet lands
        f'<g transform="translate({sx} {sy})"><g>'
        f'{animate("scale", [(0, "0"), (HELMET_ON + d, "0"), (HELMET_ON + d + 0.12, "1", EASE_OUT), (HELMET_ON + d + 0.4, "0", EASE_IN), (LOOP, "0")])}'
        f'<path d="{SPARKLE}" transform="scale({size})" fill="#FFD27A"/></g></g>'
        for sx, sy, size, d in ((-134, -284, 13, 0), (136, -268, 11, 0.04), (-120, -224, 8, 0.08), (118, -318, 8, 0.11))
    )

    heart_t = peek + 0.62
    heart = f"""
      <g transform="translate(88 -238)"><g opacity="0">
        {fade([(0, "0"), (heart_t, "0"), (heart_t + 0.08, "1"), (heart_t + 0.6, "1"), (heart_t + 0.85, "0"), (LOOP, "0")])}
        {animate("translate", [(0, "0 0"), (heart_t, "0 0"), (heart_t + 0.85, "14 -46", EASE_OUT), (LOOP, "14 -46")])}
        <g>{animate("scale", [(0, ".3"), (heart_t, ".3"), (heart_t + 0.14, "1.25", EASE_OUT), (heart_t + 0.26, "1"), (LOOP, "1")])}
          <path d="M0 6C-7 0 -11 -3.5 -11 -8C-11 -11.5 -8.3 -13.5 -5.5 -13.5C-3 -13.5 -1.2 -12 0 -10C1.2 -12 3 -13.5 5.5 -13.5C8.3 -13.5 11 -11.5 11 -8C11 -3.5 7 0 0 6Z" fill="#FF7A9A"/>
          <ellipse cx="-5.5" cy="-8.5" rx="2" ry="2.8" fill="#FFF" opacity=".7" transform="rotate(30 -5.5 -8.5)"/></g></g></g>"""

    note = ('<ellipse rx="5.2" ry="3.9" transform="rotate(-22)"/><rect x="3.4" y="-19" width="2.2" height="19" rx="1"/>'
            '<path d="M5.6 -19q8 3 6.5 11q-1.5 -5.5 -6.5 -6.5z"/>')
    notes = "".join(  # music notes while it vibes at the laptop
        f'<g transform="translate({nx} {ny})"><g opacity="0">'
        f'{fade([(0, "0"), (t0, "0"), (t0 + 0.12, ".9"), (t0 + 0.6, ".9"), (t0 + 0.85, "0"), (LOOP, "0")])}'
        f'{animate("translate", [(0, "0 0"), (t0, "0 0"), (t0 + 0.85, f"{dx} -38", EASE_OUT), (LOOP, f"{dx} -38")])}'
        f'<g fill="#FFC75A">{note}</g></g></g>'
        for nx, ny, dx, t0 in ((128, -252, 10, 0.05), (-132, -262, -8, 0.42), (126, -242, 12, 9.1))
    )

    whiskers = "".join(
        f'<line x1="{s * 60}" y1="{y1}" x2="{s * 132}" y2="{y2}"/>'
        for s in (-1, 1)
        for y1, y2 in ((-180, -192), (-172, -171), (-164, -150))
    )
    head = f"""
    <g>{animate("translate", bob)}<g>{animate("rotate", tilt)}
      <g opacity=".8">{silhouette(rim, 2.2, ears + cheeks)}</g>
      {silhouette(ink, 0, ears + cheeks)}
      {pink_ears}
      <g>{fade(screen)}<ellipse cx="0" cy="-140" rx="120" ry="78" fill="url(#screenLight)" clip-path="url(#catHead)"/></g>
      {eye(-40, wink=False)}{eye(40, wink=True)}
      {blush(-68)}{blush(68)}
      <path d="M-8 -177H8L0 -168Z" fill="#F49AB0" stroke="#F49AB0" stroke-width="3" stroke-linejoin="round"/>
      {mouth}
      <g stroke="#E8EAEE" stroke-opacity=".38" stroke-width="1.6" stroke-linecap="round">{whiskers}</g>
      {shades}
      {helmet}
      {sweat}{pops}{heart}
    </g></g>"""

    # ---- body and gear (hidden behind the laptop until the flip)
    # everything stays above y = 0.2 so nothing peeks out under the laptop base (which ends at y = 1)
    body = "M-52 -124C-72 -112 -82 -78 -82 -42C-82 -16 -70 -2 -50 -2H50C70 -2 82 -16 82 -42C82 -78 72 -112 52 -124Z"
    feet = "".join(
        f'<ellipse cx="{fx}" cy="-12" rx="26.2" ry="12.2" fill="{rim}" opacity=".8"/><ellipse cx="{fx}" cy="-12" rx="24" ry="10" fill="{ink}"/>'
        f'<g stroke="#2C2F37" stroke-width="2.2" stroke-linecap="round"><line x1="{fx - 7}" y1="-9" x2="{fx - 7}" y2="-4"/><line x1="{fx + 7}" y1="-9" x2="{fx + 7}" y2="-4"/></g>'
        for fx in (-34, 34)
    )
    pouches = "".join(
        f'<rect x="{px - 11}" y="-63" width="22" height="27" rx="3" fill="#58533A" stroke="#2E2C20" stroke-width="1"/>'
        f'<rect x="{px - 11}" y="-63" width="22" height="9" rx="3" fill="#6E6848"/>'
        f'<rect x="{px - 4}" y="-58.5" width="8" height="3.5" rx="1" fill="#3E3B2A"/>'
        for px in (14, 40)
    )
    straps = "".join(f'<rect x="{sx}" y="-106" width="9" height="44" rx="1.5" fill="#4A4632"/>' for sx in (14, 44))
    gear = f"""
    <path d="{body}" fill="{rim}" opacity=".8" stroke="{rim}" stroke-width="4.4"/>
    <path d="{body}" fill="{ink}"/>
    {feet}
    <path d="{VEST}" fill="#77704F" stroke="{rim}" stroke-opacity=".55" stroke-width="2"/>
    <g clip-path="url(#vestClip)">{camo(3, (-84, -122, 84, -34), 42)}
      <g>{animate("translate", [(0, "-90 0"), (HELMET_ON - 0.02, "-90 0"), (HELMET_ON + 0.34, "200 0"), (LOOP, "200 0")], ease=False)}
        <rect x="-40" y="-130" width="26" height="110" fill="url(#glint)" opacity=".55" transform="skewX(-20)"/></g></g>
    <g stroke="#3E3B2A" stroke-width="2.2"><line x1="-76" y1="-72" x2="76" y2="-72"/><line x1="-78" y1="-66" x2="78" y2="-66"/></g>
    {pouches}
    <rect x="56" y="-66" width="20" height="30" rx="3" fill="#4E4A34" stroke="#2E2C20" stroke-width="1"/>
    <path d="M70 -66Q73 -84 67 -100" fill="none" stroke="#1C1D22" stroke-width="3" stroke-linecap="round"/><circle cx="67" cy="-101" r="2.6" fill="#1C1D22"/>
    <rect x="-82" y="-38" width="164" height="11" rx="3" fill="#2A2B24"/>
    <rect x="-11" y="-40.5" width="22" height="15" rx="3" fill="#3D3F38" stroke="#6B6E64" stroke-width="1"/>
    <rect x="-5" y="-35.5" width="10" height="5" rx="1" fill="#24251F"/>
    <g opacity="1">{fade([(0, "1"), (GRAB, "1"), (GRAB + 0.01, "0"), (holster, "0"), (holster + 0.01, "1"), (LOOP, "1")])}
      <g transform="translate({xy(HOLSTER)}) scale(-1 1)"><g transform="scale({GUN_SCALE}) translate({-GRIP[0]} {-GRIP[1]})">{deagle()}</g></g>
    </g>
    <path d="M-4 -103H62Q71 -103 71 -94V-75Q71 -66 62 -66H9L-4 -77Z" fill="#1C1D22" stroke="{rim}" stroke-opacity=".4" stroke-width="1.2"/>
    <rect x="0" y="-101" width="66" height="1.6" rx=".8" fill="#FFF" opacity=".18"/>
    {straps}"""

    # ---- the pistol: poses (t, paw position, rotation) from the grab to the holster
    reload_at, reload_tilt = RELOAD_POSE
    poses = [(0, HOLSTER, 0.0), (GRAB, HOLSTER, 0.0), (GRAB + 0.14, (-130, -124), first["angle"] * 0.4), (DRAWN, first["pivot"], first["angle"])]
    for prev, shot in zip(shots, shots[1:]):
        if shot["k"] == MAG_SIZE:
            poses += [(prev["t"] + 0.12, prev["pivot"], prev["angle"]), (drop - 0.02, reload_at, reload_tilt),
                      (insert - 0.02, reload_at, reload_tilt), (insert + 0.04, add(reload_at, (2, -6)), reload_tilt - 7),
                      (insert + 0.13, reload_at, reload_tilt), (shot["t"] - 0.08, shot["pivot"], shot["angle"])]
        else:
            poses += [(prev["t"] + 0.10, prev["pivot"], prev["angle"]), (shot["t"] - 0.05, shot["pivot"], shot["angle"])]
    poses += [(last["t"] + 0.12, last["pivot"], last["angle"]), (last["t"] + 0.34, *SMOKE_POSE), (holster - 0.30, *SMOKE_POSE),
              (holster - 0.14, (-132, -112), 40.0), (holster, HOLSTER, 0.0), (LOOP, HOLSTER, 0.0)]
    gun_move = [(t, xy(p)) for t, p, _ in poses]
    gun_aim = [(t, f"{a:.2f}") for t, _, a in poses]
    gun_flip = [(0, "-1 1"), (GRAB + 0.04, "-1 1"), (GRAB + 0.14, "1 1"), (holster - 0.16, "1 1"), (holster - 0.02, "-1 1"), (LOOP, "-1 1")]
    kick, recoil, flare, cycle = [(0, "0")], [(0, "0 0")], [(0, "0")], [(0, "0 0")]
    for shot in shots:
        t = shot["t"]
        kick += [(t, "0"), (t + 0.03, "15"), (t + 0.2, "0")]
        recoil += [(t, "0 0"), (t + 0.03, "9 0"), (t + 0.17, "0 0")]
        flare += [(t, "0"), (t + 0.015, "1"), (t + 0.075, "0")]
        if shot is eighth:  # slide locks back on the empty magazine until the reload
            cycle += [(t, "0 0"), (t + 0.02, "13 0"), (release, "13 0"), (release + 0.03, "0 0")]
        elif shot is last:
            cycle += [(t, "0 0"), (t + 0.02, "13 0"), (holster - 0.32, "13 0"), (holster - 0.29, "0 0")]
        else:
            cycle += [(t, "0 0"), (t + 0.02, "13 0"), (t + 0.09, "0 0")]
    for frames, value in ((kick, "0"), (recoil, "0 0"), (flare, "0"), (cycle, "0 0")):
        frames.append((LOOP, value))
    mag_seated = [(0, "1"), (drop, "1"), (drop + 0.01, "0"), (insert, "0"), (insert + 0.01, "1"), (LOOP, "1")]
    star = " ".join(
        f"{(17 if i % 2 == 0 else 6) * math.cos(math.radians(i * 22.5)):.1f},{(17 if i % 2 == 0 else 6) * math.sin(math.radians(i * 22.5)):.1f}"
        for i in range(16)
    )
    grip_paw = (
        f'<ellipse rx="16.5" ry="14.5" fill="{rim}" opacity=".8"/><ellipse rx="14.5" ry="12.5" fill="{ink}"/>'
        '<g stroke="#2C2F37" stroke-width="2" stroke-linecap="round"><line x1="-5" y1="4" x2="-5" y2="9"/><line x1="4" y1="4" x2="4" y2="9"/></g>'
    )
    pistol = f"""
    <g opacity="0">{fade(flash(GRAB, 0.01, holster, fall=0.01))}
      <g>{animate("translate", gun_move)}<g>{animate("rotate", gun_aim)}<g>{animate("scale", gun_flip, ease=False)}
        <g>{animate("rotate", kick)}<g>{animate("translate", recoil)}
          <g transform="scale({GUN_SCALE}) translate({-GRIP[0]} {-GRIP[1]})">{deagle(animate("translate", cycle, ease=False), fade(mag_seated))}</g>
          <g transform="translate({xy(MUZZLE)})" opacity="0">{fade(flare)}
            <circle r="28" fill="#FFB46B" opacity=".55" filter="url(#catGlow)"/>
            <path d="M0 -10L-50 0L0 10Z" fill="#FFD27A"/><path d="M-3 -5L-32 0L-3 5Z" fill="#FFF7E0"/>
            <polygon points="{star}" fill="#FFE7B8"/>
          </g>
          {grip_paw}
        </g></g>
      </g></g></g>
    </g>"""

    # ---- paws and arms
    lid_l, lid_r = LID_PAWS
    up_l, up_r = UP_PAWS
    rest_l, rest_r = REST_PAWS

    def tap(p: tuple[float, float]) -> tuple[float, float]:
        return (p[0], p[1] + 5)

    left = [(0, lid_l), (0.15, tap(lid_l)), (0.27, lid_l), (0.45, tap(lid_l)), (0.57, lid_l), (0.75, tap(lid_l)), (0.87, lid_l),
            (1.12, lid_l), (1.28, (-52, -130)), (1.40, up_l), (1.56, add(up_l, (-2, -4))), (1.80, rest_l), (GRAB - 0.16, rest_l)]
    left += [(t, p) for t, p, _ in poses if GRAB <= t <= holster]
    left += [(holster + 0.06, HOLSTER), (holster + 0.24, rest_l), (HELMET_OFF - 0.16, rest_l), (HELMET_OFF - 0.02, (-104, -252)),
             (HELMET_OFF + 0.06, (-92, -296)), (HELMET_OFF + 0.26, rest_l), (LAPTOP_BACK - 0.14, rest_l), (LAPTOP_BACK, lid_l),
             (9.45, tap(lid_l)), (9.57, lid_l), (9.75, tap(lid_l)), (9.87, lid_l), (LOOP, lid_l)]
    mag_at = add(reload_at, rot(MAG_PAW, reload_tilt))
    right = [(0, lid_r), (0.30, tap(lid_r)), (0.42, lid_r), (0.60, tap(lid_r)), (0.72, lid_r), (0.90, tap(lid_r)), (1.02, lid_r),
             (1.12, lid_r), (1.28, (52, -130)), (1.40, up_r), (1.56, add(up_r, (2, -4))), (1.80, rest_r),
             (drop - 0.16, rest_r), (drop, POUCH), (insert - 0.09, add(mag_at, (6, 24))), (insert, mag_at), (insert + 0.06, mag_at),
             (insert + 0.26, rest_r), (LAPTOP_BACK - 0.14, rest_r), (LAPTOP_BACK, lid_r),
             (9.30, tap(lid_r)), (9.42, lid_r), (9.60, tap(lid_r)), (9.72, lid_r), (LOOP, lid_r)]

    def arm(shoulder: tuple[float, float], track: list[tuple]) -> str:
        anim = (animate("x2", [(t, f"{p[0]:.1f}") for t, p in track], transform=False)
                + animate("y2", [(t, f"{p[1]:.1f}") for t, p in track], transform=False))
        (sx, sy), (ex, ey) = shoulder, track[0][1]
        line = f'x1="{sx}" y1="{sy}" x2="{ex}" y2="{ey}" stroke-linecap="round"'
        return (f'<line {line} stroke="{rim}" stroke-opacity=".8" stroke-width="27.4">{anim}</line>'
                f'<line {line} stroke="{ink}" stroke-width="23">{anim}</line>')

    def paw(track: list[tuple], holding: str = "", beans: list[tuple] | None = None) -> str:
        pads = (f'<g fill="#F49AB0" opacity="0">{fade(beans)}<ellipse cy="3.5" rx="7.5" ry="5.8"/>'
                '<circle cx="-9.5" cy="-5" r="3.3"/><circle cy="-8.8" r="3.5"/><circle cx="9.5" cy="-5" r="3.3"/></g>') if beans else ""
        return (
            f'<g>{animate("translate", [(t, xy(p)) for t, p in track])}{holding}'
            f'<ellipse rx="21.2" ry="17.2" fill="{rim}" opacity=".8"/><ellipse rx="19" ry="15" fill="{ink}"/>'
            '<g stroke="#2C2F37" stroke-width="2.2" stroke-linecap="round"><line x1="-7" y1="4" x2="-7" y2="10"/><line x1="7" y1="4" x2="7" y2="10"/></g>'
            f"{pads}</g>"
        )

    new_mag = (
        f'<g opacity="0">{fade(flash(drop, 0.01, insert, fall=0.01))}<g transform="rotate({reload_tilt - 16:.1f})">'
        '<rect x="-6" y="-40" width="12" height="38" rx="2" fill="#2B2D33" stroke="#4A4D55" stroke-width="1"/>'
        '<rect x="-4" y="-45" width="8" height="7" rx="2.5" fill="#E3B04B"/>'
        '<rect x="-7" y="-8" width="14" height="5" rx="1.5" fill="#BFC5CF"/></g></g>'
    )
    paws = (
        f'<g>{fade([(0, "1"), (GRAB, "1"), (GRAB + 0.01, "0"), (holster, "0"), (holster + 0.01, "1"), (LOOP, "1")])}{paw(left, beans=windows([(1.33, 1.62), (HELMET_OFF - 0.1, HELMET_OFF + 0.18)]))}</g>'
        f"{paw(right, new_mag, windows([(1.33, 1.62)]))}"
    )
    arms = arm(SHOULDERS[0], left) + arm(SHOULDERS[1], right)

    # ---- brass, the empty magazine and barrel smoke (cat-local)
    rng = random.Random(21)
    debris = []
    for shot in shots:
        t = shot["t"]
        x0, y0 = add(shot["pivot"], rot(PORT, shot["angle"]))
        vx, vy, g = -(50 + 60 * rng.random()), -(250 + 90 * rng.random()), 1500
        ground = -3 - 4 * rng.random()
        air = (-vy + math.sqrt(vy * vy + 2 * g * (ground - y0))) / g
        path = [(t + air * s, (x0 + vx * air * s, y0 + vy * air * s + 0.5 * g * (air * s) ** 2), LINEAR) for s in (0.2, 0.4, 0.6, 0.8, 1.0)]
        land_x = x0 + vx * air
        move = [(0, xy((x0, y0))), (t, xy((x0, y0)))] + [(tt, xy(p), sp) for tt, p, sp in path]
        move += [(t + air + 0.07, xy((land_x - 5, ground - 6)), EASE_OUT), (t + air + 0.14, xy((land_x - 8, ground)), EASE_IN), (LOOP, xy((land_x - 8, ground)))]
        spin_end = 90 * round((900 + 300 * rng.random()) / 90)
        spin = [(0, "0"), (t, "0"), (t + air, f"{spin_end}", LINEAR), (LOOP, f"{spin_end}")]
        debris.append(
            f'<g opacity="0">{fade(flash(t + 0.01, 0.01, t + air + 0.5, fall=0.25))}<g>{animate("translate", move)}<g>{animate("rotate", spin)}'
            '<rect x="-2.4" y="-5.5" width="4.8" height="11" rx="1.6" fill="#E8B656"/><rect x="-2.4" y="3.6" width="4.8" height="1.9" fill="#A8741F"/>'
            "</g></g></g>"
        )

    mx0, my0 = add(reload_at, rot(MAG_IN, reload_tilt))
    fall = math.sqrt(2 * (-7 - my0) / 2200)
    mag_path = [(drop + fall * s, (mx0 - 16 * s, my0 + (-7 - my0) * s * s), LINEAR) for s in (0.25, 0.5, 0.75, 1.0)]
    mag_move = [(0, xy((mx0, my0))), (drop, xy((mx0, my0)))] + [(tt, xy(p), sp) for tt, p, sp in mag_path]
    mag_move += [(drop + fall + 0.08, xy((mx0 - 20, -15)), EASE_OUT), (drop + fall + 0.16, xy((mx0 - 23, -7)), EASE_IN), (LOOP, xy((mx0 - 23, -7)))]
    mag_spin = [(0, f"{reload_tilt - 16:.1f}"), (drop, f"{reload_tilt - 16:.1f}"), (drop + fall, "-84", LINEAR), (LOOP, "-84")]
    debris.append(
        f'<g opacity="0">{fade(flash(drop, 0.01, 7.5, fall=0.25))}<g>{animate("translate", mag_move)}<g>{animate("rotate", mag_spin)}'
        '<rect x="-6" y="-19" width="12" height="38" rx="2" fill="#2B2D33" stroke="#4A4D55" stroke-width="1"/>'
        '<rect x="-7" y="13" width="14" height="5" rx="1.5" fill="#BFC5CF"/></g></g></g>'
    )

    sx, sy = add(SMOKE_POSE[0], rot(MUZZLE, SMOKE_POSE[1]))
    for i, (dx, r) in enumerate(((0, 5), (-4, 7), (3, 8), (-2, 10), (2, 11), (-3, 12))):
        start = last["t"] + 0.36 + i * 0.1
        debris.append(
            f'<g transform="translate({sx + dx:.1f} {sy:.1f})"><g opacity="0">'
            f'{fade([(0, "0"), (start, "0"), (start + 0.1, ".45"), (start + 1.0, "0"), (LOOP, "0")])}'
            f'{animate("translate", [(0, "0 0"), (start, "0 0"), (start + 1.0, f"{-6 + i * 4} -48"), (LOOP, f"{-6 + i * 4} -48")])}'
            f'<circle r="{r}" fill="#C9CDD4"/></g></g>'
        )

    # ---- the laptop: flipped away up and to the right, falls back into place at the end
    lift = [(0, "0 0"), (1.12, "0 0"), (1.28, "0 -12"), (FLIP, "0 -12")]
    laptop_x = [(0, "0 0"), (FLIP, "0 0"), (FLIP + 0.6, "560 0", LINEAR), (LAPTOP_DROP - 0.01, "560 0"), (LAPTOP_DROP, "0 0"), (LOOP, "0 0")]
    laptop_y = lift + [(FLIP + 0.3, "0 -250", EASE_OUT), (FLIP + 0.6, "0 -60", EASE_IN), (FLIP + 0.61, "0 -560"),
                       (LAPTOP_DROP, "0 -560"), (LAPTOP_BACK, "0 0", EASE_IN), (LAPTOP_BACK + 0.09, "0 -12", EASE_OUT),
                       (LAPTOP_BACK + 0.18, "0 0", EASE_IN), (LOOP, "0 0")]
    laptop_spin = [(0, "0 0 -70"), (1.12, "0 0 -70"), (1.28, "-8 0 -70"), (FLIP, "-8 0 -70"), (FLIP + 0.6, "560 0 -70", LINEAR),
                   (LAPTOP_DROP - 0.01, "560 0 -70"), (LAPTOP_DROP, "-24 0 -70"), (LAPTOP_BACK, "0 0 -70"), (LOOP, "0 0 -70")]
    laptop_seen = [(0, "1"), (FLIP + 0.6, "1"), (FLIP + 0.61, "0"), (LAPTOP_DROP, "0"), (LAPTOP_DROP + 0.01, "1"), (LOOP, "1")]
    dust = "".join(
        f'<g transform="translate({s * 134} -4)"><g opacity="0">'
        f'{fade([(0, "0"), (LAPTOP_BACK, "0"), (LAPTOP_BACK + 0.03, ".45"), (LAPTOP_BACK + 0.45, "0"), (LOOP, "0")])}'
        f'{animate("translate", [(0, "0 0"), (LAPTOP_BACK, "0 0"), (LAPTOP_BACK + 0.45, f"{s * 26} -10"), (LOOP, f"{s * 26} -10")])}'
        f'<circle r="7" fill="#C9CDD4"/><circle cx="{s * 8}" cy="-3" r="5" fill="#C9CDD4"/></g></g>'
        for s in (-1, 1)
    )
    laptop = f"""
    <g>{fade(laptop_seen)}<g>{animate("translate", laptop_x)}<g>{animate("translate", laptop_y)}<g>{animate("rotate", laptop_spin)}
      <rect x="-124" y="-140" width="248" height="140" rx="15" fill="url(#lid)"/>
      <rect x="-123.5" y="-139.5" width="247" height="139" rx="14.5" fill="none" stroke="#FFFFFF" stroke-opacity=".13"/>
      <rect x="-104" y="-139.5" width="208" height="1.2" fill="#FFFFFF" opacity=".28"/>
      <rect x="-140" y="-9" width="280" height="10" rx="4" fill="url(#base)"/>
      <rect x="-140" y="-9" width="280" height="1.2" rx=".6" fill="#FFFFFF" opacity=".3"/>
      <rect x="-22" y="-9" width="44" height="4" rx="2" fill="#0B0C0F" opacity=".6"/>
      <circle class="breathe" cx="0" cy="-70" r="34" fill="#FFC75A" opacity=".13" filter="url(#catGlow)"/>
      {sparkle(0, -70, 19, "#FFD27A")}
    </g></g></g></g>
    {dust}"""

    # ---- combat aura behind the cat once the helmet is on
    aura = [(0, "0"), (HELMET_ON - 0.1, "0"), (HELMET_ON + 0.05, ".95"), (DRAWN + 0.4, ".4"), (holster + 0.2, ".4"), (HELMET_OFF + 0.2, "0"), (LOOP, "0")]
    tail = "M66 -22C150 -26 182 -96 152 -132C138 -150 114 -144 120 -124"
    return f"""
  <g transform="translate({x} {y})">
    <g opacity="0">{fade(aura)}<ellipse cx="0" cy="-160" rx="260" ry="220" fill="url(#aura)"/></g>
    <g>
      <animateTransform attributeName="transform" type="rotate" dur="2.5s" repeatCount="indefinite"
        values="-7 66 -22;10 66 -22;-7 66 -22" keyTimes="0;.5;1" calcMode="spline" keySplines="{EASE};{EASE}"/>
      <path d="{tail}" fill="none" stroke="{rim}" stroke-opacity=".75" stroke-width="23" stroke-linecap="round"/>
      <path d="{tail}" fill="none" stroke="{ink}" stroke-width="19" stroke-linecap="round"/>
    </g>
    {gear}
    {arms}
    {head}
    {notes}
    {pistol}
    {"".join(debris)}
    {laptop}
    {paws}
  </g>"""


def cat_defs() -> str:
    return f"""
  <radialGradient id="catEye" cx=".45" cy=".4" r=".6">
    <stop offset="0" stop-color="#FFF4C4"/><stop offset=".55" stop-color="#FFC75A"/><stop offset="1" stop-color="#F08C24"/>
  </radialGradient>
  <radialGradient id="screenLight" cx=".5" cy=".85" r=".6">
    <stop offset="0" stop-color="#8FD8FF" stop-opacity=".32"/><stop offset="1" stop-color="#8FD8FF" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="aura" cx=".5" cy=".5" r=".5">
    <stop offset="0" stop-color="#FF6A3D" stop-opacity=".5"/><stop offset=".5" stop-color="#FF4A2E" stop-opacity=".16"/>
    <stop offset="1" stop-color="#FF4A2E" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="lid" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#1E2026"/><stop offset="1" stop-color="#0D0E12"/>
  </linearGradient>
  <linearGradient id="base" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#3A3D46"/><stop offset="1" stop-color="#16171C"/>
  </linearGradient>
  <linearGradient id="deagleSteel" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#F5F7FA"/><stop offset=".3" stop-color="#D5D9E0"/><stop offset=".52" stop-color="#8A919D"/>
    <stop offset=".72" stop-color="#C3C8D1"/><stop offset="1" stop-color="#7C838F"/>
  </linearGradient>
  <linearGradient id="lens" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#140B26"/><stop offset=".55" stop-color="#3A1D5C"/><stop offset="1" stop-color="#FF7A45"/>
  </linearGradient>
  <clipPath id="lensClip"><rect x="-73" y="-229" width="62" height="48" rx="15"/><rect x="11" y="-229" width="62" height="48" rx="15"/></clipPath>
  <clipPath id="vestClip"><path d="{VEST}"/></clipPath>
  <clipPath id="helmetClip"><path d="{HELMET}"/></clipPath>
  <linearGradient id="glint" x1="0" x2="1" y1="0" y2="0">
    <stop offset="0" stop-color="#FFF" stop-opacity="0"/><stop offset=".35" stop-color="#FFF" stop-opacity=".55"/>
    <stop offset=".5" stop-color="#FFF" stop-opacity=".95"/><stop offset=".65" stop-color="#FFF" stop-opacity=".55"/>
    <stop offset="1" stop-color="#FFF" stop-opacity="0"/>
  </linearGradient>
  <clipPath id="catHead"><ellipse cx="0" cy="-192" rx="100" ry="80"/></clipPath>
  <filter id="catGlow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="8"/></filter>"""


def build_hero() -> str:
    width, height, horizon = 1280, 560, HORIZON
    cat_x = CAT_X
    sans = Face("Geist[wght].ttf", 600)
    serif = Face("InstrumentSerif-Italic.ttf")
    mono = Face("GeistMono[wght].ttf", 450)
    motto_size = 62
    while serif.width(HERO["motto"], motto_size, -0.005) > cat_x - 124 - 80 - 36:  # stay clear of the laptop
        motto_size -= 1

    rng = random.Random(7)
    stars = []
    for i in range(46):
        sx, sy = rng.uniform(40, width - 40), rng.uniform(30, horizon - 40)
        if 60 < sx < 1060 and 150 < sy < 410:  # keep the type area clean
            continue
        if 860 < sx < 1250 and 100 < sy < horizon:  # and the cat
            continue
        r = rng.uniform(0.5, 1.3)
        cls = ' class="twinkle"' if i % 4 == 0 else ""
        delay = f' style="animation-delay:{rng.uniform(0, 4):.1f}s"' if cls else ""
        stars.append(f'<circle{cls}{delay} cx="{sx:.0f}" cy="{sy:.0f}" r="{r:.1f}" fill="#FFF" opacity="{rng.uniform(.12, .4):.2f}"/>')

    ticks = "".join(
        f'<rect x="{x}" y="{horizon + 10}" width="1" height="{8 if x % 320 == 0 else 4}" fill="#FFF" opacity=".14"/>'
        for x in range(80, width - 79, 40)
    )

    name = sans.path(HERO["name"], 74, 262, 120, tracking=-0.045)
    motto = serif.path(HERO["motto"], 80, 340, motto_size, tracking=-0.005)
    items = toolbelt_layout()
    fight = shot_plan(items)
    shots = fight["shots"]
    toolbelt = build_toolbelt(items)
    tool_names = [item["name"] for item in items]
    status = mono.path(HERO["status"], 104, 86, 16, tracking=0.14)
    place = mono.path(HERO["place"], 1200, 86, 16, tracking=0.14, anchor="end")
    foot_left = mono.path(HERO["foot_left"], 80, 510, 15, tracking=0.16)
    foot_right = mono.path(HERO["foot_right"], 1200, 510, 15, tracking=0.16, anchor="end")

    label = f'{HERO["name"]}. {HERO["motto"]} Uses {", ".join(tool_names)}. {HERO["status"].capitalize()}.'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(label)}">
<title>{html.escape(label)}</title>
<style>{MOTION_CSS}</style>
<defs>{horizon_defs(width, peak=cat_x / width)}{cat_defs()}
  <linearGradient id="gemini" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#4796E3"/><stop offset=".55" stop-color="#9177C7"/><stop offset="1" stop-color="#CA6673"/>
  </linearGradient>
  <filter id="iconGlow" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="4"/></filter>
  <clipPath id="frame"><rect width="{width}" height="{height}" rx="22"/></clipPath>
  <linearGradient id="ink" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#B9BDC6"/>
  </linearGradient>
  <linearGradient id="warm" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#FFE2B3"/><stop offset=".6" stop-color="#FFB07A"/><stop offset="1" stop-color="#FF7A4D"/>
  </linearGradient>
  <linearGradient id="ground" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#FF6A3D" stop-opacity=".10"/><stop offset="1" stop-color="#FF6A3D" stop-opacity="0"/>
  </linearGradient>
  <filter id="grain" x="0" y="0" width="100%" height="100%">
    <feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" stitchTiles="stitch"/>
    <feColorMatrix type="saturate" values="0"/>
  </filter>
</defs>
<g clip-path="url(#frame)">
  <rect width="{width}" height="{height}" fill="#07080A"/>
  {"".join(stars)}
  {horizon_layer(width, horizon, cx=cat_x)}
  {build_cat(cat_x, horizon, fight)}
  <rect x="0" y="{horizon + 1}" width="{width}" height="{height - horizon}" fill="#060607" opacity=".7"/>
  <rect x="0" y="{horizon + 1}" width="{width}" height="{height - horizon}" fill="url(#ground)"/>
  {ticks}
  <circle class="pulse" cx="87" cy="80" r="4.5" fill="#3DDC84"/>
  <circle cx="87" cy="80" r="9" fill="#3DDC84" opacity=".14"/>
  <path d="{status}" fill="#9AA0A8"/>
  <path d="{place}" fill="#6B7078"/>
  <path d="{name}" fill="url(#ink)"/>
  <path d="{motto}" fill="url(#warm)"/>
  {toolbelt}
  {build_gunfx(shots)}
  <path d="{foot_left}" fill="#5C6169"/>
  <path d="{foot_right}" fill="#5C6169"/>
  {build_hud(mono, fight)}
  <rect width="{width}" height="{height}" filter="url(#grain)" opacity=".045"/>
</g>
<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="21.5" fill="none" stroke="#FFFFFF" stroke-opacity=".08"/>
</svg>
"""


def build_footer() -> str:
    width, height = 1280, 80
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="A glowing horizon line">
<style>{MOTION_CSS}</style>
<defs>{horizon_defs(width)}
  <clipPath id="frame"><rect width="{width}" height="{height}"/></clipPath>
</defs>
<g clip-path="url(#frame)">
  <g class="breathe"><ellipse cx="{width / 2}" cy="{height / 2}" rx="{width * 0.3:.0f}" ry="22" fill="url(#sun)"/></g>
  {horizon_layer(width, height / 2, glow=False)}
</g>
</svg>
"""


# ------------------------------------------------------------ HTML cards --

CARD_W, CARD_H = 520, 424


def font_faces() -> str:
    faces = [
        ("Geist", "Geist[wght].ttf", "100 900", "normal"),
        ("Geist Mono", "GeistMono[wght].ttf", "100 900", "normal"),
        ("Instrument Serif", "InstrumentSerif-Italic.ttf", "400", "italic"),
    ]
    return "\n".join(
        f'@font-face {{ font-family: "{family}"; src: url("{(FONTS / file).as_uri()}"); '
        f"font-weight: {weight}; font-style: {style}; }}"
        for family, file, weight, style in faces
    )


BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0 }
html, body { background: transparent; width: VAR_Wpx; height: VAR_Hpx; overflow: hidden }
body { font-family: "Geist", sans-serif; color: #F2F3F5; -webkit-font-smoothing: antialiased }
.panel { position: relative; width: VAR_Wpx; height: VAR_Hpx; border-radius: 20px; overflow: hidden;
  background: radial-gradient(120% 70% at 50% 0%, #121318 0%, #0A0B0E 60%); }
.panel::after { content: ""; position: absolute; inset: 0; border-radius: 20px; pointer-events: none;
  box-shadow: inset 0 0 0 1px rgba(255,255,255,.08); }
.mono { font-family: "Geist Mono", monospace; text-transform: uppercase; letter-spacing: .14em }
.grain { position: absolute; inset: 0; opacity: .05; pointer-events: none; mix-blend-mode: overlay;
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/></filter><rect width='160' height='160' filter='url(%23n)'/></svg>"); }
"""

CARD_CSS = """
.visual { position: absolute; left: 0; right: 0; top: 0; height: 200px; overflow: hidden;
  -webkit-mask-image: linear-gradient(to bottom, #000 64%, transparent 100%); }
.halo { position: absolute; left: 50%; top: 130px; width: 520px; height: 260px; transform: translateX(-50%);
  background: radial-gradient(closest-side, color-mix(in srgb, var(--accent) 34%, transparent), transparent); }
.line { position: absolute; left: 0; right: 0; top: 200px; height: 1px;
  background: linear-gradient(90deg, transparent, var(--accent) 30%, #fff 50%, var(--accent) 70%, transparent); opacity: .85 }
.line::after { content: ""; position: absolute; left: 10%; right: 10%; top: -4px; height: 9px; filter: blur(6px);
  background: linear-gradient(90deg, transparent, var(--accent), transparent); opacity: .7 }
.body { position: absolute; left: 30px; right: 30px; top: 222px }
.top { display: flex; justify-content: space-between; align-items: center; font-size: 12px; color: #6F747D }
.top b { color: var(--accent); font-weight: 500; margin-right: 12px }
.arrow { width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center; font-size: 15px;
  letter-spacing: 0; color: #C9CDD4; box-shadow: inset 0 0 0 1px rgba(255,255,255,.14) }
h1 { margin-top: 12px; font-size: 32px; font-weight: 600; letter-spacing: -.03em; line-height: 1.1 }
p { margin-top: 9px; font-size: 16.5px; line-height: 1.42; color: #9A9FA8; letter-spacing: -.005em }
.stat { position: absolute; left: 30px; right: 30px; bottom: 24px; font-size: 12px; color: var(--accent);
  letter-spacing: .12em; font-weight: 500 }
.window { position: absolute; left: 46px; top: 30px; width: 560px; border-radius: 12px; overflow: hidden;
  background: #15171C; box-shadow: 0 0 0 1px rgba(255,255,255,.12), 0 30px 60px rgba(0,0,0,.55);
  transform: perspective(1400px) rotateX(10deg) rotateY(-12deg) rotateZ(1.5deg); transform-origin: left top }
.bar { height: 24px; display: flex; gap: 6px; align-items: center; padding-left: 12px; background: #1B1D23 }
.bar i { width: 8px; height: 8px; border-radius: 50%; background: #3A3D45 }
.window img { display: block; width: 100% }
.thumbs { position: absolute; left: 34px; top: 26px; display: flex; gap: 14px }
.thumbs img { width: 104px; height: 185px; object-fit: cover; border-radius: 10px;
  box-shadow: 0 0 0 1px rgba(255,255,255,.14), 0 18px 40px rgba(0,0,0,.6) }
.thumbs img:nth-child(odd) { transform: translateY(14px) rotate(-2.5deg) }
.thumbs img:nth-child(even) { transform: rotate(2.5deg) }
.code { position: absolute; left: 34px; top: 22px; width: 486px; border-radius: 12px; overflow: hidden;
  background: #101216; box-shadow: 0 0 0 1px rgba(255,255,255,.1), 0 24px 50px rgba(0,0,0,.5) }
.code pre { font-family: "Geist Mono", monospace; font-size: 12.5px; line-height: 1.6; padding: 12px 18px 8px; color: #C9CDD4 }
.k { color: #B794FF } .v { color: #7DD3FC } .s { color: #86EFAC } .c { color: #5C6169 } .f { color: #FDE68A }
.segments { display: grid; grid-template-columns: repeat(VAR_TOTAL, 1fr); gap: 4px; padding: 4px 18px 18px }
.segments i { height: 8px; border-radius: 2px; background: #22252C }
.segments i.on { background: var(--accent); box-shadow: 0 0 10px var(--accent) }
"""


def card_visual(card: dict) -> str:
    kind, data = card["visual"]
    if kind == "screenshot":
        return (
            '<div class="window"><div class="bar"><i></i><i></i><i></i></div>'
            f'<img src="{(MEDIA / data).as_uri()}"></div>'
        )
    if kind == "thumbs":
        return '<div class="thumbs">' + "".join(f'<img src="{(MEDIA / f).as_uri()}">' for f in data) + "</div>"
    if kind == "progress":
        done, total = data["done"], data["total"]
        items = ", ".join(f"<span class=s>'{html.escape(x)}'</span>" for x in done)
        code = (
            "<span class=k>&lt;?php</span>\n"
            f"<span class=v>$journey</span> = [{items}];\n"
            f"<span class=f>echo</span> count(<span class=v>$journey</span>) . "
            f"<span class=s>' / {total} lessons'</span>;\n"
            f"<span class=c>// → {len(done)} / {total} lessons</span>"
        )
        segments = "".join(f'<i class="{"on" if i < len(done) else ""}"></i>' for i in range(total))
        return (
            f'<div class="code"><div class="bar"><i></i><i></i><i></i></div><pre>{code}</pre>'
            f'<div class="segments">{segments}</div></div>'
        )
    raise ValueError(kind)


def page(width: int, height: int, css: str, body: str) -> str:
    css = (BASE_CSS + css).replace("VAR_W", str(width)).replace("VAR_H", str(height))
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{font_faces()}{css}</style></head><body>{body}</body></html>"


def card_html(card: dict) -> str:
    total = card["visual"][1]["total"] if card["visual"][0] == "progress" else 1
    body = f"""
<div class="panel" style="--accent:{card['accent']}">
  <div class="halo"></div>
  <div class="visual">{card_visual(card)}</div>
  <div class="line"></div>
  <div class="body">
    <div class="top mono"><span><b>{card['index']}</b>{html.escape(card['tags'])}</span><span class="arrow">↗</span></div>
    <h1>{html.escape(card['title'])}</h1>
    <p>{html.escape(card['desc'])}</p>
  </div>
  <div class="stat mono">{html.escape(card['stat'])}</div>
  <div class="grain"></div>
</div>"""
    return page(CARD_W, CARD_H, CARD_CSS.replace("VAR_TOTAL", str(total)), body)


LOADOUT_CSS = """
.panel { padding: 34px 40px }
.head { display: flex; justify-content: space-between; font-size: 12px; color: #6F747D }
.head b { color: #FFB07A; font-weight: 500 }
.rows { margin-top: 18px }
.row { display: grid; grid-template-columns: 160px 1fr; align-items: center; height: 47px;
  border-top: 1px solid rgba(255,255,255,.07) }
.row .mono { font-size: 12.5px; color: #6F747D }
.row .val { font-size: 18px; color: #E4E6EA; letter-spacing: -.01em }
.row .val b { color: #FFB07A; font-weight: 400; margin: 0 4px }
.dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: #3DDC84;
  box-shadow: 0 0 0 4px rgba(61,220,132,.15); margin-right: 12px; vertical-align: 2px }
.glow { position: absolute; right: -120px; top: -160px; width: 520px; height: 360px;
  background: radial-gradient(closest-side, rgba(255,106,61,.16), transparent) }
"""


def loadout_html() -> str:
    rows = "".join(
        f'<div class="row"><span class="mono">{key}</span><span class="val">{value}</span></div>' for key, value in LOADOUT
    )
    body = f"""
<div class="panel">
  <div class="glow"></div>
  <div class="head mono"><span><b>//</b>&nbsp; LOADOUT</span><span>IVAN LEE DORILLO · V2026.12</span></div>
  <div class="rows">{rows}</div>
  <div class="grain"></div>
</div>"""
    height = 34 + 16 + 18 + 47 * len(LOADOUT) + 34
    return page(1040, height, LOADOUT_CSS, body), height


# ---------------------------------------------------------------- render --


def find_browser() -> str:
    candidates = [
        os.environ.get("CHROME_PATH", ""),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome") or "",
        shutil.which("chromium") or "",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    raise SystemExit("Chrome or Edge not found. Set CHROME_PATH to the browser executable.")


def screenshot(browser: str, html_text: str, width: int, height: int, out: Path) -> None:
    """Render html_text at 2x and save it as a WebP with a transparent background."""
    with tempfile.TemporaryDirectory() as tmp:
        page_path = Path(tmp) / "page.html"
        png_path = Path(tmp) / "shot.png"
        page_path.write_text(html_text, encoding="utf-8")
        subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--allow-file-access-from-files",
                "--force-device-scale-factor=2",
                "--default-background-color=00000000",
                "--virtual-time-budget=4000",
                f"--user-data-dir={Path(tmp) / 'profile'}",
                f"--window-size={width},{height + 60}",
                f"--screenshot={png_path}",
                page_path.as_uri(),
            ],
            check=True,
            capture_output=True,
        )
        with Image.open(png_path) as shot:
            shot.crop((0, 0, width * 2, height * 2)).save(out, "WEBP", quality=90, method=6)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "hero.svg").write_text(build_hero(), encoding="utf-8")
    (OUT / "footer.svg").write_text(build_footer(), encoding="utf-8")

    browser = find_browser()
    for card in CARDS:
        screenshot(browser, card_html(card), CARD_W, CARD_H, OUT / f"card-{card['slug']}.webp")
    loadout, height = loadout_html()
    screenshot(browser, loadout, 1040, height, OUT / "loadout.webp")

    for path in sorted(OUT.iterdir()):
        print(f"{path.relative_to(ROOT)}  {path.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
