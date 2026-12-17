#!/usr/bin/env python3
"""Compose the existing, freshly generated GitHub stats into one profile card."""
from pathlib import Path
from decimal import Decimal
import xml.etree.ElementTree as ET
from html import escape
import re

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profile"


def stats_values(path):
    root = ET.parse(path).getroot()
    values = {}
    for node in root.iter():
        key = node.get("data-testid")
        if key in {"commits", "prs", "prs_merged", "stars", "contribs"}:
            value = "".join(node.itertext()).strip()
            if not re.fullmatch(r"[\d,.]+[kKmMbB]?", value):
                raise ValueError(f"Invalid value for {key}: {value!r}")
            values[key] = value
    expected = {"commits", "prs", "prs_merged", "stars", "contribs"}
    if values.keys() != expected:
        raise ValueError(f"Missing statistics: {expected - values.keys()}")
    return values


def language_values(path):
    rows = []
    for node in ET.parse(path).getroot().iter():
        if node.get("data-testid") != "lang-name":
            continue
        value = "".join(node.itertext()).strip()
        match = re.fullmatch(r"(.+?)\s+(\d+(?:\.\d+)?)%", value)
        if not match:
            raise ValueError(f"Invalid language statistic: {value!r}")
        name, percent = match.groups()
        p = Decimal(percent)
        if not Decimal(0) <= p <= Decimal(100):
            raise ValueError(f"Invalid percentage: {p}")
        rows.append((name, p))
    if not rows or not Decimal("99.5") <= sum(p for _, p in rows) <= Decimal("100.5"):
        raise ValueError("Language percentages are missing or do not sum to approximately 100")
    rows.sort(key=lambda row: row[1], reverse=True)
    selected = rows[:4]
    remainder = max(Decimal(0), Decimal(100) - sum(p for _, p in selected))
    if remainder >= Decimal("0.01") and len(rows) > 4:
        selected.append(("Other", remainder))
    return selected


THEMES = {
    "light": {
        "bg": "#F8FAFC", "border": "#DCE5EC", "text": "#172C3D",
        "muted": "#516675", "accent": "#24638D", "line": "#D9E3EA",
        "track": "#E7EDF1", "colors": ["#356D9B", "#65A3AE", "#A2B9CE", "#A482BC", "#D2DBE3"],
    },
    "dark": {
        "bg": "#121A23", "border": "#303F4D", "text": "#E5EDF3",
        "muted": "#A9BBCB", "accent": "#9FCAE8", "line": "#30404D",
        "track": "#253440", "colors": ["#659FCC", "#72B5B8", "#A4BFD7", "#B798D1", "#566777"],
    }
}

def svg(stats, languages, theme):
    t = THEMES[theme]
    units = [
        ("COMMITS", stats["commits"]),
        ("PULL REQUESTS", stats["prs"]),
        ("MERGED PRs", stats["prs_merged"]),
        ("STARS EARNED", stats["stars"]),
    ]
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 238" width="900" height="238" role="img" aria-labelledby="title desc">',
        '<title id="title">GitHub activity overview</title>',
        f'<desc id="desc">{escape(", ".join(f"{label}: {value}" for label,value in units))}; {escape(stats["contribs"])} repositories contributed to in the last year; repository language distribution: {escape(", ".join(f"{name} {percent}%" for name,percent in languages))}.</desc>',
        '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif}.num{font-weight:650;font-variant-numeric:tabular-nums}.label{font-weight:650;letter-spacing:.8px}</style>',
        f'<rect x=".5" y=".5" width="899" height="237" rx="15" fill="{t["bg"]}" stroke="{t["border"]}"/>',
        f'<path d="M26 24H54" stroke="{t["accent"]}" stroke-width="3" stroke-linecap="round"/>',
        f'<text x="66" y="29" font-size="13" class="label" fill="{t["muted"]}">DEVELOPMENT OVERVIEW</text>',
        f'<text x="874" y="29" text-anchor="end" font-size="12" fill="{t["muted"]}">{escape(stats["contribs"])} repositories contributed to · past year</text>',
        f'<line x1="26" x2="874" y1="46" y2="46" stroke="{t["line"]}"/>',
    ]
    for idx, (label, value) in enumerate(units):
        x = 26 + idx * 218
        if idx:
            parts.append(f'<line x1="{x-15}" x2="{x-15}" y1="64" y2="111" stroke="{t["line"]}"/>')
        size = 36 if len(value) <= 6 else 27
        parts.extend([
            f'<text x="{x}" y="72" class="label" font-size="11" fill="{t["muted"]}">{label}</text>',
            f'<text x="{x}" y="108" font-size="{size}" class="num" fill="{t["text"]}">{escape(value)}</text>',
        ])
    parts.extend([
        f'<line x1="26" x2="874" y1="125" y2="125" stroke="{t["line"]}"/>',
        f'<text x="26" y="146" font-size="13" class="label" fill="{t["text"]}">LANGUAGE FOOTPRINT</text>',
        f'<text x="874" y="146" text-anchor="end" font-size="11.5" fill="{t["muted"]}">Share of repository languages by code size</text>',
        '<defs><clipPath id="language-track"><rect x="26" y="160" width="848" height="14" rx="7"/></clipPath></defs>',
        f'<rect x="26" y="160" width="848" height="14" rx="7" fill="{t["track"]}"/>',
        '<g clip-path="url(#language-track)">',
    ])
    total = sum(p for _,p in languages)
    x = Decimal(26)
    for i, (_, percent) in enumerate(languages):
        width = Decimal(848) * percent / total
        parts.append(f'<rect x="{x:.3f}" y="160" width="{width:.3f}" height="14" fill="{t["colors"][i]}"/>')
        x += width
    parts.append('</g>')
    for i,(name,percent) in enumerate(languages):
        # Fixed, read-friendly columns. Full values remain in the accessible description.
        x=26+i*174
        shown=name if len(name)<=17 else name[:16]+"…"
        parts.extend([
            f'<circle cx="{x+4}" cy="196" r="4" fill="{t["colors"][i]}"/>',
            f'<text x="{x+14}" y="200" font-size="12" fill="{t["muted"]}">{escape(shown)}</text>',
            f'<text x="{x+14}" y="220" font-size="14" font-weight="600" fill="{t["text"]}">{percent:.2f}%</text>',
        ])
    parts.append('</svg>')
    return "\n".join(parts) + "\n"


def main():
    stats = stats_values(PROFILE / "stats-light.svg")
    langs = language_values(PROFILE / "languages-light.svg")
    for theme in THEMES:
        result = svg(stats, langs, theme)
        ET.fromstring(result)
        (PROFILE / f"activity-{theme}.svg").write_text(result, encoding="utf-8")


if __name__ == "__main__":
    main()
