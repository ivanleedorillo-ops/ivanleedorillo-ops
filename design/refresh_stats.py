"""Refresh both public GitHub cards and their README descriptions.

Run python design/refresh_stats.py from the repository root. No token is needed.
"""

from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
OWNER = "ivanleedorillo-ops"
API = "https://api.github.com"
REPOS = f"{API}/users/{OWNER}/repos"
MINT = "#86ddb1"
GOLD = "#eac27c"
WHITE = "#fcf8ed"


def fetch(url):
    request = Request(url, headers={"Accept": "application/vnd.github+json",
                                    "User-Agent": "Ivan-Dorillo-Profile"})
    try:
        with urlopen(request, timeout=25) as response:
            data = json.load(response)
            links = response.headers.get("Link", "")
    except HTTPError as error:
        if error.code in (403, 429):
            raise ValueError("GitHub refused the request or rate-limited it. Retry later.") from error
        raise
    next_page = re.search(r'<([^>]+)>;\s*rel="next"', links)
    return data, next_page.group(1) if next_page else None


def public_repositories():
    url = f"{REPOS}?type=owner&per_page=100"
    seen = set()
    repos = {}
    while url:
        if url in seen or not url.startswith(REPOS + "?"):
            raise ValueError("Unexpected pagination link")
        seen.add(url)
        page, url = fetch(url)
        if not isinstance(page, list):
            raise ValueError("Expected a repository list")
        for repo in page:
            if (repo["owner"]["login"].lower() != OWNER or repo["fork"]
                    or repo["private"] or repo["visibility"] != "public"):
                continue
            name = repo["name"]
            if name in repos or not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
                raise ValueError("Duplicate or invalid repository name")
            repos[name] = repo
    if not repos:
        raise ValueError("No public original repositories returned")
    return repos


def collect(now):
    repos = public_repositories()
    stars = recent = 0
    languages = Counter()
    for name, repo in repos.items():
        count = repo["stargazers_count"]
        if type(count) is not int or count < 0:
            raise ValueError("Invalid star count")
        stars += count
        if repo["pushed_at"] is not None:
            pushed = datetime.fromisoformat(repo["pushed_at"].replace("Z", "+00:00"))
            recent += now - timedelta(days=90) <= pushed <= now
        sizes, next_page = fetch(f"{API}/repos/{OWNER}/{name}/languages")
        if not isinstance(sizes, dict) or next_page or (not sizes and repo["language"]):
            raise ValueError("Incomplete language response")
        for language, size in sizes.items():
            if not language.strip() or type(size) is not int or size <= 0:
                raise ValueError("Invalid language data")
        languages.update(sizes)
    if not languages:
        raise ValueError("No language bytes returned")
    return len(repos), stars, recent, languages


def breakdown(languages):
    ranked = sorted(languages.items(), key=lambda pair: (-pair[1], pair[0]))
    rows = ranked[:4]
    if len(ranked) > 4:
        rows.append(("Other", sum(size for _, size in ranked[4:])))
    total = languages.total()
    if sum(size for _, size in rows) != total:
        raise ValueError("Language totals disagree")
    # Allocate tenths of a percent by largest remainder so the labels sum to 100%.
    tenths = [size * 1000 // total for _, size in rows]
    order = sorted(range(len(rows)), key=lambda i: -(rows[i][1] * 1000 % total))
    for i in order[:1000 - sum(tenths)]:
        tenths[i] += 1
    return [(name, size / total, f"{value / 10:.1f}%")
            for (name, size), value in zip(rows, tenths)]


def card(title, subtitle, description, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="312" height="164" viewBox="0 0 312 164">
  <title>{escape(title)}</title>
  <desc>{escape(description)}</desc>
  <rect x=".5" y=".5" width="311" height="163" rx="10" fill="#14241f" stroke="#3c584c"/>
  <g font-family="Arial, Helvetica, sans-serif" fill="{WHITE}">
    <text x="16" y="27" font-size="16" font-weight="bold">{escape(title)}</text>
    <text x="296" y="27" text-anchor="end" font-size="12" fill="#bfd5c6">{escape(subtitle)}</text>
    <path d="M16 40H296" stroke="#3c584c"/>
{body}
  </g>
</svg>
'''


def public_card(date, count, stars, recent):
    rows = [
        ("Original public repos", count, MINT, "M0 2H6V4H14V14H0Z M2 6V12H12V6Z"),
        ("Stars received", stars, GOLD, "M7 0L9 5H15L11 9L12 15L7 12L2 15L3 9L-1 5H5Z"),
        ("Repos pushed to · 90 days", recent, MINT, "M0 11H2V13H12V11H14V15H0Z M6 11V4L3 7L1 5L7 -1L13 5L11 7L8 4V11Z"),
    ]
    body = []
    for i, (label, value, color, path) in enumerate(rows):
        y = 69 + i * 36
        body.append(f'    <path transform="translate(17 {y - 13})" d="{path}" fill="{color}" fill-rule="evenodd"/>')
        body.append(f'    <text x="42" y="{y}" font-size="14">{label}</text>')
        body.append(f'    <text x="296" y="{y}" text-anchor="end" font-size="20" font-weight="bold" fill="{color}">{value:,}</text>')
    alt = (f"Public work on {date} UTC. {count} original public repositories, "
           f"{stars} stars received and {recent} repositories pushed to in the last 90 days.")
    return card("Public work", f"{date} UTC", alt, "\n".join(body)), alt


def language_card(date, languages):
    rows = breakdown(languages)
    colors = [MINT, "#8ccbff", GOLD, "#e99a7e", "#acbfb7"]
    body = []
    for i, (name, fraction, percent) in enumerate(rows):
        y = 62 + i * 21
        # Keep long language names clear of the bars on narrow screens.
        fit = ' textLength="82" lengthAdjust="spacingAndGlyphs"' if len(name) > 11 else ""
        body.append(f'    <text x="16" y="{y}" font-size="13"{fit}>{escape(name)}</text>')
        body.append(f'    <rect x="105" y="{y - 9}" width="135" height="7" rx="2" fill="#32463e"/>')
        body.append(f'    <rect x="105" y="{y - 9}" width="{fraction * 135:.2f}" height="7" rx="2" fill="{colors[i]}"/>')
        body.append(f'    <text x="296" y="{y}" text-anchor="end" font-size="13" font-weight="bold">{percent}</text>')
    summary = ", ".join(f"{name} {percent}" for name, _, percent in rows)
    alt = f"Languages by bytes in original public repositories on {date} UTC. {summary}."
    return card("Languages in public repos", "By bytes", alt, "\n".join(body)), alt


def save(cards):
    readme = ROOT / "README.md"
    content = readme.read_text(encoding="utf-8")
    files = {}
    for filename, (svg, alt) in cards.items():
        ElementTree.fromstring(svg)
        relative = f"assets/profile/{filename}"
        files[ROOT / relative] = svg.encode("utf-8")
        pattern = rf'(<img src="\./{re.escape(relative)}" alt=")[^"]*(")'
        content, matches = re.subn(pattern, lambda match: match[1] + escape(alt) + match[2], content)
        if matches != 1:
            raise ValueError(f"Expected one image for {filename} in README.md")
    files[readme] = content.encode("utf-8")

    # Prepare the whole set before replacing any visible file.
    with TemporaryDirectory(dir=ROOT) as temp:
        staged = {}
        for path, data in files.items():
            if path.exists():
                (Path(temp) / (path.name + ".old")).write_bytes(path.read_bytes())
            staged[path] = Path(temp) / path.name
            staged[path].write_bytes(data)
        updated = []
        try:
            for path, source in staged.items():
                os.replace(source, path)
                updated.append(path)
        except OSError:
            for path in reversed(updated):
                old = Path(temp) / (path.name + ".old")
                if old.exists():
                    os.replace(old, path)
                else:
                    path.unlink()
            raise


def main():
    now = datetime.now(timezone.utc)
    count, stars, recent, languages = collect(now)
    date = now.date().isoformat()
    save({
        "public-work.svg": public_card(date, count, stars, recent),
        "languages.svg": language_card(date, languages),
    })
    print(f"Updated {date} UTC snapshot across {count} repositories ({languages.total():,} bytes).")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise SystemExit(f"Snapshot failed: {error}") from error
