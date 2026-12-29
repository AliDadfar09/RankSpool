"""Capture the real offline CLI run as a self-contained, script-free README terminal."""

import subprocess
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "docs/assets/rankspool-demo.svg"


def record():
    trace = subprocess.check_output(
        [sys.executable, "-m", "rankspool", "demo"], cwd=ROOT, text=True, encoding="utf-8"
    ).splitlines()
    if len(trace) != 6 or any(len(line) > 60 for line in trace):
        raise ValueError("Check the terminal layout before updating the recorded demo")
    return trace


def render(trace):
    # Re-time the capture for reading. All rows remain visible without CSS animation.
    rows = []
    for index, line in enumerate(trace):
        color = "#75e4b4" if index == 5 else "#a9b9cf" if index == 0 else "#ebf0f8"
        rows.append(f'<text class="r{index}" x="55" y="{175+44*index}" fill="{color}">'
                    f'{escape(line)}</text>')
    motion = "\n".join(
        f".r{i} {{animation: reveal .26s ease-out {0.35+i*0.42:.2f}s backwards}}"
        for i in range(len(trace))
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 450" width="1040" height="450"
     role="img" aria-labelledby="t d">
<title id="t">RankSpool offline demo</title>
<desc id="d">Package verification, installation, activation and rollback of a sample adapter.</desc>
<style>
text {{font: 25px 'SFMono-Regular', Consolas, 'Liberation Mono', monospace}}
@media (prefers-reduced-motion: no-preference) {{
@keyframes reveal {{from {{opacity:0}} to {{opacity:1}}}}
{motion}
}}
</style>
<rect width="1040" height="450" rx="22" fill="#111924"/>
<g fill="none" stroke="#ff935d" stroke-width="3" transform="translate(51 15) rotate(-24 18 18)">
<ellipse cx="18" cy="10" rx="13" ry="5"/>
<path d="M5 16q13 10 26 0M5 22q13 10 26 0M5 28q13 10 26 0" stroke-linecap="round"/>
</g>
<text x="102" y="42" fill="#ffffff" style="font: bold 23px system-ui,sans-serif">RankSpool</text>
<text x="981" y="41" fill="#a9b9cf" text-anchor="end" style="font-size:18px">CLI  /  LOCAL</text>
<path d="M0 66H1040" stroke="#2d3a4b"/>
<text x="55" y="116" fill="#ff935d">$ <tspan fill="#ffffff">python3 -m rankspool demo</tspan></text>
{chr(10).join(rows)}
</svg>
"""


if __name__ == "__main__":
    TARGET.write_text(render(record()), encoding="utf-8")
