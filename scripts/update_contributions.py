#!/usr/bin/env python3
"""Refresh the blueprint profile hero with the last-365-days contribution count.

Source: grubersjoe/github-contributions-api, which exposes public GitHub
contribution-calendar totals. The workflow runs daily; GitHub READMEs cannot
execute JavaScript or fetch JSON themselves.
"""
from __future__ import annotations

import json
import math
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
BASE_PATH = ASSETS / "profile-hero-base.png"
OUTPUT_PATH = ASSETS / "profile-hero.gif"
USERNAME = "inzamamulhuda5"
API_URL = f"https://github-contributions-api.jogruber.de/v4/{USERNAME}?y=last"
FRAME_COUNT = 12
FRAME_DURATION_MS = 180


def get_contribution_count() -> int:
    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "inzamamulhuda5-profile-readme/1.0", "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))

    totals = payload.get("total", {})
    if not isinstance(totals, dict):
        raise ValueError("Contribution API returned an unexpected 'total' object")

    # The API documents `y=last` as the previous rolling year and may expose
    # the value under 'lastYear'. Fall back to summing the returned daily data.
    value = totals.get("lastYear")
    if value is None and totals:
        value = sum(int(item) for item in totals.values())
    if value is None:
        contributions = payload.get("contributions", [])
        if not isinstance(contributions, list):
            raise ValueError("Contribution API returned an unexpected contributions list")
        value = sum(int(day.get("count", 0)) for day in contributions)

    count = int(value)
    if count < 0:
        raise ValueError("Contribution count cannot be negative")
    return count


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/usr/share/fonts/truetype/liberation2/LiberationMono-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation2/LiberationMono-Regular.ttf",
        ]
    )
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def render_frame(base: Image.Image, count: int, frame_index: int) -> Image.Image:
    image = base.copy().convert("RGB")
    draw = ImageDraw.Draw(image)

    # Animated orbital sweep around the same blueprint portrait.
    # The static original sweep is removed from the base image, so only one
    # blue arc is visible at a time.
    cx, cy, radius = 1058, 190, 111
    span = 54
    start = 90 + (360 * frame_index / FRAME_COUNT)
    end = start + span
    bbox = (cx - radius, cy - radius, cx + radius, cy + radius)
    draw.arc(bbox, start=start, end=end, fill=(35, 101, 190), width=3)
    end_angle = math.radians(end)
    dot_x = cx + radius * math.cos(end_angle)
    dot_y = cy + radius * math.sin(end_angle)
    dot_r = 4.2
    draw.ellipse((dot_x - dot_r, dot_y - dot_r, dot_x + dot_r, dot_y + dot_r), fill=(35, 101, 190))

    # The number is refreshed by this script on each scheduled GitHub Action.
    label_font = load_font(11, bold=False)
    number_font = load_font(25, bold=True)
    suffix_font = load_font(11, bold=True)
    draw.text((969, 360), "TOTAL CONTRIBUTIONS", font=label_font, fill=(91, 111, 132))
    number_text = f"{count:,}"
    draw.text((969, 383), number_text, font=number_font, fill=(17, 42, 70))
    number_width = draw.textbbox((969, 383), number_text, font=number_font)[2] - 969
    draw.text((977 + number_width, 393), "LAST 365 DAYS", font=suffix_font, fill=(38, 105, 157))

    return image


def main() -> int:
    if not BASE_PATH.exists():
        raise FileNotFoundError(f"Missing source artwork: {BASE_PATH}")

    # An initial fallback is 48, matching the contribution count shown in the
    # user's supplied GitHub profile screenshot. API data replaces it on run.
    count = int(os.environ.get("INITIAL_CONTRIBUTIONS", "48"))
    try:
        count = get_contribution_count()
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as error:
        print(f"Warning: contribution API unavailable; keeping fallback count {count}: {error}", file=sys.stderr)

    base = Image.open(BASE_PATH).convert("RGB")
    frames = [render_frame(base, count, index).convert("P", palette=Image.Palette.ADAPTIVE, colors=128) for index in range(FRAME_COUNT)]
    frames[0].save(
        OUTPUT_PATH,
        save_all=True,
        append_images=frames[1:],
        duration=FRAME_DURATION_MS,
        loop=0,
        optimize=True,
        disposal=1,
    )
    print(f"Updated {OUTPUT_PATH.relative_to(ROOT)}: {count:,} contributions in the last 365 days")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
