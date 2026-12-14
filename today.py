"""Generate Samuel Alcântara's minimalist CLI profile SVGs.

Outputs dark_mode.svg, light_mode.svg and samuel-developer-profile.svg
(a copy of the dark one) in a clean terminal style:

    samuel@alcantara:~$ whoami
    Samuel Alcântara · Backend Developer
    ...

Only stdlib is used and data comes from the public GitHub API, with a
cached fallback so a rate-limit never breaks the daily workflow.

Run:  python today.py        (USER_NAME / GITHUB_TOKEN env vars optional)
"""

import json
import os
import urllib.request
import xml.sax.saxutils as sax
from datetime import datetime, timezone

USER_NAME = os.environ.get("USER_NAME", "alcantara")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("ACCESS_TOKEN")
API = "https://api.github.com"

WIDTH, HEIGHT = 1100, 540
TOP, LINE = 62, 36
X = 56

# Last known-good values (2026-12-14) used only if the API is unavailable.
FALLBACK = {
    "name": "Samuel Alcântara", "login": "alcantara", "repos": 11,
    "followers": 0, "following": 2, "stars": 8,
    "member_since": "2026-01-03", "uptime": "11 months, 11 days",
    "languages": "TypeScript · JavaScript · Python",
    "code_bytes": 1604823,
}

STACK = "Fastify · Bun · Next.js · PostgreSQL · Redis"
PROJECTS_1 = "pos-api  erp-api  crm-api  rag-api  llm-integration-api"
PROJECTS_2 = "idempotency-service-api  portifolio  apollo-14  +3 more"
PORTFOLIO = "portifolio-five-delta-42.vercel.app"


def fetch(path):
    req = urllib.request.Request(
        f"{API}{path}",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "alcantara-profile-svg",
            **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
        },
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def account_age(created_at):
    """(years, months, days) since the GitHub account was created."""
    start = datetime.strptime(created_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).date()
    today = datetime.now(timezone.utc).date()
    years = today.year - start.year - ((today.month, today.day) < (start.month, start.day))
    anchor = start.replace(year=start.year + years)
    months = (today.year - anchor.year) * 12 + today.month - anchor.month
    if today.day < anchor.day:
        months -= 1
    months = max(months, 0)
    anchor_m = anchor.month + months
    anchor = anchor.replace(year=anchor.year + (anchor_m - 1) // 12, month=(anchor_m - 1) % 12 + 1)
    return years, months, (today - anchor).days


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def get_stats():
    user = fetch(f"/users/{USER_NAME}")
    repos = fetch(f"/users/{USER_NAME}/repos?per_page=100")
    stars = sum(r.get("stargazers_count", 0) for r in repos)
    lang_bytes, total_bytes = {}, 0
    for repo in repos:
        for lang, size in (fetch(f"/repos/{USER_NAME}/{repo['name']}/languages") or {}).items():
            lang_bytes[lang] = lang_bytes.get(lang, 0) + size
            total_bytes += size
    non_programming = {"HTML", "CSS", "Dockerfile", "Shell", "Mako"}
    top_lang = [
        lang for lang, _ in sorted(lang_bytes.items(), key=lambda kv: -kv[1])
        if lang not in non_programming
    ][:3]
    y, m, d = account_age(user["created_at"])
    uptime = ", ".join(p for p in (
        plural(y, "year") if y else "",
        plural(m, "month") if m else "",
        plural(d, "day") if d else "",
    ) if p) or "0 days"
    return {
        "name": user.get("name") or USER_NAME,
        "login": user["login"],
        "repos": user["public_repos"],
        "followers": user["followers"],
        "following": user["following"],
        "stars": stars,
        "member_since": user["created_at"][:10],
        "uptime": uptime,
        "languages": " · ".join(top_lang),
        "code_bytes": total_bytes,
    }


def esc(text):
    return sax.escape(text, {'"': "&quot;"})


def build_svg(s, dark=True):
    bg = "#0d1117" if dark else "#ffffff"
    border = "#30363d" if dark else "#d0d7de"
    prompt = "#3fb950" if dark else "#1a7f37"
    cmd_c = "#e6edf3" if dark else "#1f2328"
    out_c = "#8b949e" if dark else "#59636e"
    name_c = "#f0f6fc" if dark else "#1f2328"
    link_c = "#58a6ff" if dark else "#0969da"

    def prompt_line(i, command):
        y = TOP + i * LINE
        delay = i * 0.18
        return (
            f'<text x="{X}" y="{y}" class="fu" style="animation-delay:{delay:.2f}s">'
            f'<tspan class="prompt">samuel@alcantara:~$</tspan> '
            f'<tspan class="cmd">{esc(command)}</tspan></text>'
        )

    def output_line(i, parts):
        """parts: list of (text, css_class_or_None)."""
        y = TOP + i * LINE
        delay = 0.18 * i + 0.09
        tspans = "".join(
            f'<tspan class="{cls}">{esc(text)}</tspan>' if cls else esc(text)
            for text, cls in parts
        )
        return (
            f'<text x="{X}" y="{y}" class="fu" style="animation-delay:{delay:.2f}s">'
            f"{tspans}</text>"
        )

    rows = [
        prompt_line(0, "whoami"),
        output_line(1, [(s["name"], "name"), (" · Backend Developer", None)]),
        prompt_line(2, "cat stack.txt"),
        output_line(3, [(s["languages"], "name")]),
        output_line(4, [(STACK, None)]),
        prompt_line(5, "ls ~/projects"),
        output_line(6, [(PROJECTS_1, None)]),
        output_line(7, [(PROJECTS_2, None)]),
        prompt_line(8, "git log --stats"),
        output_line(9, [(
            f'{s["repos"]} repos · {s["stars"]} stars · '
            f'{s["code_bytes"]:,} code bytes · {s["uptime"]} on GitHub',
            None,
        )]),
        prompt_line(10, "./contact.sh"),
        output_line(11, [
            ("github.com/alcantara", "link"),
            ("  ·  ", None),
            (PORTFOLIO, "link"),
        ]),
        # final prompt with blinking cursor
        (f'<text x="{X}" y="{TOP + 12 * LINE}" class="fu" style="animation-delay:2.25s">'
         f'<tspan class="prompt">samuel@alcantara:~$</tspan></text>'
         f'<rect x="{X + 183}" y="{TOP + 12 * LINE - 15}" width="10" height="19" '
         f'fill="{prompt}" class="blink"/>'),
    ]

    return f"""<?xml version='1.0' encoding='UTF-8'?>
<svg xmlns="http://www.w3.org/2000/svg" font-family="ConsolasFallback,Consolas,monospace" width="{WIDTH}px" height="{HEIGHT}px" font-size="17px" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{esc(s['name'])} — github.com/{esc(s['login'])}">
<title>{esc(s['name'])} (@{esc(s['login'])}) — GitHub profile</title>
<style>
@font-face {{
src: local('Consolas'), local('Consolas Bold');
font-family: 'ConsolasFallback';
font-display: swap;
}}
.prompt {{fill: {prompt};}}
.cmd {{fill: {cmd_c};}}
.name {{fill: {name_c}; font-weight: 600;}}
.link {{fill: {link_c};}}
text {{fill: {out_c}; white-space: pre;}}
.fu {{animation: fadeUp .4s ease both;}}
.blink {{animation: blink 1.1s steps(1,end) infinite;}}
@keyframes fadeUp {{from {{opacity: 0;}} to {{opacity: 1;}}}}
@keyframes blink {{0%,55% {{opacity: 1;}} 56%,100% {{opacity: 0;}}}}
@media (prefers-reduced-motion: reduce) {{.fu, .blink {{animation: none !important; opacity: 1 !important;}}}}
</style>
<rect width="{WIDTH}px" height="{HEIGHT}px" fill="{bg}" rx="12"/>
<rect x="1" y="1" width="{WIDTH - 2}px" height="{HEIGHT - 2}px" fill="none" stroke="{border}" stroke-width="1.5" rx="12"/>
{chr(10).join(rows)}
</svg>
"""


def main():
    try:
        stats = get_stats()
    except Exception as exc:  # noqa: BLE001 - fall back to cached stats
        print(f"GitHub API unavailable ({exc}); using fallback stats")
        stats = FALLBACK
    print(stats)
    dark_svg = build_svg(stats, dark=True)
    for filename, svg in (
        ("dark_mode.svg", dark_svg),
        ("light_mode.svg", build_svg(stats, dark=False)),
        ("samuel-developer-profile.svg", dark_svg),
    ):
        with open(filename, "w", encoding="utf-8") as fh:
            fh.write(svg)
        print(f"wrote {filename}")


if __name__ == "__main__":
    main()
