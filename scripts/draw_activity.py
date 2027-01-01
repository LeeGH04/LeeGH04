"""Draw the past year's weekly activity as two small SVG files, one per GitHub theme.

Usage: GITHUB_TOKEN=... python3 scripts/draw_activity.py LeeGH04 dist
Only weekly totals are read. No repository names are requested.
"""

import json
import os
import sys
import urllib.request
from pathlib import Path

WIDTH, HEIGHT, GAP = 848, 96, 4
THEMES = {
    "light": {"bar": "#818b98", "now": "#0969da", "base": "#d1d9e0"},
    "dark": {"bar": "#656c76", "now": "#4493f8", "base": "#3d444d"},
}
QUERY = """query($login: String!) {
  user(login: $login) {
    contributionsCollection { contributionCalendar { weeks { contributionDays { contributionCount } } } }
  }
}"""


def weekly_totals(login: str, token: str) -> list[int]:
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        raise SystemExit(f"GitHub refused the query: {body['errors']}")
    weeks = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    totals = [sum(day["contributionCount"] for day in week["contributionDays"]) for week in weeks]
    if not any(totals):  # keep yesterday's picture instead of publishing an empty one
        raise SystemExit("No activity came back, so nothing was drawn")
    return totals


def draw(totals: list[int], colors: dict[str, str]) -> str:
    step = (WIDTH + GAP) / len(totals)
    room, top = HEIGHT - 2, max(totals)
    bars = []
    for i, total in enumerate(totals):
        height = max(2, round(total / top * room, 1))
        kind = ' class="now"' if i == len(totals) - 1 else ""
        bars.append(
            f'<rect{kind} x="{i * step:.2f}" y="{room - height:.1f}" width="{step - GAP:.2f}" '
            f'height="{height}" rx="1"/>'
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}">
<style>
rect{{fill:{colors["bar"]}}}
.now{{fill:{colors["now"]}}}
</style>
{chr(10).join(bars)}
<path d="M0 {HEIGHT - 0.5}H{WIDTH}" stroke="{colors["base"]}"/>
</svg>
"""


def main() -> None:
    login, out = sys.argv[1], Path(sys.argv[2])
    totals = weekly_totals(login, os.environ["GITHUB_TOKEN"])
    out.mkdir(parents=True, exist_ok=True)
    for theme, colors in THEMES.items():
        (out / f"activity-{theme}.svg").write_text(draw(totals, colors), encoding="utf-8")
    print(f"{len(totals)} weeks drawn")


if __name__ == "__main__":
    main()
