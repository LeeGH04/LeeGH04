"""Count the code written in the past year and draw each language's share.

Run by hand where `gh` is signed in, because the daily job cannot read every repository:
    python3 scripts/draw_languages.py

Lines added in the past year are counted over the account's own repositories. Generated files and
bundled libraries are left out. Only the percentages are printed or saved, never a repository name.
The pictures go to assets/, and the part of README.md between the two markers is rewritten.
"""

import re
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
START, END = "<!-- languages -->", "<!-- /languages -->"
SHOWN = 4
LANGUAGES = {
    "Python": [".py"],
    "TypeScript": [".ts", ".tsx", ".mts"],
    "Dart": [".dart"],
    "Vue": [".vue"],
    "Svelte": [".svelte"],
    "JavaScript": [".js", ".jsx", ".mjs", ".cjs"],
    "HTML": [".html"],
    "CSS": [".css", ".scss"],
    "SQL": [".sql"],
    "Shell": [".sh"],
    "PowerShell": [".ps1"],
    "Java": [".java"],
    "Kotlin": [".kt"],
    "Swift": [".swift"],
    "C/C++": [".c", ".cc", ".cpp", ".h"],
    "C#": [".cs"],
    "Go": [".go"],
    "Rust": [".rs"],
}
BY_SUFFIX = {suffix: name for name, suffixes in LANGUAGES.items() for suffix in suffixes}
SKIPPED = re.compile(
    r"(^|/)(node_modules|vendor|third_party|dist|build|static|generated|\.?venv|site-packages|Pods|\.dart_tool"
    r"|fixtures|snapshots?|\.claude|\.serena)/"
    r"|\.min\.(js|css)$|\.(g|freezed|drift)\.dart$|\.gen\.ts$|\.d\.ts$|_pb2(_grpc)?\.py$|(^|/)schema_v\d+\.dart$"
)
COLORS = {  # chosen to read on both the light and the dark theme
    "Python": "#4584b6",
    "TypeScript": "#3f85d6",
    "Dart": "#00a9a2",
    "Vue": "#41b883",
    "JavaScript": "#d4b72c",
    "HTML": "#e34c26",
    "CSS": "#8f67bd",
    "Svelte": "#ff5a2b",
}
OTHER, GRAY = "기타", "#8b949e"
TEXT = {"light": ("#1f2328", "#59636e"), "dark": ("#f0f6fc", "#9198a1")}
TEXT_WIDTHS = {"Python": 48, "TypeScript": 74, "Dart": 29, "Vue": 26, "JavaScript": 69, OTHER: 27}
FONT = "-apple-system,BlinkMacSystemFont,Segoe UI,Noto Sans,Noto Sans KR,Helvetica,Arial,sans-serif"


def run(*command: str) -> str:
    return subprocess.run(command, capture_output=True, text=True, errors="replace", check=True).stdout


def lines_added(repository: str, folder: str, since: str) -> Counter:
    path = f"{folder}/{repository.replace('/', '__')}.git"
    run("gh", "repo", "clone", repository, path, "--", "--quiet", "--bare")
    log = run(
        "git", "-C", path, "log", "--all", "--no-merges", f"--since={since}", "--numstat", "--format=@%at|%an|%s"
    )
    totals, seen, counting = Counter(), set(), False
    for line in log.splitlines():
        if line.startswith("@"):  # a commit that was rebased shows up twice; count it once
            counting = line not in seen and "[bot]" not in line.split("|")[1]
            seen.add(line)
        elif counting and line.count("\t") >= 2:
            added, _, name = line.split("\t", 2)
            name = re.sub(r"\{.*? => (.*?)\}", r"\1", name).split(" => ")[-1].replace("//", "/")
            language = BY_SUFFIX.get(Path(name).suffix.lower())
            if added != "-" and language and not SKIPPED.search(name):
                totals[language] += int(added)
    return totals


def count() -> Counter:
    since = (datetime.now(UTC) - timedelta(days=365)).strftime("%Y-%m-%d")
    listed = run(
        "gh", "repo", "list", "--source", "--limit", "500", "--json", "nameWithOwner,pushedAt",
        "--jq", f'.[] | select(.pushedAt >= "{since}") | .nameWithOwner',
    )  # fmt: skip
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(8) as pool:
        return sum(pool.map(lambda name: lines_added(name, folder, since), listed.split()), Counter())


def shares(totals: Counter) -> list[tuple[str, int]]:
    """Whole percentages that add up to 100. What is not shown by name goes to the last entry."""
    everything = sum(totals.values())
    named = [(name, round(lines * 100 / everything)) for name, lines in totals.most_common(SHOWN)]
    return [*named, (OTHER, 100 - sum(percent for _, percent in named))]


def svg(width: int, height: int, shapes: list[str], more: str = "") -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}"{more}>{"".join(shapes)}</svg>\n'


def bar(parts: list[tuple[str, int]]) -> str:
    width, height, gap = 1000, 10, 4
    room, x, shapes = width - gap * (len(parts) - 1), 0.0, []
    for name, percent in parts:
        size = room * percent / 100
        shapes.append(f'<rect x="{x:.1f}" width="{size:.1f}" height="{height}" fill="{COLORS.get(name, GRAY)}"/>')
        x += size + gap
    return svg(width, height, shapes, ' preserveAspectRatio="none"')  # keeps its height on a narrow screen


def label(name: str, percent: int, theme: str) -> str:
    """Dot, name and number in one picture, so a narrow screen never splits them over two lines."""
    strong, soft = TEXT[theme]
    width = 14 + TEXT_WIDTHS.get(name, 9 * len(name)) + 5 + 30 + 14
    shapes = [
        f'<circle cx="4" cy="11" r="4" fill="{COLORS.get(name, GRAY)}"/>',
        f'<text x="14" y="16" fill="{strong}">{name}<tspan dx="5" fill="{soft}">{percent}%</tspan></text>',
    ]
    return svg(width, 22, shapes, f' width="{width}" height="22" font-family="{FONT}" font-size="14"')


def main() -> None:
    parts = shares(count())
    for old in ASSETS.glob("language*.svg"):
        old.unlink()
    ASSETS.mkdir(exist_ok=True)
    (ASSETS / "languages.svg").write_text(bar(parts), encoding="utf-8")
    labels = []
    for i, (name, percent) in enumerate(parts, 1):
        for theme in TEXT:
            (ASSETS / f"language-{i}-{theme}.svg").write_text(label(name, percent, theme), encoding="utf-8")
        labels.append(
            f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/language-{i}-dark.svg">'
            f'<img src="assets/language-{i}-light.svg" alt="{name} {percent}%"></picture>'
        )
    picture = '<img src="assets/languages.svg" width="100%" height="10" alt="지난 1년 동안 쓴 코드의 언어 비율">'
    block = f"<p>{picture}</p>\n\n<p>\n" + "\n".join(labels) + "\n</p>"
    readme = ROOT / "README.md"
    before, rest = readme.read_text(encoding="utf-8").split(START)
    readme.write_text(f"{before}{START}\n{block}\n{END}{rest.split(END)[1]}", encoding="utf-8")
    print(", ".join(f"{name} {percent}%" for name, percent in parts))


if __name__ == "__main__":
    main()
