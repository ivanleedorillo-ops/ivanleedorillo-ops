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
import random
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
    "motto": "My prime hasn’t started yet.",
    "role": "FULL-STACK WEB DEVELOPER  —  LARAVEL · PHP · MYSQL",
    "foot_left": "BSIT  ·  YEAR 03",
    "foot_right": "SELECTED WORK  ↓",
}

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


def build_hero() -> str:
    width, height, horizon = 1280, 560, 432
    sun_x, sun_r = 1010, 330
    sun_y = horizon + 250  # only the top 80 px of the disc rises above the horizon
    sans = Face("Geist[wght].ttf", 600)
    serif = Face("InstrumentSerif-Italic.ttf")
    mono = Face("GeistMono[wght].ttf", 450)

    rng = random.Random(7)
    stars = []
    for i in range(46):
        sx, sy = rng.uniform(40, width - 40), rng.uniform(30, horizon - 40)
        if 60 < sx < 1060 and 150 < sy < 410:  # keep the type area clean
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
    motto = serif.path(HERO["motto"], 80, 340, 62, tracking=-0.005)
    role = mono.path(HERO["role"], 80, 394, 17, tracking=0.14)
    status = mono.path(HERO["status"], 104, 86, 16, tracking=0.14)
    place = mono.path(HERO["place"], 1200, 86, 16, tracking=0.14, anchor="end")
    foot_left = mono.path(HERO["foot_left"], 80, 510, 15, tracking=0.16)
    foot_right = mono.path(HERO["foot_right"], 1200, 510, 15, tracking=0.16, anchor="end")

    label = f'{HERO["name"]}. {HERO["motto"]} {HERO["role"].title()}. {HERO["status"].capitalize()}.'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(label)}">
<title>{html.escape(label)}</title>
<style>{MOTION_CSS}</style>
<defs>{horizon_defs(width, peak=(sun_x - 40) / width)}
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
  <clipPath id="sky"><rect width="{width}" height="{horizon}"/></clipPath>
  <radialGradient id="corona" gradientUnits="userSpaceOnUse" cx="{sun_x}" cy="{sun_y}" r="{sun_r + 90}">
    <stop offset="{sun_r / (sun_r + 90) - 0.02:.3f}" stop-color="#FF7A45" stop-opacity="0"/>
    <stop offset="{sun_r / (sun_r + 90):.3f}" stop-color="#FF8A4C" stop-opacity=".42"/>
    <stop offset="{(sun_r + 26) / (sun_r + 90):.3f}" stop-color="#FF5A2E" stop-opacity=".12"/>
    <stop offset="1" stop-color="#FF5A2E" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="disc" gradientUnits="userSpaceOnUse" cx="{sun_x}" cy="{sun_y - sun_r}" r="{sun_r * 1.1:.0f}">
    <stop offset="0" stop-color="#1A1412"/><stop offset="1" stop-color="#08090B"/>
  </radialGradient>
  <linearGradient id="rim" gradientUnits="userSpaceOnUse" x1="{sun_x}" y1="{sun_y - sun_r}" x2="{sun_x}" y2="{horizon}">
    <stop offset="0" stop-color="#FFE7B8"/><stop offset="1" stop-color="#FF6A3D" stop-opacity=".35"/>
  </linearGradient>
</defs>
<g clip-path="url(#frame)">
  <rect width="{width}" height="{height}" fill="#07080A"/>
  {"".join(stars)}
  <g clip-path="url(#sky)">
    <circle class="breathe" cx="{sun_x}" cy="{sun_y}" r="{sun_r + 90}" fill="url(#corona)"/>
    <circle cx="{sun_x}" cy="{sun_y}" r="{sun_r}" fill="url(#disc)"/>
    <circle cx="{sun_x}" cy="{sun_y}" r="{sun_r}" fill="none" stroke="url(#rim)" stroke-width="1.6"/>
  </g>
  {horizon_layer(width, horizon, cx=sun_x - 40)}
  <rect x="0" y="{horizon + 1}" width="{width}" height="{height - horizon}" fill="#060607" opacity=".7"/>
  <rect x="0" y="{horizon + 1}" width="{width}" height="{height - horizon}" fill="url(#ground)"/>
  {ticks}
  <circle class="pulse" cx="87" cy="80" r="4.5" fill="#3DDC84"/>
  <circle cx="87" cy="80" r="9" fill="#3DDC84" opacity=".14"/>
  <path d="{status}" fill="#9AA0A8"/>
  <path d="{place}" fill="#6B7078"/>
  <path d="{name}" fill="url(#ink)"/>
  <path d="{motto}" fill="url(#warm)"/>
  <path d="{role}" fill="#7A7F88"/>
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
