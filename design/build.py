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

CAT_X, HORIZON = 1060, 432
ROW_LEFT, ROW_TOP, ICON_SIZE, ICON_STEP, GROUP_GAP = 80, 371, 34, 52, 22
GUN_PIVOT = (-100, -152)  # cat-local point where the paw grips the pistol
MUZZLE = (-92, -10)  # gun-local tip of the barrel (after the 1.25x scale); it points along -x
DRAW, FIRST_SHOT, SHOT_GAP, RESPAWN, RESPAWN_GAP = 1.55, 2.4, 0.27, 7.7, 0.06


def animate(kind: str, frames: list[tuple[float, str]], ease: bool = True, transform: bool = True) -> str:
    """One SMIL animation on the shared LOOP timeline. frames: (seconds, value), from 0 to LOOP."""
    assert frames[0][0] == 0 and frames[-1][0] == LOOP, frames
    assert all(a[0] < b[0] for a, b in zip(frames, frames[1:])), frames
    times = ";".join(f"{t / LOOP:.4f}" for t, _ in frames)
    values = ";".join(v for _, v in frames)
    mode = f'calcMode="spline" keySplines="{";".join([EASE] * (len(frames) - 1))}"' if ease else 'calcMode="linear"'
    target = f'attributeName="transform" type="{kind}"' if transform else f'attributeName="{kind}"'
    return f'<animate{"Transform" if transform else ""} {target} dur="{LOOP}s" repeatCount="indefinite" keyTimes="{times}" values="{values}" {mode}/>'


def flash(start: float, rise: float, end: float, peak: str = "1") -> list[tuple[float, str]]:
    """Opacity frames: hidden, visible from `start` (+rise), hidden again after `end`."""
    return [(0, "0"), (start, "0"), (start + rise, peak), (end, peak), (end + rise, "0"), (LOOP, "0")]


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


def shot_plan(items: list[dict]) -> list[dict]:
    """Shoot the nearest logo first so every shot has a clear line; respawn left to right."""
    px, py = CAT_X + GUN_PIVOT[0], HORIZON + GUN_PIVOT[1]
    shots = []
    for k, item in enumerate(reversed(items)):
        t = FIRST_SHOT + k * SHOT_GAP
        angle = math.degrees(math.atan2(item["cy"] - py, item["cx"] - px)) - 180
        a = math.radians(angle)
        mx, my = MUZZLE
        muzzle = (px + mx * math.cos(a) - my * math.sin(a), py + mx * math.sin(a) + my * math.cos(a))
        item["hit"] = t + 0.06
        shots.append({"t": t, "angle": angle, "muzzle": muzzle, "item": item})
    for i, item in enumerate(items):
        item["respawn"] = RESPAWN + i * RESPAWN_GAP
    return shots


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
            f'{animate("opacity", opacity, ease=False, transform=False)}{animate("scale", size)}'
            f'<path d="{item["d"]}" transform="translate({-ICON_SIZE / 2} {-ICON_SIZE / 2}) scale({scale})" fill="{item["color"]}"/>'
            "</g></g>"
        )
    return "\n  ".join(out)


def build_gunfx(shots: list[dict]) -> str:
    """Drawn above the logos: crosshair, tracers, impact sparks and barrel smoke (absolute coordinates)."""
    out = []
    for shot in shots:
        t, (mx, my), item = shot["t"], shot["muzzle"], shot["item"]
        tx, ty = item["cx"], item["cy"]
        length = math.hypot(tx - mx, ty - my)
        line = f'x1="{mx:.1f}" y1="{my:.1f}" x2="{tx:.1f}" y2="{ty:.1f}"'
        out.append(
            f'<g opacity="0">{animate("opacity", flash(t, 0.015, t + 0.08), ease=False, transform=False)}'
            f'<line {line} stroke="#FF8A4C" stroke-width="7" stroke-linecap="round" opacity=".55" filter="url(#iconGlow)"/>'
            f'<line {line} stroke="#FFE7B8" stroke-width="2.6" stroke-linecap="round" stroke-dasharray="{length:.0f} {length:.0f}">'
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
            f'{animate("opacity", [(0, "0"), (h, "0"), (h + 0.02, "1"), (h + 0.3, "0"), (LOOP, "0")], ease=False, transform=False)}'
            f'{animate("scale", [(0, ".4"), (h, ".4"), (h + 0.3, "1.5"), (LOOP, "1.5")])}'
            f'<g>{animate("opacity", [(0, "1"), (h + 0.05, "1"), (h + 0.11, "0"), (LOOP, "0")], ease=False, transform=False)}'
            f'<circle r="10" fill="#FFF3DC"/></g>'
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
        f'{animate("opacity", flash(first["t"] - 0.35, 0.15, last["t"] + 0.12), ease=False, transform=False)}'
        f'<g>{animate("scale", size)}'
        f'<circle r="21" fill="none" stroke="#FF5A4E" stroke-width="2"/>'
        f'<g stroke="#FF5A4E" stroke-width="2" stroke-linecap="round">{ticks}</g>'
        f'<circle r="2.6" fill="#FF5A4E"/></g></g></g>'
    )

    sx, sy = last["muzzle"]
    t = last["t"] + 0.1
    for i, (dx, r) in enumerate(((0, 5), (-6, 7), (3, 9))):
        start = t + i * 0.12
        out.append(
            f'<g transform="translate({sx + dx:.1f} {sy:.1f})"><g opacity="0">'
            f'{animate("opacity", [(0, "0"), (start, "0"), (start + 0.1, ".5"), (start + 0.9, "0"), (LOOP, "0")], ease=False, transform=False)}'
            f'{animate("translate", [(0, "0 0"), (start, "0 0"), (start + 0.9, f"{-4 - i * 3} -34"), (LOOP, f"{-4 - i * 3} -34")])}'
            f'<circle r="{r}" fill="#C9CDD4"/></g></g>'
        )
    return "\n  ".join(out)


def build_cat(x: float, y: float, mono: Face, shots: list[dict]) -> str:
    """A black chibi cat in sunglasses with a laptop on the horizon at (x, y).

    Local coordinates: (0, 0) is the middle of the laptop's bottom edge, negative
    y is up. One LOOP: vibe, draw the pistol, shoot every logo (the lid keeps
    score), twirl and holster, peek over the shades with a wink, vibe again.
    Outlines get an amber rim light by drawing each shape slightly wider in
    amber underneath the black.
    """
    ink, rim = "#0B0C0F", "#FFB27A"
    ears = ["-92,-222 -70,-318 -20,-262", "92,-222 70,-318 20,-262"]
    cheeks = ["-94,-196 -116,-166 -84,-150", "94,-196 116,-166 84,-150"]
    first, last = shots[0], shots[-1]

    def silhouette(color: str, grow: float) -> str:
        shapes = [f'<ellipse cx="0" cy="-192" rx="{100 + grow}" ry="{80 + grow}" fill="{color}"/>']
        for points in ears + cheeks:
            shapes.append(
                f'<polygon points="{points}" fill="{color}" stroke="{color}" '
                f'stroke-width="{10 + grow * 2}" stroke-linejoin="round"/>'
            )
        return "".join(shapes)

    def eye(ex: float, wink: bool) -> str:
        blink = [(0, "1 1"), (6.95, "1 1"), (7.05, "1 .08"), (7.17, "1 1")]
        if wink:
            blink += [(7.4, "1 1"), (7.53, "1 .08"), (7.75, "1 .08"), (7.89, "1 1")]
        blink += [(LOOP, "1 1")]
        look = [(0, "0 0"), (6.6, "0 0"), (6.95, "2 -6"), (7.9, "2 -6"), (8.25, "0 0"), (LOOP, "0 0")]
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
    glint_x = [(0, "-120 0"), (0.6, "-120 0"), (1.3, "120 0"), (5, "-120 0"), (8.9, "-120 0"), (9.6, "120 0"), (LOOP, "120 0")]
    glint_o = [(0, "0"), (0.58, "0"), (0.66, ".7"), (1.24, ".7"), (1.32, "0"), (8.88, "0"), (8.96, ".7"), (9.54, ".7"), (9.62, "0"), (LOOP, "0")]
    slide = [(0, "0 0"), (6.5, "0 0"), (6.9, "0 30"), (7.9, "0 30"), (8.3, "0 0"), (LOOP, "0 0")]
    shades = f"""
      <g>{animate("translate", slide)}
        <g stroke="#08080A" stroke-width="5">{"".join(f'<rect x="{lx}" y="{ly}" width="62" height="48" rx="15" fill="url(#lens)"/>' for lx, ly in lens)}</g>
        <g clip-path="url(#lensClip)"><rect x="-20" y="-245" width="26" height="80" fill="url(#glint)" transform="skewX(-24)">
          {animate("translate", glint_x, ease=False)}{animate("opacity", glint_o, ease=False, transform=False)}</rect></g>
        {"".join(f'<path d="M{lx + 11} {ly + 11}q8 -4 18 -3" fill="none" stroke="#FFF" stroke-opacity=".55" stroke-width="3" stroke-linecap="round"/>' for lx, ly in lens)}
        <rect x="-81" y="-236" width="162" height="10" rx="5" fill="#141418"/>
        <rect x="-75" y="-236" width="150" height="1.5" rx=".75" fill="#FFF" opacity=".3"/>
        <rect x="-12" y="-220" width="24" height="5" rx="2.5" fill="#141418"/>
      </g>"""

    bob = [(0, "0 0"), (0.3, "0 8"), (0.6, "0 0"), (0.9, "0 8"), (1.2, "0 0")]
    for shot in shots:
        bob += [(shot["t"], "0 0"), (shot["t"] + 0.04, "0 2"), (shot["t"] + 0.14, "0 0")]
    bob += [(8.6, "0 0"), (8.9, "0 8"), (9.2, "0 0"), (9.5, "0 8"), (9.8, "0 0"), (LOOP, "0 0")]
    tilt = [(0, "0 0 -190"), (1.5, "0 0 -190"), (1.9, "-5 0 -190"), (6.3, "-5 0 -190"), (6.7, "-9 0 -190"),
            (7.9, "-9 0 -190"), (8.3, "0 0 -190"), (8.9, "0 0 -190"), (9.2, "7 0 -190"), (9.6, "7 0 -190"), (LOOP, "0 0 -190")]

    def paw(px: float, toes: bool = True) -> str:
        lines = "".join(f'<line x1="{px + dx}" y1="-136" x2="{px + dx}" y2="-130"/>' for dx in (-8, 8)) if toes else ""
        return (
            f'<ellipse cx="{px}" cy="-140" rx="26.2" ry="17.2" fill="{rim}" opacity=".8"/>'
            f'<ellipse cx="{px}" cy="-140" rx="24" ry="15" fill="{ink}"/>'
            f'<g stroke="#2C2F37" stroke-width="2.2" stroke-linecap="round">{lines}</g>'
        )

    holster = last["t"] + 0.77  # after the twirl
    # the left paw lifts off the lid as the pistol comes up, and returns after the holster
    left_paw_o = [(0, "1"), (DRAW - 0.05, "1"), (DRAW + 0.1, "0"), (holster + 0.35, "0"), (holster + 0.5, "1"), (LOOP, "1")]
    left_paw_m = [(0, "0 0"), (DRAW - 0.05, "0 0"), (DRAW + 0.1, "-40 -14"), (holster + 0.35, "-40 -14"), (holster + 0.5, "0 0"), (LOOP, "0 0")]

    aim = [(0, f'{first["angle"]:.2f}')]
    for prev, shot in zip(shots, shots[1:]):
        aim += [(prev["t"] + 0.1, f'{prev["angle"]:.2f}'), (shot["t"] - 0.05, f'{shot["angle"]:.2f}')]
    aim += [(last["t"] + 0.25, f'{last["angle"]:.2f}'), (last["t"] + 0.75, f'{last["angle"] - 360:.2f}'), (LOOP, f'{last["angle"] - 360:.2f}')]
    recoil = [(0, "0 0")]
    flare = [(0, "0")]
    for shot in shots:
        t = shot["t"]
        recoil += [(t, "0 0"), (t + 0.03, "8 -2"), (t + 0.15, "0 0")]
        flare += [(t, "0"), (t + 0.015, "1"), (t + 0.07, "0")]
    recoil += [(LOOP, "0 0")]
    flare += [(LOOP, "0")]
    draw = [(0, "26 40"), (DRAW, "26 40"), (DRAW + 0.4, "0 0"), (holster, "0 0"), (holster + 0.4, "26 40"), (LOOP, "26 40")]
    shown = [(0, "0"), (DRAW, "0"), (DRAW + 0.15, "1"), (holster + 0.25, "1"), (holster + 0.4, "0"), (LOOP, "0")]
    star = " ".join(
        f"{(13 if i % 2 == 0 else 5) * math.cos(math.radians(i * 22.5)):.1f},{(13 if i % 2 == 0 else 5) * math.sin(math.radians(i * 22.5)):.1f}"
        for i in range(16)
    )
    mx, my = MUZZLE
    pistol = f"""
    <g transform="translate({GUN_PIVOT[0]} {GUN_PIVOT[1]})"><g>{animate("translate", draw)}
      <g opacity="0">{animate("opacity", shown, ease=False, transform=False)}<g>{animate("rotate", aim)}
        <g>{animate("translate", recoil)}<g transform="scale(1.25)">
          <path d="M-14 -1L2 -1L9 27Q10 32 5 33L-5 34Q-10 34 -10 30Z" fill="#17181D" stroke="{rim}" stroke-opacity=".45" stroke-width="1"/>
          <path d="M-30 4Q-30 15 -19 15L-11 15" fill="none" stroke="#1C1E24" stroke-width="3" stroke-linecap="round"/>
          <path d="M-20 4q1 5 -2 8" fill="none" stroke="#3A3D46" stroke-width="2.4" stroke-linecap="round"/>
          <rect x="-52" y="-3" width="52" height="8" rx="2.5" fill="#1C1E24"/>
          <rect x="-72" y="-16" width="74" height="15" rx="4" fill="url(#gunMetal)" stroke="{rim}" stroke-opacity=".55" stroke-width="1"/>
          <rect x="-68" y="-16" width="66" height="1.6" rx=".8" fill="#FFF" opacity=".35"/>
          <rect x="-58" y="-9.5" width="40" height="2" rx="1" fill="{rim}" opacity=".9"/>
          <g stroke="#0B0C0F" stroke-width="1.2" opacity=".7"><line x1="-12" y1="-14" x2="-12" y2="-3"/><line x1="-8" y1="-14" x2="-8" y2="-3"/><line x1="-4" y1="-14" x2="-4" y2="-3"/></g>
          <rect x="-68" y="-19" width="4" height="3" rx="1" fill="#2B2E36"/>
          <rect x="-9" y="-19" width="6" height="3" rx="1" fill="#2B2E36"/>
          <rect x="-75" y="-12" width="4" height="8" rx="1.5" fill="#0B0C0F"/></g>
          <g transform="translate({mx - 4} {my})" opacity="0">{animate("opacity", flare, ease=False, transform=False)}
            <circle r="16" fill="#FFB46B" opacity=".5" filter="url(#catGlow)"/>
            <polygon points="{star}" fill="#FFE7B8"/>
          </g>
        </g>
        <ellipse cx="-1" cy="9" rx="15.5" ry="13.5" fill="{rim}" opacity=".8"/>
        <ellipse cx="-1" cy="9" rx="13.5" ry="11.5" fill="{ink}"/>
        <g stroke="#2C2F37" stroke-width="2" stroke-linecap="round"><line x1="-6" y1="13" x2="-6" y2="18"/><line x1="3" y1="13" x2="3" y2="18"/></g>
      </g></g>
    </g></g>"""

    hits = [shot["item"]["hit"] for shot in shots]
    score_end = holster + 0.45
    board = [f'<g opacity="0">{animate("opacity", flash(DRAW + 0.1, 0.02, hits[-1] - 0.02), ease=False, transform=False)}'
             f'<path d="{mono.path("HITS", 0, -98, 12, tracking=0.24, anchor="middle")}" fill="#8B8F98"/></g>',
             f'<g opacity="0">{animate("opacity", flash(hits[-1], 0.02, score_end), ease=False, transform=False)}'
             f'<path d="{mono.path("PERFECT", 0, -98, 12, tracking=0.24, anchor="middle")}" fill="#3DDC84"/></g>']
    for count in range(len(shots) + 1):
        start = DRAW + 0.1 if count == 0 else hits[count - 1]
        end = hits[count] - 0.02 if count < len(shots) else score_end
        color = "#3DDC84" if count == len(shots) else "#FFC75A"
        board.append(
            f'<g opacity="0">{animate("opacity", flash(start, 0.02, end), ease=False, transform=False)}'
            f'<path d="{mono.path(f"{count:02d}/{len(shots)}", 0, -56, 30, anchor="middle")}" fill="{color}"/></g>'
        )
    logo_o = [(0, "1"), (DRAW - 0.05, "1"), (DRAW + 0.12, "0"), (score_end, "0"), (score_end + 0.2, "1"), (LOOP, "1")]

    whiskers = "".join(
        f'<line x1="{s * 60}" y1="{y1}" x2="{s * 132}" y2="{y2}"/>'
        for s in (-1, 1)
        for y1, y2 in ((-180, -192), (-172, -171), (-164, -150))
    )
    tail = "M100 -18C166 -28 182 -96 152 -132C138 -150 114 -144 120 -124"
    return f"""
  <g transform="translate({x} {y})">
    <g>
      <animateTransform attributeName="transform" type="rotate" dur="2.5s" repeatCount="indefinite"
        values="-7 100 -18;10 100 -18;-7 100 -18" keyTimes="0;.5;1" calcMode="spline" keySplines="{EASE};{EASE}"/>
      <path d="{tail}" fill="none" stroke="{rim}" stroke-opacity=".75" stroke-width="23" stroke-linecap="round"/>
      <path d="{tail}" fill="none" stroke="{ink}" stroke-width="19" stroke-linecap="round"/>
    </g>
    <g>{animate("translate", bob)}<g>{animate("rotate", tilt)}
      <g opacity=".8">{silhouette(rim, 2.2)}</g>
      {silhouette(ink, 0)}
      <polygon points="-82,-238 -70,-296 -42,-262" fill="#F49AB0" opacity=".42" stroke="#F49AB0" stroke-width="5" stroke-linejoin="round"/>
      <polygon points="82,-238 70,-296 42,-262" fill="#F49AB0" opacity=".42" stroke="#F49AB0" stroke-width="5" stroke-linejoin="round"/>
      <ellipse cx="0" cy="-140" rx="120" ry="78" fill="url(#screenLight)" clip-path="url(#catHead)"/>
      {eye(-40, wink=False)}{eye(40, wink=True)}
      <ellipse cx="-68" cy="-170" rx="14" ry="7" fill="#FF7A9A" opacity=".32"/>
      <ellipse cx="68" cy="-170" rx="14" ry="7" fill="#FF7A9A" opacity=".32"/>
      <path d="M-8 -177H8L0 -168Z" fill="#F49AB0" stroke="#F49AB0" stroke-width="3" stroke-linejoin="round"/>
      <path d="M-12 -161Q-6 -154 0 -161Q6 -154 12 -161" fill="none" stroke="#D5D8DE" stroke-opacity=".75" stroke-width="2.4" stroke-linecap="round"/>
      <g stroke="#E8EAEE" stroke-opacity=".38" stroke-width="1.6" stroke-linecap="round">{whiskers}</g>
      {shades}
    </g></g>
    <rect x="-124" y="-140" width="248" height="140" rx="15" fill="url(#lid)"/>
    <rect x="-123.5" y="-139.5" width="247" height="139" rx="14.5" fill="none" stroke="#FFFFFF" stroke-opacity=".13"/>
    <rect x="-104" y="-139.5" width="208" height="1.2" fill="#FFFFFF" opacity=".28"/>
    <rect x="-140" y="-9" width="280" height="10" rx="4" fill="url(#base)"/>
    <rect x="-140" y="-9" width="280" height="1.2" rx=".6" fill="#FFFFFF" opacity=".3"/>
    <rect x="-22" y="-9" width="44" height="4" rx="2" fill="#0B0C0F" opacity=".6"/>
    <g>{animate("opacity", logo_o, ease=False, transform=False)}
      <circle class="breathe" cx="0" cy="-70" r="34" fill="#FFC75A" opacity=".13" filter="url(#catGlow)"/>
      {sparkle(0, -70, 19, "#FFD27A")}
    </g>
    {"".join(board)}
    <g>{animate("opacity", left_paw_o, ease=False, transform=False)}{animate("translate", left_paw_m)}{paw(-46)}</g>
    {paw(46)}
    {pistol}
  </g>"""


def cat_defs() -> str:
    return """
  <radialGradient id="catEye" cx=".45" cy=".4" r=".6">
    <stop offset="0" stop-color="#FFF4C4"/><stop offset=".55" stop-color="#FFC75A"/><stop offset="1" stop-color="#F08C24"/>
  </radialGradient>
  <radialGradient id="screenLight" cx=".5" cy=".85" r=".6">
    <stop offset="0" stop-color="#8FD8FF" stop-opacity=".32"/><stop offset="1" stop-color="#8FD8FF" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="lid" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#1E2026"/><stop offset="1" stop-color="#0D0E12"/>
  </linearGradient>
  <linearGradient id="base" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#3A3D46"/><stop offset="1" stop-color="#16171C"/>
  </linearGradient>
  <linearGradient id="gunMetal" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#4A4E58"/><stop offset=".5" stop-color="#2A2D34"/><stop offset="1" stop-color="#17181D"/>
  </linearGradient>
  <linearGradient id="lens" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#140B26"/><stop offset=".55" stop-color="#3A1D5C"/><stop offset="1" stop-color="#FF7A45"/>
  </linearGradient>
  <clipPath id="lensClip"><rect x="-73" y="-229" width="62" height="48" rx="15"/><rect x="11" y="-229" width="62" height="48" rx="15"/></clipPath>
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
    shots = shot_plan(items)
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
  {build_cat(cat_x, horizon, mono, shots)}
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
