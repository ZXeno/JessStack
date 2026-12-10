#!/usr/bin/env python3
"""Check the WCAG contrast of a Pele theme. Usage: check-contrast.py THEME.css [...]

Text needs 7:1 against the fill behind it. Lines, borders, and the outlines of the
classes that carry meaning need 3:1 against the diagram background.
"""
import re
import sys
from pathlib import Path

TEXT_MIN = 7.0
MUTED_MIN = 4.5
LINE_MIN = 3.0
QUIET_OUTLINES = {"note"}


def luminance(hex_color):
    h = hex_color.lstrip("#")
    channels = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    channels = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def ratio(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def parse(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    base = dict(re.findall(r"--pele-([\w-]+):\s*(#[0-9a-fA-F]{6})", css))
    shapes, texts = {}, {}
    for selectors, body in re.findall(r"([^{}]+)\{([^}]*)\}", css):
        props = dict(re.findall(r"([\w-]+):\s*(#[0-9a-fA-F]{6})", body))
        for sel in re.split(r",(?![^()]*\))", selectors):
            m = re.fullmatch(r"\s*\.pele \.(\w+) (text|:is\([^)]*\))\s*", sel)
            if m:
                (texts if m[2] == "text" else shapes).setdefault(m[1], {}).update(props)
    return base, shapes, texts


def check(path):
    base, shapes, texts = parse(Path(path).read_text())
    failures = []

    def need(label, fg, bg, minimum, fix):
        r = ratio(fg, bg)
        print(f"  {label:34} {fg} on {bg}  {r:5.2f}:1")
        if r < minimum:
            failures.append(f"{path}: {label} is {r:.2f}:1, below {minimum}:1. {fix}")

    print(path)
    bg, fg, surface = base["bg"], base["fg"], base["surface"]
    text_fix = "Move the text color away from the fill until it reaches the minimum."
    line_fix = "Move the color away from --pele-bg until it reaches the minimum."
    need("--pele-fg on --pele-bg", fg, bg, TEXT_MIN, text_fix)
    need("--pele-fg on --pele-surface", fg, surface, TEXT_MIN, text_fix)
    need("--pele-fg on --pele-surface-alt", fg, base["surface-alt"], TEXT_MIN, text_fix)
    need("--pele-muted on --pele-bg", base["muted"], bg, MUTED_MIN, text_fix)
    need("--pele-line on --pele-bg", base["line"], bg, LINE_MIN, line_fix)
    need("--pele-border on --pele-bg", base["border"], bg, LINE_MIN, line_fix)
    for name in sorted(set(shapes) | set(texts)):
        fill = shapes.get(name, {}).get("fill", surface)
        text = texts.get(name, {}).get("fill", fg)
        need(f".{name} text", text, fill, TEXT_MIN, text_fix)
        stroke = shapes.get(name, {}).get("stroke")
        if stroke and name not in QUIET_OUTLINES:
            need(f".{name} outline", stroke, bg, LINE_MIN, line_fix)
    return failures


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__.strip().splitlines()[0])
    failures = [f for path in sys.argv[1:] for f in check(path)]
    for f in failures:
        print(f"error: {f}", file=sys.stderr)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
