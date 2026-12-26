#!/usr/bin/env python3
"""Build the artwork for the GitHub profile README.

    python design/build.py            (run from the repository root)

Writes to assets/profile/:
    hero-light.webp / hero-dark.webp             theme-aware profile banner
    bizmind-hq-light.webp / bizmind-hq-dark.webp BIZMIND AI Headquarters screenshots
    bizmind-workflow-*.webp                      compact workflow diagram
    project-*.webp                               selected-project screenshots
    brand-mark.svg / brand-mark-dark.svg         official portfolio marks for the footer

Needs Python 3.10+, `pip install pillow`, and Google Chrome or Microsoft Edge.
The theme-aware graphics are rendered from HTML at 2x so the portfolio fonts
(DM Sans and Newsreader) and the official Creative Spark mark stay crisp.

Sources (copied from the official portfolio; keep them in sync there):
    design/brand/               official brand marks (exact 64x64 SVGs)
    design/fonts/portfolio/     DM Sans + Newsreader woff2 files and OFL texts
    design/media/portfolio/     authentic project screenshots and preview art
"""

from __future__ import annotations

import base64
import html
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DESIGN = ROOT / "design"
FONTS = DESIGN / "fonts" / "portfolio"
BRAND = DESIGN / "brand"
MEDIA = DESIGN / "media" / "portfolio"
OUT = ROOT / "assets" / "profile"

THEMES = {
    "light": {
        "base": "#faf9f3",
        "soft": "#efefe5",
        "card": "#fffefa",
        "text": "#1e2923",
        "muted": "#515d55",
        "green": "#146043",
        "deep": "#124c37",
        "mint": "#dfecdd",
        "rule": "#d7dbcf",
        "edge": "#abb6a9",
        "gold": "#eac27c",
        "num_text": "#fffefa",
        "motto": "#124c37",
        "mark": "brand-mark.svg",
    },
    "dark": {
        "base": "#141f1a",
        "soft": "#1c2a23",
        "card": "#1c2a23",
        "text": "#fcf8ed",
        "muted": "#c0cbbf",
        "green": "#a9dfb9",
        "deep": "#124c37",
        "mint": "#2c4939",
        "rule": "#3b4e43",
        "edge": "#718679",
        "gold": "#eac27c",
        "num_text": "#12271d",
        "motto": "#eac27c",
        "mark": "brand-mark-dark.svg",
    },
}

HERO_W, HERO_H = 1280, 380
WORKFLOW_W, WORKFLOW_H = 600, 460

WORKFLOW_STEPS = [
    "Sales CSV",
    "Data Processing & Validation",
    "Financial Analytics",
    "AI Agent Collaboration",
    "Output Review & Verification",
    "Forecasts, Insights & Strategic Reports",
]

HERO_COPY = {
    "eyebrow": "Open to internships & collaborations",
    "name": "Ivan Lee Dorillo",
    "role_a": "Digital Developer",
    "role_b": "AI-Assisted Developer",
    "meta": "3rd-year BSIT at Baliwag Polytechnic College · Philippines",
    "motto_label": "My motto",
    "motto_lines": ["Imagine.", "Plan.", "Build."],
}

# Source screenshot -> output name and target width. Aspect ratios stay intact.
# hypothestick.webp reuses the recovered promotional header from the old profile
# card (four authentic YTA-V2 video thumbnails), reframed to the same 960x459
# preview ratio as the other selected projects.
PROJECT_IMAGES = [
    ("horizon-bias.webp", "project-horizonbias.webp", 960),
    ("horizon-download.webp", "project-horizondownload.webp", 960),
    ("hypothestick.webp", "project-hypothestick.webp", 960),
]
BIZMIND_IMAGES = [
    ("bizmind-hq-light.webp", "bizmind-hq-light.webp", 1280),
    ("bizmind-hq-dark.webp", "bizmind-hq-dark.webp", 1280),
]

LEGACY_OUTPUTS = [
    "hero.svg",
    "footer.svg",
    "loadout.webp",
    "card-horizonbias.webp",
    "card-horizondownload.webp",
    "card-hypothestick.webp",
    "card-php-learning-journey.webp",
    "project-researchvault.webp",
]


# ------------------------------------------------------------- FONT / DATA --

def data_uri(path: Path, mime: str) -> str:
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{payload}"


def font_css() -> str:
    faces = [
        ("DM Sans", "dm-sans-latin-wght-normal.woff2", "100 900", "normal"),
        ("Newsreader", "newsreader-latin-500-normal.woff2", "500", "normal"),
        ("Newsreader", "newsreader-latin-500-italic.woff2", "500", "italic"),
    ]
    return "\n".join(
        f'@font-face {{ font-family: "{family}"; '
        f'src: url("{data_uri(FONTS / file, "font/woff2")}") format("woff2"); '
        f"font-weight: {weight}; font-style: {style}; font-display: block; }}"
        for family, file, weight, style in faces
    )


def mark_uri(filename: str) -> str:
    svg = (BRAND / filename).read_text(encoding="utf-8").strip()
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def page(width: int, height: int, css: str, body: str) -> str:
    return (
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        + font_css()
        + "\n* { box-sizing: border-box; margin: 0; padding: 0; }\n"
        + "html, body { background: transparent; width: "
        + f"{width}px; height: {height}px; overflow: hidden; "
        + "font-family: 'DM Sans', Arial, sans-serif; -webkit-font-smoothing: antialiased; }\n"
        + css
        + "</style></head><body>"
        + body
        + "</body></html>"
    )


# ------------------------------------------------------------------ HERO ---

HERO_CSS = """
.hero {
  position: relative; width: 1280px; height: 380px; padding: 0 64px;
  display: flex; align-items: center; gap: 32px; overflow: hidden;
  border-radius: 28px; border: 1px solid var(--rule); background: var(--base);
  color: var(--text);
}
.hero::before {
  content: ""; position: absolute; right: -14px; top: -20px; width: 250px; height: 280px;
  background-image: radial-gradient(var(--edge) 1.1px, transparent 1.4px);
  background-size: 16px 16px; opacity: .24;
  -webkit-mask-image: linear-gradient(to left, #000 20%, transparent);
  mask-image: linear-gradient(to left, #000 20%, transparent);
}
.brand { display: flex; align-items: center; gap: 40px; flex: 1; min-width: 0; z-index: 1; }
.mark { width: 128px; height: 128px; flex: none; display: block; }
.copy { min-width: 0; }
.eyebrow {
  display: flex; align-items: center; gap: 11px; color: var(--green);
  font-size: 16px; font-weight: 700; letter-spacing: .15em; text-transform: uppercase;
  white-space: nowrap;
}
.dot { width: 9px; height: 9px; border-radius: 50%; background: var(--green); box-shadow: 0 0 0 4px var(--mint); flex: none; }
.name { margin-top: 13px; font-size: 84px; line-height: 1; font-weight: 700; letter-spacing: -.045em; white-space: nowrap; }
.role { margin-top: 12px; font-size: 30px; line-height: 1.15; font-weight: 600; letter-spacing: -.015em; color: var(--green); white-space: nowrap; }
.role .sep { color: var(--edge); font-weight: 400; margin: 0 5px; }
.meta { margin-top: 10px; font-size: 21px; line-height: 1.3; font-weight: 500; color: var(--muted); white-space: nowrap; }
.motto { flex: none; width: 268px; padding-left: 44px; border-left: 1px solid var(--rule); z-index: 1; }
.motto .bar { width: 42px; height: 3px; border-radius: 2px; background: var(--gold); margin-bottom: 14px; }
.motto .label { font-size: 14px; font-weight: 700; letter-spacing: .17em; text-transform: uppercase; color: var(--green); }
.motto .words { margin-top: 14px; font-family: "Newsreader", Georgia, serif; font-style: italic; font-weight: 500; font-size: 58px; line-height: 1.05; letter-spacing: -.01em; color: var(--motto); }
"""


def hero_html(theme_name: str) -> str:
    t = THEMES[theme_name]
    copy = HERO_COPY
    motto = "<br>".join(html.escape(line) for line in copy["motto_lines"])
    css = ":root {" + "; ".join(f"--{k}: {v}" for k, v in t.items() if k != "mark") + "}\n" + HERO_CSS
    body = f"""
<div class="hero">
  <div class="brand">
    <img class="mark" src="{mark_uri(t['mark'])}" alt="">
    <div class="copy">
      <div class="eyebrow"><span class="dot"></span>{html.escape(copy['eyebrow'])}</div>
      <div class="name">{html.escape(copy['name'])}</div>
      <div class="role">{html.escape(copy['role_a'])}<span class="sep">|</span>{html.escape(copy['role_b'])}</div>
      <div class="meta">{html.escape(copy['meta'])}</div>
    </div>
  </div>
  <div class="motto">
    <div class="bar"></div>
    <div class="label">{html.escape(copy['motto_label'])}</div>
    <div class="words">{motto}</div>
  </div>
</div>"""
    return page(HERO_W, HERO_H, css, body)


# -------------------------------------------------------------- WORKFLOW ---

WORKFLOW_CSS = """
.flow {
  position: relative; width: 600px; height: 460px; padding: 28px 30px 26px;
  border-radius: 24px; border: 1px solid var(--rule); background: var(--card); overflow: hidden;
}
.flow::after {
  content: ""; position: absolute; right: -18px; bottom: -24px; width: 220px; height: 160px;
  background-image: radial-gradient(var(--edge) 1.1px, transparent 1.4px);
  background-size: 15px 15px; opacity: .2;
  -webkit-mask-image: radial-gradient(ellipse at bottom right, #000, transparent 72%);
  mask-image: radial-gradient(ellipse at bottom right, #000, transparent 72%);
}
.head { display: flex; align-items: baseline; justify-content: space-between; margin-bottom: 16px; position: relative; z-index: 1; }
.kicker { color: var(--green); font-size: 15px; font-weight: 700; letter-spacing: .16em; text-transform: uppercase; }
.tag { color: var(--muted); font-size: 14px; font-weight: 500; letter-spacing: .02em; }
.steps { position: relative; display: flex; flex-direction: column; gap: 12px; z-index: 1; }
.steps::before { content: ""; position: absolute; left: 16px; top: 18px; bottom: 18px; width: 2px; background: var(--rule); }
.step { position: relative; display: flex; align-items: center; gap: 16px; height: 43px; }
.step:not(:last-child)::after {
  content: ""; position: absolute; left: 14px; bottom: -8px; width: 7px; height: 7px;
  border-right: 2px solid var(--edge); border-bottom: 2px solid var(--edge);
  transform: rotate(45deg); z-index: 2;
}
.num {
  width: 34px; height: 34px; flex: none; display: grid; place-items: center; border-radius: 50%;
  background: var(--green); color: var(--num_text); font-size: 12px; font-weight: 700; letter-spacing: .05em;
  z-index: 1;
}
.step.light-num .num { background: var(--deep); color: #fffefa; }
.label { font-size: 24px; line-height: 1.2; font-weight: 600; letter-spacing: -.012em; color: var(--text); white-space: nowrap; }
.note {
  position: relative; z-index: 1; margin-top: 15px; padding-top: 14px; border-top: 1px solid var(--rule);
  color: var(--muted); font-size: 16px; line-height: 1.25; font-weight: 500; letter-spacing: .005em;
}
.note span { color: var(--edge); margin: 0 5px; }
"""


def workflow_html(theme_name: str) -> str:
    t = THEMES[theme_name]
    css = ":root {" + "; ".join(f"--{k}: {v}" for k, v in t.items() if k != "mark") + "}\n" + WORKFLOW_CSS
    num_class = "light-num" if theme_name == "light" else ""
    steps = "\n".join(
        f'<div class="step {num_class}"><div class="num">{i:02d}</div>'
        f'<div class="label">{html.escape(label)}</div></div>'
        for i, label in enumerate(WORKFLOW_STEPS, start=1)
    )
    body = f"""
<div class="flow">
  <div class="head">
    <span class="kicker">How BIZMIND works</span>
    <span class="tag">Sales CSV → decisions</span>
  </div>
  <div class="steps">{steps}</div>
  <div class="note">Deterministic calculations first <span>·</span> AI interprets verified evidence</div>
</div>"""
    return page(WORKFLOW_W, WORKFLOW_H, css, body)


# ---------------------------------------------------------------- RENDER ---

def find_browser() -> str:
    candidates = [
        os.environ.get("CHROME_PATH", ""),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome") or "",
        shutil.which("chromium") or "",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    raise SystemExit("Chrome or Edge not found. Set CHROME_PATH to the browser executable.")


def render_webp(browser: str, html_text: str, width: int, height: int, out: Path,
                quality: int = 90, max_width: int | None = None) -> None:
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
            image = shot.crop((0, 0, width * 2, height * 2))
            if max_width and image.width > max_width:
                ratio = max_width / image.width
                image = image.resize((max_width, round(image.height * ratio)), Image.Resampling.LANCZOS)
            image.save(out, "WEBP", quality=quality, method=6)


def resize_webp(source: Path, out: Path, target_width: int, quality: int = 84) -> None:
    with Image.open(source) as image:
        image = image.convert("RGB")
        if image.width != target_width:
            ratio = target_width / image.width
            image = image.resize((target_width, round(image.height * ratio)), Image.Resampling.LANCZOS)
        image.save(out, "WEBP", quality=quality, method=6)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for legacy in LEGACY_OUTPUTS:
        path = OUT / legacy
        if path.exists():
            path.unlink()

    # Official portfolio marks, copied without modification for the README footer.
    shutil.copyfile(BRAND / "brand-mark.svg", OUT / "brand-mark.svg")
    shutil.copyfile(BRAND / "brand-mark-dark.svg", OUT / "brand-mark-dark.svg")

    browser = find_browser()
    for theme in ("light", "dark"):
        render_webp(browser, hero_html(theme), HERO_W, HERO_H, OUT / f"hero-{theme}.webp",
                    quality=90, max_width=1920)
        render_webp(browser, workflow_html(theme), WORKFLOW_W, WORKFLOW_H,
                    OUT / f"bizmind-workflow-{theme}.webp", quality=90)

    for source, target, width in BIZMIND_IMAGES:
        resize_webp(MEDIA / source, OUT / target, width, quality=82)
    for source, target, width in PROJECT_IMAGES:
        resize_webp(MEDIA / source, OUT / target, width, quality=84)

    for path in sorted(OUT.iterdir()):
        print(f"{path.relative_to(ROOT)}  {path.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
