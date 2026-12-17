#!/usr/bin/env python3
"""Generate Strata Core from six years of GitHub contribution-calendar totals.

Adapted from beydemirfurkan/awesome-github-profile's CC0 Strata Core:
https://beydemirfurkan.github.io/awesome-github-profile/#strata-core
"""
import argparse
import datetime as dt
import json
import math
import os
from pathlib import Path
from html import escape
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "profile/contribution-years.json"
SVG = ROOT / "profile/strata-core.svg"
COLORS = ["#e07a3f", "#c25f45", "#9a6552", "#7a4f59", "#594559", "#3a3448"]
BG, INK, MUTED = "#14100c", "#f0e6da", "#b6a493"
X0, X1, TOP, BOT = 70, 770, 94, 357
WIDTH, HEIGHT = 1000, 420
QUERY = """
query ($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { totalContributions }
    }
  }
}
"""


def fetch_years(login):
    token = os.environ["GH_TOKEN"]
    now = dt.datetime.now(dt.timezone.utc)
    rows = []
    for year in range(now.year, now.year - 6, -1):
        start = dt.datetime(year, 1, 1, tzinfo=dt.timezone.utc)
        end = min(now, dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc))
        variables = {"login": login, "from": start.isoformat(), "to": end.isoformat()}
        request = Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": QUERY, "variables": variables}).encode(),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                     "Accept": "application/vnd.github+json", "User-Agent": "strata-core-generator"},
        )
        with urlopen(request, timeout=30) as response:
            payload = json.load(response)
        if payload.get("errors"):
            raise RuntimeError(f"GitHub GraphQL returned errors for {year}")
        count = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
        if type(count) is not int or count < 0:
            raise ValueError(f"Invalid contribution count for {year}")
        rows.append({"year": year, "contributions": count})
    return {"as_of": now.date().isoformat(), "metric": "github_profile_contributions", "years": rows}


def validated(data):
    as_of = dt.date.fromisoformat(data["as_of"])
    rows = data["years"]
    if data.get("metric") != "github_profile_contributions" or len(rows) != 6:
        raise ValueError("Expected six annual contribution-calendar totals")
    for i, row in enumerate(rows):
        if row["year"] != as_of.year - i or type(row["contributions"]) is not int or row["contributions"] < 0:
            raise ValueError("Invalid annual contribution data")
    return as_of, rows


# Shared, smoothly tapered contacts preserve ordering even for almost-zero beds.
def ripple(x):
    f = (x - X0) / (X1 - X0)
    return 4.1 * math.sin(2 * math.pi * (3 * f)) + 1.7 * math.sin(2 * math.pi * (7 * f))


def contact(y):
    amplitude = math.sin(math.pi * (y - TOP) / (BOT - TOP))
    n = 56
    return [(X0 + (X1 - X0) * i / n, y + amplitude * ripple(X0 + (X1 - X0) * i / n))
            for i in range(n + 1)]


def polyline(points):
    return " ".join(f"{x:.2f},{y:.3f}" for x, y in points)


def layer_path(upper, lower):
    return "M" + " L".join(f"{x:.2f} {y:.3f}" for x, y in upper + list(reversed(lower))) + " Z"


def render(data):
    as_of, rows = validated(data)
    total = sum(row["contributions"] for row in rows)
    bounds = [float(TOP)]
    for row in rows:
        bounds.append(bounds[-1] + (BOT - TOP) * row["contributions"] / total if total else bounds[-1])
    if total:
        bounds[-1] = float(BOT)
    contacts = [contact(b) for b in bounds]
    # A monotone mapping guarantees that even extremely thin beds never cross.
    for upper, lower in zip(contacts, contacts[1:]):
        assert all(y1 <= y2 + 1e-7 for (_, y1), (_, y2) in zip(upper, lower))
    mid = [(a + b) / 2 for a, b in zip(bounds, bounds[1:])]
    labels = [max(TOP + 14, mid[0])]
    for center in mid[1:]:
        labels.append(max(center, labels[-1] + 40))
    labels[-1] = min(labels[-1], BOT - 13)
    for i in range(4, -1, -1):
        labels[i] = min(labels[i], labels[i + 1] - 40)
    assert labels[0] >= TOP + 4
    desc = "; ".join(f'{r["year"]}: {r["contributions"]} contributions' for r in rows)
    S = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img" aria-labelledby="title desc">',
        '<!-- Adapted from Strata Core (CC0), beydemirfurkan/awesome-github-profile. -->',
        '<title id="title">Core sample — GitHub contribution history</title>',
        f'<desc id="desc">{escape(desc)}. Total {total} contributions, as of {as_of.isoformat()}. Each layer thickness is proportional to annual contribution count.</desc>',
        '<defs>',
    ]
    if total:
        for i, (a, b) in enumerate(zip(contacts, contacts[1:])):
            path = layer_path(a, b)
            S += [
                f'<clipPath id="bed{i}"><path d="{path}"/></clipPath>',
                f'<filter id="grain{i}" x="0" y="0" width="100%" height="100%">',
                f'<feTurbulence type="fractalNoise" baseFrequency="{.46 + i*.15:.2f}" numOctaves="3" seed="{7+i}" result="n"/>',
                '<feColorMatrix in="n" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 .29 0"/>',
                '</filter>',
            ]
    S += [
        '</defs>',
        f'<rect width="{WIDTH}" height="{HEIGHT}" rx="5" fill="{BG}"/>',
        f'<g font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" fill="{INK}">',
        '<text x="70" y="45" font-size="28" font-weight="700">Core sample</text>',
        f'<text x="70" y="69" font-size="12" letter-spacing="1.7" fill="{MUTED}">XIAODONG WANG · {rows[-1]["year"]}–{rows[0]["year"]} · THICKNESS = CONTRIBUTION SHARE</text>',
        f'<text x="950" y="42" font-size="28" font-weight="700" text-anchor="end">{total:,}</text>',
        f'<text x="950" y="66" font-size="11" letter-spacing="1.5" text-anchor="end" fill="{MUTED}">CONTRIBUTIONS TOTAL</text>',
        '</g>',
        '<g font-family="ui-monospace,Menlo,Consolas,monospace" font-size="11">',
    ]
    if total:
        # Generate a useful cumulative count scale, rather than fictional metres.
        magnitude = 10 ** math.floor(math.log10(max(1, total / 5)))
        step = next((v * magnitude for v in (1,2,5,10) if v*magnitude >= total/6), magnitude*10)
        for t in range(0, total + 1, int(step)):
            y = TOP + (BOT - TOP)*t/total
            S += [f'<line x1="57" y1="{y:.2f}" x2="65" y2="{y:.2f}" stroke="{MUTED}" opacity=".7"/>',
                  f'<text x="51" y="{y+4:.2f}" fill="{MUTED}" text-anchor="end">{t:,}</text>']
        for i, (a,b,row) in enumerate(zip(contacts, contacts[1:], rows)):
            if not row["contributions"]:
                continue
            S += [
                f'<path d="{layer_path(a,b)}" fill="{COLORS[i]}"/>',
                f'<g clip-path="url(#bed{i})"><rect x="{X0}" y="{TOP}" width="{X1-X0}" height="{BOT-TOP}" fill="#000" filter="url(#grain{i})" opacity=".55"/></g>',
            ]
        # Draw subtle boundaries, skipping very thin layers to avoid obscuring them.
        for i, c in enumerate(contacts[1:-1],1):
            if min(bounds[i]-bounds[i-1],bounds[i+1]-bounds[i]) >= 1.5:
                S.append(f'<polyline points="{polyline(c)}" fill="none" stroke="{INK}" stroke-width=".35" opacity=".25"/>')
    else:
        S.append(f'<rect x="{X0}" y="{TOP}" width="{X1-X0}" height="{BOT-TOP}" fill="#241c16"/>')
    S += [f'<rect x="{X0}" y="{TOP}" width="{X1-X0}" height="{BOT-TOP}" fill="none" stroke="{INK}" opacity=".32"/>']
    for i, (m, y, row) in enumerate(zip(mid, labels, rows)):
        count = row["contributions"]
        S += [
            f'<path d="M{X1} {m:.2f} H785 L806 {y-5:.2f} H814" fill="none" stroke="{MUTED}" stroke-width=".8" opacity=".75"/>',
            f'<rect x="819" y="{y-12:.2f}" width="8" height="8" rx="1" fill="{COLORS[i]}" stroke="{MUTED}" stroke-width=".3"/>',
            f'<text x="835" y="{y-4:.2f}" fill="{INK}" font-size="15" font-weight="700">{row["year"]}{" · YTD" if i==0 else ""}</text>',
            f'<text x="835" y="{y+12:.2f}" fill="{MUTED}" font-size="11.5">{count:,} contribution{"s" if count != 1 else ""}</text>',
        ]
    S += [
        f'<line x1="70" x2="950" y1="382" y2="382" stroke="#3d3028"/>',
        f'<text x="70" y="403" fill="{MUTED}" font-size="10" letter-spacing=".9">CUMULATIVE CONTRIBUTIONS · OLDEST AT THE BOTTOM</text>',
        f'<text x="950" y="403" text-anchor="end" fill="{MUTED}" font-size="10" letter-spacing=".9">GITHUB PROFILE · {as_of.isoformat()}</text>',
        '</g>', '</svg>',
    ]
    return "\n".join(S)+"\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", metavar="GITHUB_LOGIN")
    opts = parser.parse_args()
    data = fetch_years(opts.refresh) if opts.refresh else json.loads(DATA.read_text())
    output = render(data)
    ET.fromstring(output)
    if opts.refresh:
        DATA.write_text(json.dumps(data, indent=2)+"\n")
    SVG.write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
