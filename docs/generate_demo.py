# ruff: noqa: E501
"""Capture real smart-file-organizer output and render it as docs/demo.svg (and docs/demo.txt).

The script builds a small throwaway sample in a temporary directory, runs the
installed CLI against it, and writes the transcript exactly as printed. Nothing
in the transcript is typed by hand. Run it from a checkout with the project
installed:

    python docs/generate_demo.py
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
TITLE = "smart-file-organizer: preview, organize, undo"
DESCRIPTION = "Actual CLI output: a dry-run preview of sorting five files by type, the real run with an undo manifest, and the undo."

# (shell command shown in the demo, whether a non-zero exit is expected)
COMMANDS = [
    ("organize Downloads --by type --dry-run --verbose", False),
    ("organize Downloads --by type --manifest moves.jsonl", False),
    ("organize --undo moves.jsonl", False),
]


# Files from the sample directory that are copied next to demo.svg
ARTIFACTS: list = []


def setup(work: Path) -> None:
    """Create the sample files the commands run against."""
    downloads = work / "Downloads"
    downloads.mkdir()
    for name in ["report.pdf", "notes.txt", "photo.jpg", "song.mp3", "backup.zip"]:
        (downloads / name).write_text("sample\n", encoding="utf-8")


def display_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def color(line: str) -> str:
    if line.startswith("$ "):
        return "#7dd3fc"
    if line.startswith("[exit "):
        return "#94a3b8"
    if "\u2705" in line:
        return "#86efac"
    if "\u274c" in line or line.lower().startswith("error"):
        return "#fda4af"
    return "#e2e8f0"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "docs")
    args = parser.parse_args()

    base = Path(tempfile.mkdtemp(prefix="demo-"))
    work = base / "demo"
    work.mkdir()
    try:
        setup(work)
        env = dict(os.environ, COLUMNS="100", NO_COLOR="1", TERM="dumb", PYTHONUTF8="1")
        env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
        lines = []
        for command, may_fail in COMMANDS:
            lines.append("$ " + command)
            result = subprocess.run(
                command,
                shell=True,
                cwd=work,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            if result.stderr.strip() or (result.returncode and not may_fail):
                raise RuntimeError(
                    "Unexpected result for %r: exit=%s stderr=%r"
                    % (command, result.returncode, result.stderr)
                )
            out = result.stdout.replace(str(work), "~/demo").replace("\\", "/")
            lines.extend(out.rstrip("\n").splitlines())
            if result.returncode:
                lines.append("[exit %d]" % result.returncode)
            lines.append("")
        while lines and not lines[-1]:
            lines.pop()
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for name, target in ARTIFACTS:
            shutil.copyfile(work / name, args.output_dir / target)
    finally:
        shutil.rmtree(base, ignore_errors=True)

    width = max(760, 56 + 9 * max(display_width(line) for line in lines))
    height = 84 + 23 * len(lines)
    body = [
        '<text x="28" y="{}" fill="{}">{}</text>'.format(80 + index * 23, color(line), escape(line))
        for index, line in enumerate(lines)
    ]
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">
<title id="title">{title}</title>
<desc id="desc">{desc}</desc>
<rect width="{width}" height="{height}" rx="16" fill="#0f172a"/>
<text x="28" y="36" fill="#94a3b8" font-family="sans-serif" font-size="16">{header}</text>
<path d="M28 53 H{right}" stroke="#334155"/>
<g font-family="DejaVu Sans Mono, Menlo, Consolas, monospace" font-size="14" xml:space="preserve">
{body}
</g>
</svg>
""".format(
        width=width,
        height=height,
        right=width - 28,
        body="\n".join(body),
        title=escape(TITLE),
        desc=escape(DESCRIPTION),
        header=escape(TITLE.upper()),
    )
    (args.output_dir / "demo.svg").write_text(svg, encoding="utf-8")
    (args.output_dir / "demo.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Rendered demo.svg and demo.txt from actual CLI output in %s." % args.output_dir)


if __name__ == "__main__":
    main()
