#!/usr/bin/env python3
"""Builds assets/activity-dark.svg and assets/activity-light.svg from live GitHub data.

Runs daily from .github/workflows/activity-card.yml. Uses the GitHub GraphQL API,
so it needs a token in GITHUB_TOKEN. Run with --mock to render sample data locally.
"""
import datetime as dt
import json
import os
import random
import sys
import urllib.request
from xml.sax.saxutils import escape as esc

LOGIN = os.environ.get("GH_LOGIN", "JosephThomass")
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "assets")

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"
ACCENT = "#F97316"
THEMES = {
    "dark":  dict(fg="#F0F6FC", muted="#8B949E", line="#30363D", empty="#161B22",
                  levels=["#161B22", "#5A2A0E", "#9A4511", "#D45E14", "#F97316"]),
    "light": dict(fg="#1F2328", muted="#656D76", line="#D0D7DE", empty="#EFF2F5",
                  levels=["#EFF2F5", "#FED7AA", "#FDBA74", "#FB923C", "#F97316"]),
}
LEVEL_INDEX = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
               "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel weekday } }
      }
      commitContributionsByRepository(maxRepositories: 6) {
        repository { name isPrivate }
        contributions { totalCount }
      }
    }
  }
}"""


def fetch():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "activity-card"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if "errors" in body:
        sys.exit(json.dumps(body["errors"], indent=2))
    return body["data"]["user"]["contributionsCollection"]


def mock():
    random.seed(4)
    today = dt.date(2026, 12, 15)
    start = today - dt.timedelta(days=364 + (today.weekday() + 1) % 7)
    weeks, week = [], []
    d = start
    while d <= today:
        c = random.choice([0] * 9 + [1, 2, 3, 5, 9])
        lvl = "NONE" if c == 0 else ["FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"][min(3, c // 3)]
        week.append({"date": d.isoformat(), "contributionCount": c, "contributionLevel": lvl,
                     "weekday": (d.weekday() + 1) % 7})
        if len(week) == 7:
            weeks.append({"contributionDays": week}); week = []
        d += dt.timedelta(days=1)
    if week:
        weeks.append({"contributionDays": week})
    total = sum(x["contributionCount"] for w in weeks for x in w["contributionDays"])
    return {"totalCommitContributions": 244, "totalPullRequestContributions": 33,
            "totalPullRequestReviewContributions": 0, "totalIssueContributions": 0,
            "contributionCalendar": {"totalContributions": total, "weeks": weeks},
            "commitContributionsByRepository": [
                {"repository": {"name": "goroamwith", "isPrivate": False}, "contributions": {"totalCount": 120}},
                {"repository": {"name": "autonomous-job-agent", "isPrivate": False}, "contributions": {"totalCount": 64}},
                {"repository": {"name": "volowander-api", "isPrivate": False}, "contributions": {"totalCount": 31}}]}


def streaks(days):
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current = 0
    i = len(counts) - 1
    if i >= 0 and counts[i] == 0:  # today not counted yet: start from yesterday
        i -= 1
    while i >= 0 and counts[i]:
        current += 1
        i -= 1
    return current, longest


def plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def render(data, t, updated):
    cal = data["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    total = cal["totalContributions"]
    current, longest = streaks(days)
    best = max(days, key=lambda d: d["contributionCount"]) if days else None
    active = sum(1 for d in days if d["contributionCount"])

    W = 900
    pitch, cell = 16.3, 12.4
    gx, gy = 34, 170
    p = []

    # header
    p.append(f'<g class="rise"><rect x="0" y="24" width="28" height="3" fill="{ACCENT}"/>'
             f'<text x="42" y="30" class="mono muted" font-size="12.5" letter-spacing="3">CONTRIBUTIONS  ·  LAST 12 MONTHS</text>'
             f'<text x="{W-2}" y="30" text-anchor="end" class="mono muted" font-size="11.5" letter-spacing="1.5">UPDATED {esc(updated.upper())}</text></g>')
    p.append(f'<g class="rise" style="animation-delay:.1s"><text x="0" y="96" class="fg" font-size="54" font-weight="700" letter-spacing="-2">{total:,}</text>'
             f'<text x="0" y="124" class="muted" font-size="15">contributions in the last year</text></g>')

    stats = [("Current streak", plural(current, "day")),
             ("Longest streak", plural(longest, "day")),
             ("Active days", f"{active}"),
             ("Best day", f"{best['contributionCount']}" if best else "0")]
    sub = {"Best day": (dt.date.fromisoformat(best["date"]).strftime("%d %b %Y") if best and best["contributionCount"] else "")}
    sx0, sw = 330, 142.5
    for i, (label, value) in enumerate(stats):
        x = sx0 + i * sw
        p.append(f'<g class="rise" style="animation-delay:{.15+i*.08:.2f}s">'
                 f'<line x1="{x}" y1="58" x2="{x}" y2="124" stroke="{t["line"]}"/>'
                 f'<text x="{x+16}" y="74" class="mono muted" font-size="10.5" letter-spacing="1.5">{esc(label.upper())}</text>'
                 f'<text x="{x+16}" y="104" class="fg" font-size="24" font-weight="600" letter-spacing="-0.5">{esc(value)}</text>'
                 + (f'<text x="{x+16}" y="122" class="muted" font-size="11.5">{esc(sub[label])}</text>' if sub.get(label) else "")
                 + '</g>')

    # month labels
    last_month = None
    for wi, w in enumerate(weeks):
        first = w["contributionDays"][0]
        m = dt.date.fromisoformat(first["date"]).month
        if m != last_month and dt.date.fromisoformat(first["date"]).day <= 7 or wi == 0:
            if wi < len(weeks) - 2:
                p.append(f'<text x="{gx + wi*pitch}" y="{gy-10}" class="muted" font-size="11">'
                         f'{dt.date.fromisoformat(first["date"]).strftime("%b")}</text>')
            last_month = m
    for wd, name in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        p.append(f'<text x="0" y="{gy + wd*pitch + cell-2}" class="muted" font-size="10.5">{name}</text>')

    # heatmap
    today_str = days[-1]["date"] if days else ""
    for wi, w in enumerate(weeks):
        for d in w["contributionDays"]:
            lvl = LEVEL_INDEX.get(d["contributionLevel"], 0)
            x = gx + wi * pitch
            y = gy + d["weekday"] * pitch
            title = f'{d["contributionCount"]} contributions on {d["date"]}'
            p.append(f'<rect class="c" style="animation-delay:{wi*0.014:.3f}s" x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="2.6" '
                     f'fill="{t["levels"][lvl]}"><title>{title}</title></rect>')
            if d["date"] == today_str:
                p.append(f'<rect x="{x-2:.1f}" y="{y-2:.1f}" width="{cell+4}" height="{cell+4}" rx="4" fill="none" stroke="{ACCENT}" stroke-width="1.3">'
                         f'<animate attributeName="opacity" values="1;.2;1" dur="2s" repeatCount="indefinite"/></rect>')

    # legend
    ly = gy + 7 * pitch + 18
    lx = W - 5 * 16 - 36
    p.append(f'<text x="{lx-8}" y="{ly+10}" text-anchor="end" class="muted" font-size="11">Less</text>')
    for i, c in enumerate(t["levels"]):
        p.append(f'<rect x="{lx + i*16}" y="{ly}" width="12" height="12" rx="2.5" fill="{c}"/>')
    p.append(f'<text x="{lx + 5*16 + 4}" y="{ly+10}" class="muted" font-size="11">More</text>')

    # bottom: activity mix + most active repos
    by = ly + 40
    p.append(f'<line x1="0" y1="{by}" x2="{W}" y2="{by}" stroke="{t["line"]}"/>')
    mix = [("Commits", data["totalCommitContributions"]),
           ("Pull requests", data["totalPullRequestContributions"]),
           ("Code reviews", data["totalPullRequestReviewContributions"]),
           ("Issues", data["totalIssueContributions"])]
    mix_total = sum(v for _, v in mix) or 1
    p.append(f'<text x="0" y="{by+34}" class="mono muted" font-size="11" letter-spacing="2">ACTIVITY MIX</text>')
    for i, (label, v) in enumerate(mix):
        y = by + 60 + i * 24
        pct = round(100 * v / mix_total)
        p.append(f'<text x="0" y="{y}" class="fg" font-size="13">{label}</text>'
                 f'<rect x="110" y="{y-9}" width="260" height="6" rx="3" fill="{t["empty"]}"/>'
                 f'<rect class="bar" x="110" y="{y-9}" width="{max(0.01, 260*pct/100):.1f}" height="6" rx="3" fill="{ACCENT}"/>'
                 f'<text x="{110+260+12}" y="{y}" class="mono muted" font-size="11.5">{pct}%</text>')

    repos = [r for r in data["commitContributionsByRepository"]
             if not r["repository"]["isPrivate"] and r["repository"]["name"].lower() != LOGIN.lower()][:3]
    rx = 470
    p.append(f'<text x="{rx}" y="{by+34}" class="mono muted" font-size="11" letter-spacing="2">MOST ACTIVE IN</text>')
    top = max([r["contributions"]["totalCount"] for r in repos] or [1])
    for i, r in enumerate(repos):
        y = by + 60 + i * 30
        n = r["contributions"]["totalCount"]
        name = r["repository"]["name"]
        p.append(f'<text x="{rx}" y="{y}" class="fg" font-size="13.5" font-weight="500">{esc(name)}</text>'
                 f'<text x="{W-2}" y="{y}" text-anchor="end" class="mono muted" font-size="11.5">{plural(n, "commit")}</text>'
                 f'<rect x="{rx}" y="{y+7}" width="{W-rx-2}" height="2" rx="1" fill="{t["empty"]}"/>'
                 f'<rect class="bar" x="{rx}" y="{y+7}" width="{(W-rx-2)*n/top:.1f}" height="2" rx="1" fill="{ACCENT}"/>')
    if not repos:
        p.append(f'<text x="{rx}" y="{by+60}" class="muted" font-size="13">No public commits yet</text>')

    H = by + 60 + 3 * 24 + 22
    css = f"""
  text {{ font-family: {FONT}; }} .mono {{ font-family: {MONO}; }}
  .fg {{ fill: {t['fg']}; }} .muted {{ fill: {t['muted']}; }}
  .rise {{ opacity: 0; animation: rise .8s cubic-bezier(.2,.7,.2,1) forwards; }}
  .c {{ opacity: 0; animation: pop .45s ease-out forwards; }}
  .bar {{ transform-box: fill-box; transform-origin: left; animation: grow 1.2s cubic-bezier(.2,.7,.2,1) .6s both; }}
  @keyframes rise {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
  @keyframes pop {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
  @keyframes grow {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}"""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'<title>{total} GitHub contributions in the last year</title><style>{css}</style>'
            + "".join(p) + "</svg>")


def main():
    data = mock() if "--mock" in sys.argv else fetch()
    updated = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%d %b %Y")
    os.makedirs(OUT_DIR, exist_ok=True)
    for mode, t in THEMES.items():
        with open(os.path.join(OUT_DIR, f"activity-{mode}.svg"), "w") as f:
            f.write(render(data, t, updated))
    print("total:", data["contributionCalendar"]["totalContributions"])


if __name__ == "__main__":
    main()
