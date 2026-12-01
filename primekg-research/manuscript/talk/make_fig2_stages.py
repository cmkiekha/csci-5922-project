"""Render Figure 2 of the manuscript as four cumulative stages for the talk.

Usage: python make_fig2_stages.py <figures/architecture.tex> <work directory> <output directory>
The drawing is the manuscript's own source. Only the colors change, to the deck's palette, and the parts
not yet reached are drawn faintly.
"""
import subprocess
import sys
from pathlib import Path

SOURCE, WORK, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
GHOST = 0.13
lines = SOURCE.read_text().splitlines()

# line numbers (1-based) of the manuscript source, by the stage at which the part appears
STAGE = {1: [14, 15, 17, 20, 21],
         2: [16, 18, 23, 24, 25, 26, 43, 50],
         3: list(range(28, 40)) + [44, 45, 46, 47, 48, 51, 62, 63, 64, 65, 66],
         4: [40, 49, 53, 54, 55, 56, 58, 59, 60, 67, 68]}
ALWAYS = list(range(3, 13)) + [41]          # picture start, styles, shared coordinates
used = set(ALWAYS) | {n for group in STAGE.values() for n in group}
unassigned = [n for n in range(3, len(lines)) if n not in used and lines[n - 1].strip() and not lines[n - 1].lstrip().startswith("%")]
assert not unassigned, f"lines of the figure not assigned to a stage: {unassigned}"

STYLE = r"""\documentclass[border=2pt]{standalone}
\usepackage[T1]{fontenc}
\usepackage{times}
\usepackage{tikz}
\usetikzlibrary{arrows.meta,patterns,shapes.geometric}
\renewcommand{\cite}[1]{}
\definecolor{Ink}{HTML}{152D3A}\definecolor{Blue}{HTML}{0E8C73}\definecolor{Teal}{HTML}{0E8C73}
\definecolor{Amber}{HTML}{F2B705}\definecolor{Slate}{HTML}{536773}\definecolor{PaleBlue}{HTML}{E3F3EF}
\definecolor{Line}{HTML}{C9D3DD}\definecolor{PaleGray}{HTML}{E2E7EA}\definecolor{Gray}{HTML}{6F8088}
\tikzset{arr/.style={-{Latex[length=2mm]},line width=.8pt,draw=Slate}}
\begin{document}
"""

for stage in range(1, 5):
    body = [lines[n - 1] for n in ALWAYS]
    for group, numbers in STAGE.items():
        level = 1 if group <= stage else GHOST
        body.append(rf"\begin{{scope}}[opacity={level},text opacity={level}]")
        body += [lines[n - 1] for n in numbers]
        body.append(r"\end{scope}")
    body.append(r"\end{tikzpicture}")
    tex = WORK / f"fig2_stage{stage}.tex"
    tex.write_text(STYLE + "\n".join(body) + "\n\\end{document}\n")
    subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", tex.name], cwd=WORK, check=True, capture_output=True)
    subprocess.run(["pdftocairo", "-png", "-transp", "-r", "450", "-singlefile", str(tex.with_suffix(".pdf")), str(OUT / f"fig2_stage{stage}")], check=True)
    print("stage", stage, "rendered")
