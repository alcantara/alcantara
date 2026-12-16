"""Generate Samuel Alcântara's CLI chat profile SVGs.

Inspired by Claude Code's terminal UI (but cyan, not orange), outputs
dark_mode.svg, light_mode.svg and samuel-developer-profile.svg (a
standalone copy of the dark one). The animation plays like a CLI chat:

    mounting workspace ........ ok      (boot preloader runs first)
    loading stack & projects .. ok
    ❯ ready ▌                           (then it fades away)
    ❯ ▍                               (input box appears, idle)
    ❯ /about                          (typewriter types, then "sends")
    ⬢ Working…                        (hexagon spinner)
    ● Samuel Alcântara                (assistant answer, drawn circle)
    ⎿ Computer Science Student | AI Engineer
    … repeats for /stack /projects /stats /contact, ends idle at ❯ ▍

Only stdlib is used and data comes from the public GitHub API, with a
cached fallback so a rate-limit never breaks the daily workflow.

Run:  python today.py        (USER_NAME / GITHUB_TOKEN env vars optional)
"""

import calendar
import json
import os
import urllib.request
import xml.sax.saxutils as sax
from datetime import datetime, timezone

USER_NAME = os.environ.get("USER_NAME", "alcantara")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("ACCESS_TOKEN")
API = "https://api.github.com"

WIDTH = 1200
M = 64                    # page margin
INPUT_SHOW = 2.3          # input appears only after the boot preloader ends
FIRST_TYPE = 2.8          # typing starts shortly after the input shows
TYPE_INTERVAL = 0.05      # seconds per typed character
TYPE_HOLD = 0.15          # pause after typing, before "enter"
SPINNER_TIME = 0.42       # "Working…" duration per exchange

# Last known-good values (2026-12-15) used only if the API is unavailable.
FALLBACK = {
    "name": "Samuel Alcântara", "login": "alcantara", "repos": 10,
    "followers": 0, "following": 2, "stars": 8,
    "member_since": "2026-01-03",
    "languages": "TypeScript · JavaScript · Python",
    "code_bytes": 1558532,
}

BACKEND_STACK = "Fastify · Bun · Next.js"
DATA_STACK = "PostgreSQL · Redis · SQLite"
ROLE = "Computer Science Student | AI Engineer"
TAGLINE = "building APIs that are safe to retry and easy to maintain"
PROJECTS_1 = "pos-api · erp-api · crm-api · rag-api"
PROJECTS_2 = "llm-integration-api · idempotency-service-api"
PORTFOLIO = "alcantara-samuel.info"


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


def _shift(date, years, months):
    """Shift a date by years+months, clamping the day (Feb 29 safe)."""
    total = (date.year + years) * 12 + (date.month - 1) + months
    year, month = divmod(total, 12)
    day = min(date.day, calendar.monthrange(year, month + 1)[1])
    return date.replace(year=year, month=month + 1, day=day)


def account_age(created_at):
    """(years, months, days) since the GitHub account was created."""
    start = datetime.strptime(created_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).date()
    today = datetime.now(timezone.utc).date()
    years = today.year - start.year - ((today.month, today.day) < (start.month, start.day))
    anchor = _shift(start, years, 0)
    months = (today.year - anchor.year) * 12 + today.month - anchor.month
    if _shift(anchor, 0, months) > today:
        months -= 1
    months = max(months, 0)
    return years, months, (today - _shift(anchor, 0, months)).days


def get_stats():
    user = fetch(f"/users/{USER_NAME}")
    repos = fetch(f"/users/{USER_NAME}/repos?per_page=100")
    stars = sum(r.get("stargazers_count", 0) for r in repos)
    lang_bytes, total_bytes = {}, 0
    for repo in repos:
        # Any failure here (rate-limit mid-run) would produce partial,
        # wrong totals — better to raise and let main() use the fallback.
        languages = fetch(f"/repos/{USER_NAME}/{repo['name']}/languages") or {}
        for lang, size in languages.items():
            lang_bytes[lang] = lang_bytes.get(lang, 0) + size
            total_bytes += size
    if total_bytes == 0:
        # Every languages call failed (e.g. rate-limited): partial stats
        # would be worse than none, so let main() use the fallback.
        raise RuntimeError("language stats unavailable")
    non_programming = {"HTML", "CSS", "Dockerfile", "Shell", "Mako"}
    top_lang = [
        lang for lang, _ in sorted(lang_bytes.items(), key=lambda kv: -kv[1])
        if lang not in non_programming
    ][:3]
    return {
        "name": user.get("name") or USER_NAME,
        "login": user["login"],
        "repos": user["public_repos"],
        "followers": user["followers"],
        "following": user["following"],
        "stars": stars,
        "member_since": user["created_at"][:10],
        "languages": " · ".join(top_lang) or FALLBACK["languages"],
        "code_bytes": total_bytes,
    }


def esc(text):
    return sax.escape(text, {'"': "&quot;"})


def build_svg(s, dark=True):
    if dark:
        bg, border, line = "#0d1117", "#30363d", "#21262d"
        accent, text_c = "#56cdf5", "#e6edf3"      # cyan-blue (not orange)
        muted, faint = "#8b949e", "#7d8590"
        link_c, online = "#56cdf5", "#3fb950"
        input_bg = "#0d1117"
    else:
        bg, border, line = "#ffffff", "#d0d7de", "#d8dee4"
        accent, text_c = "#0369a1", "#1f2328"      # cyan-blue (not orange)
        muted, faint = "#59636e", "#6e7781"
        link_c, online = "#0369a1", "#1a7f37"
        input_bg = "#ffffff"

    since = datetime.strptime(s["member_since"], "%Y-%m-%d").strftime("%b %Y")
    extra = max(s["repos"] - 6, 0)
    more = f'  <tspan fill="{faint}">+{extra} more</tspan>' if extra else ""
    stats_1 = f'{s["repos"]} repos · {s["stars"]} stars · {s["code_bytes"]:,} code bytes'
    stats_2 = f'on GitHub since {since}'

    # Input position is known upfront: each exchange takes 82 + (lines-1)*22 px.
    input_y = 88 + sum(82 + (n - 1) * 22 for n in (3, 3, 2, 2, 2)) + 14
    HEIGHT = input_y + 56 + 20

    # ---- schedule + transcript + typewriter layers ----
    css_extra = []
    transcript = []
    typed_layers = []
    typing_windows = []
    state = {"y": 88, "t": FIRST_TYPE}   # first keystroke, after the preloader
    total = {"end": 0.0}

    def hex_points(cx, cy, r):
        return " ".join(
            f"{cx + dx:.1f},{cy + dy:.1f}"
            for dx, dy in ((r, 0), (r / 2, 0.866 * r), (-r / 2, 0.866 * r),
                           (-r, 0), (-r / 2, -0.866 * r), (r / 2, -0.866 * r))
        )

    def line_group(y, delay, bullet, bullet_fill, parts, bullet_size=15):
        """One assistant line: dot/⎿ at margin, parts = [(dx, text, fill, size, weight)]."""
        inner = "".join(
            f'<text x="{M + dx}" y="{y}" class="mono" font-size="{size}" font-weight="{weight}" fill="{fill}">{text}</text>'
            for dx, text, fill, size, weight in parts
        )
        # The ⏺ bullet is drawn as a shape instead of a text glyph: U+23FA
        # renders as a colored emoji (record button) in mobile emoji fonts.
        if bullet == "⏺":
            marker = f'<circle cx="{M + 8}" cy="{y - 5}" r="5" fill="{bullet_fill}"/>'
        else:
            marker = (
                f'<text x="{M}" y="{y}" class="mono" font-size="{bullet_size}" '
                f'fill="{bullet_fill}">{bullet}</text>'
            )
        return (
            f'<g class="fu" style="animation-delay:{delay:.2f}s">'
            f"{marker}{inner}</g>"
        )

    def typed(command, t0, idx):
        """Typewriter layers for one command, typed into the input box."""
        n = len(command)
        dur = n * TYPE_INTERVAL + TYPE_HOLD
        typing_windows.append((t0, t0 + dur))
        for i in range(n):
            appear = i * TYPE_INTERVAL / dur * 100
            vanish = (i + 1) * TYPE_INTERVAL / dur * 100
            name = f"tw{idx}_{i}"
            if i == n - 1:
                stops = (
                    f"0%{{opacity:0}} {appear:.2f}%{{opacity:0}} "
                    f"{appear + 0.8:.2f}%{{opacity:1}} 94%{{opacity:1}} 100%{{opacity:0}}"
                )
            elif i == 0:
                stops = (
                    f"0%{{opacity:1}} {vanish:.2f}%{{opacity:1}} "
                    f"{vanish + 0.8:.2f}%{{opacity:0}} 100%{{opacity:0}}"
                )
            else:
                stops = (
                    f"0%{{opacity:0}} {appear:.2f}%{{opacity:0}} "
                    f"{appear + 0.8:.2f}%{{opacity:1}} {vanish:.2f}%{{opacity:1}} "
                    f"{vanish + 0.8:.2f}%{{opacity:0}} 100%{{opacity:0}}"
                )
            css_extra.append(f"@keyframes {name} {{ {stops} }}")
            css_extra.append(f".{name} {{ animation: {name} {dur:.2f}s linear both; }}")
            prefix = esc(command[: i + 1])
            # All layers share delay=t0; the keyframe percentages alone carry
            # the per-character timing (appear at i*interval, vanish at next).
            # The caret is a glyph flowing inside the same text, so its position
            # follows the typed text in any font/renderer. Smaller font-size
            # keeps the block from looming over or touching the last character.
            # It stays solid while typing (blinking is for idle only).
            typed_layers.append(
                f'<g class="{name}" style="animation-delay:{t0:.2f}s">'
                f'<text x="{M + 52}" y="{input_y + 36}" class="mono" font-size="15" fill="{text_c}">'
                f'{prefix}<tspan font-size="12" fill="{accent}">▌</tspan></text></g>'
            )
        return t0 + dur   # submit time

    def spinner(y, delay):
        return (
            f'<g class="winFade" style="animation-delay:{delay:.2f}s;animation-duration:{SPINNER_TIME}s">'
            f'<polygon points="{hex_points(M + 8, y - 5, 9)}" fill="{accent}" class="hexspin"/>'
            f'<text x="{M + 26}" y="{y}" class="mono" font-size="13.5" fill="{muted}">Working…</text></g>'
        )

    def exchange(idx, command, lines):
        y, t0 = state["y"], state["t"]
        submit = typed(command, t0, idx)
        # submitted prompt lands in the transcript
        transcript.append(
            f'<g class="fu" style="animation-delay:{submit:.2f}s">'
            f'<text x="{M}" y="{y + 20}" class="mono" font-size="15">'
            f'<tspan fill="{accent}" font-weight="700">❯</tspan> '
            f'<tspan fill="{text_c}" font-weight="600">{esc(command)}</tspan></text></g>'
        )
        ry = y + 32 + 24          # first response baseline
        transcript.append(spinner(ry, submit + 0.06))
        resp_start = submit + 0.06 + SPINNER_TIME + 0.04
        for j, (bullet, parts) in enumerate(lines):
            fill = accent if bullet == "⏺" else faint
            transcript.append(
                line_group(ry + j * 22, resp_start + j * 0.10, bullet, fill, parts)
            )
        last_delay = resp_start + (len(lines) - 1) * 0.10
        total["end"] = last_delay + 0.45
        state["y"] = ry + (len(lines) - 1) * 22 + 26
        state["t"] = total["end"] + 0.25

    T = text_c
    exchange(0, "/about", [
        ("⏺", [(34, esc(s["name"]), T, 17, 700)]),
        ("⎿", [(34, ROLE, accent, 13.5, 400)]),
        ("⎿", [(34, TAGLINE, muted, 13.5, 400)]),
    ])
    exchange(1, "/stack", [
        ("⏺", [(34, "languages", accent, 12, 700), (176, esc(s["languages"]), T, 14, 400)]),
        ("⎿", [(34, "backend", accent, 12, 700), (176, BACKEND_STACK, T, 14, 400)]),
        ("⎿", [(34, "database", accent, 12, 700), (176, DATA_STACK, T, 14, 400)]),
    ])
    exchange(2, "/projects", [
        ("⏺", [(34, PROJECTS_1, T, 14, 400)]),
        ("⎿", [(34, PROJECTS_2 + more, accent, 14, 400)]),
    ])
    exchange(3, "/stats", [
        ("⏺", [(34, stats_1, T, 14, 400)]),
        ("⎿", [(34, stats_2, muted, 13.5, 400)]),
    ])
    exchange(4, "/contact", [
        ("⏺", [(34, f'github.com/{esc(s["login"])}', link_c, 14, 400)]),
        ("⎿", [(34, PORTFOLIO, link_c, 14, 400)]),
    ])

    TOTAL = total["end"] + 0.5

    def win_css(intervals, name):
        """Keyframes making an element visible only inside `intervals`."""
        stops = [(0.0, 0)]

        def add(pct, val):
            pct = round(max(0.0, min(100.0, pct)), 2)
            if stops and pct <= stops[-1][0]:
                pct = round(stops[-1][0] + 0.06, 2)
            stops.append((pct, val))

        for a, b in intervals:
            add(a / TOTAL * 100 - 0.4, 0)
            add(a / TOTAL * 100, 1)
            add(b / TOTAL * 100, 1 if b >= TOTAL else 0)
        add(100, 1 if intervals and intervals[-1][1] >= TOTAL else 0)
        return (
            f"@keyframes {name} {{ "
            + " ".join(f"{p:.2f}%{{opacity:{v}}}" for p, v in stops)
            + " }"
        )

    # idle prompt (cursor + placeholder) is visible whenever nothing is typed
    intervals, cur = [], INPUT_SHOW
    for a, b in typing_windows:
        if a > cur:
            intervals.append((cur, a))
        cur = max(cur, b)
    intervals.append((cur, TOTAL))
    css_extra.append(win_css(intervals, "idleWin"))
    css_extra.append(f".idleWin {{ animation: idleWin {TOTAL:.2f}s linear both; }}")

    return f"""<?xml version='1.0' encoding='UTF-8'?>
<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{esc(s['name'])} — CLI Chat Developer Profile">
<title>{esc(s['name'])} (@{esc(s['login'])}) | Developer Profile</title>
<desc>Claude-Code-inspired CLI chat profile of {esc(s['name'])} (github.com/{esc(s['login'])}): a boot preloader runs first, then the prompt input appears and commands are typed with a typewriter effect and answered, cyan instead of orange.</desc>
<style><![CDATA[
.sans {{ font-family: Inter, "Segoe UI", Arial, sans-serif; }}
.mono {{ font-family: "SF Mono", Consolas, "Liberation Mono", monospace; }}
text {{ text-rendering: geometricPrecision; white-space: pre; }}
.fu {{ animation: fadeUp .4s ease both; }}
.loadwrap {{ animation: loadWin 2.2s ease both; }}
.winFade {{ animation: winFade .42s linear both; }}
.hexspin {{ animation: hexSpin .8s linear infinite both; transform-box: fill-box; transform-origin: center; }}
.pulse {{ animation: pulse 2.2s ease-in-out infinite; }}
.blink {{ animation: blink 1.05s steps(1,end) infinite; }}
.idleStatic {{ opacity: 0; }}
@keyframes fadeUp {{ from {{ opacity: 0; transform: translateY(5px); }} to {{ opacity: 1; transform: translateY(0); }} }}
@keyframes loadWin {{ 0% {{ opacity: 0; transform: translateY(4px); }} 7% {{ opacity: 1; transform: translateY(0); }} 84% {{ opacity: 1; }} 100% {{ opacity: 0; transform: translateY(-8px); }} }}
@keyframes winFade {{ 0% {{ opacity: 0; }} 15% {{ opacity: 1; }} 85% {{ opacity: 1; }} 100% {{ opacity: 0; }} }}
@keyframes hexSpin {{ to {{ transform: rotate(360deg); }} }}
@keyframes pulse {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: .3; }} }}
@keyframes blink {{ 0%,55% {{ opacity: 1; }} 56%,100% {{ opacity: 0; }} }}
@media (prefers-reduced-motion: reduce) {{
  .fu, .pulse, .blink, .hexspin {{ animation: none !important; opacity: 1 !important; }}
  .loadwrap, .winFade, .idleWin {{ animation: none !important; opacity: 0 !important; }}
  [class*="tw"] {{ animation: none !important; opacity: 0 !important; }}
  .idleStatic {{ opacity: 1 !important; }}
}}
{" ".join(css_extra)}
]]></style>
<rect x="1" y="1" width="{WIDTH - 2}" height="{HEIGHT - 2}" fill="{bg}" stroke="{border}" stroke-width="1.5"/>
<text x="{M}" y="38" class="mono" font-size="13"><tspan fill="{accent}" font-weight="700">❯</tspan> <tspan fill="{text_c}" font-weight="700">samuel</tspan><tspan fill="{muted}"> — thinking out loud · github.com/{esc(s['login'])}</tspan></text>
<circle cx="{WIDTH - M - 58}" cy="33" r="5" fill="{online}" class="pulse"/>
<text x="{WIDTH - M}" y="38" text-anchor="end" class="mono" font-size="12" fill="{muted}">online</text>
<line x1="{M}" y1="54" x2="{WIDTH - M}" y2="54" stroke="{line}"/>
<g class="loadwrap">
<text x="436" y="246" class="mono fu" style="animation-delay:.05s" font-size="11" font-weight="700" letter-spacing="3px" fill="{faint}">INITIALIZING</text>
<text x="436" y="274" class="mono fu" style="animation-delay:.12s" font-size="14" fill="{text_c}">mounting workspace<tspan fill="{faint}"> ............</tspan><tspan class="fu" style="animation-delay:.5s" fill="{accent}" font-weight="700"> ok</tspan></text>
<text x="436" y="300" class="mono fu" style="animation-delay:.55s" font-size="14" fill="{text_c}">loading stack &amp; projects<tspan fill="{faint}"> ......</tspan><tspan class="fu" style="animation-delay:.9s" fill="{accent}" font-weight="700"> ok</tspan></text>
<text x="436" y="326" class="mono fu" style="animation-delay:.95s" font-size="14" fill="{text_c}">fetching github stats<tspan fill="{faint}"> .........</tspan><tspan class="fu" style="animation-delay:1.3s" font-size="14" fill="{accent}" font-weight="700"> ok</tspan></text>
<text x="436" y="358" class="mono fu" style="animation-delay:1.42s" font-size="14"><tspan fill="{accent}" font-weight="700">❯</tspan><tspan fill="{text_c}"> ready</tspan><tspan class="blink" fill="{accent}"> ▌</tspan></text>
</g>
{chr(10).join(transcript)}
<g class="fu" style="animation-delay:{INPUT_SHOW:.2f}s">
<rect x="{M}" y="{input_y}" width="{WIDTH - 2 * M}" height="56" rx="10" fill="{input_bg}" stroke="{border}"/>
<text x="{M + 18}" y="{input_y + 36}" class="mono" font-size="16" font-weight="700" fill="{accent}">❯</text>
<g class="idleWin">
<text x="{M + 52}" y="{input_y + 36}" class="mono" font-size="13" fill="{accent}"><tspan class="blink">▌</tspan></text>
</g>
<text x="{M + 52}" y="{input_y + 36}" class="mono idleStatic" font-size="13" fill="{accent}">▌</text>
{chr(10).join(typed_layers)}
</g>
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
