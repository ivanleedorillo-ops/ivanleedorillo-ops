"""Rebuild the five profile badges from the local Simple Icons paths.

    python design/badges.py
"""

from pathlib import Path
from xml.etree import ElementTree

DESIGN = Path(__file__).resolve().parent
OUTPUT = DESIGN.parent / "assets" / "profile"


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for icon, label, width in [
        ("html5", "HTML", 82),
        ("css", "CSS", 70),
        ("php", "PHP", 72),
        ("laravel", "Laravel", 91),
        ("mysql", "MySQL", 90),
    ]:
        source = ElementTree.parse(DESIGN / "icons" / f"{icon}.svg")
        path = source.find("{*}path").attrib["d"]
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="28" viewBox="0 0 {width} 28">
  <title>{label}</title>
  <rect x=".5" y=".5" width="{width - 1}" height="27" rx="6" fill="#15382e" stroke="#3b6955"/>
  <path transform="translate(9 6) scale(.667)" fill="#a9dfb9" d="{path}"/>
  <text x="32" y="19" font-family="Arial, Helvetica, sans-serif" font-size="14" font-weight="bold" fill="#fcf8ed">{label}</text>
</svg>
'''
        ElementTree.fromstring(svg)
        (OUTPUT / f"badge-{label.lower()}.svg").write_bytes(svg.encode("utf-8"))


if __name__ == "__main__":
    main()
