"""Build the revised docs/Design.pdf: the five original pages followed by a three-page addendum.

Pages 1-5 are taken from a PDF that carries the original pages (with a status strip and one corrected word).
The addendum is written here as HTML, printed with headless Chrome and appended with qpdf.
Usage: python build_design_pdf.py PAGES_1_TO_5.pdf OUTCOME.json OUT.pdf
OUTCOME.json holds the checks of the revised package: tests, strict_rows, strict_mismatches, replay_rows,
replay_mismatches, minutes.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

base, outcome, out = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3])
o = outcome

CSS = """
@page { size: A4; margin: 15mm 16mm 14mm 16mm; }
* { box-sizing: border-box; }
body { margin: 0; font: 9.4pt/1.45 Inter, "Helvetica Neue", Arial, sans-serif; color: #0b0b0b; font-feature-settings: "tnum" 1; }
.page { page-break-after: always; position: relative; min-height: 262mm; }
.page:last-child { page-break-after: auto; }
.strip { font-size: 7.4pt; letter-spacing: .08em; text-transform: uppercase; color: #2a78d6; font-weight: 700; margin-bottom: 7pt; }
h2 { font-size: 15pt; margin: 0 0 6pt; letter-spacing: -0.01em; }
h2 .n { color: #2a78d6; margin-right: 7pt; }
p { margin: 0 0 6.5pt; }
.lede { color: #52514e; }
table { width: 100%; border-collapse: collapse; margin: 6pt 0 9pt; font-size: 8.7pt; }
th { text-align: left; font-size: 7.2pt; letter-spacing: .06em; text-transform: uppercase; color: #8a8984; font-weight: 600; padding: 4pt 8pt 4pt 0; border-bottom: 1pt solid #2a78d6; }
td { padding: 5pt 8pt 5pt 0; border-bottom: .6pt solid #e6e5e0; vertical-align: top; }
td b { font-weight: 650; }
.q { color: #52514e; display: block; }
.note { font-size: 8pt; color: #52514e; }
code { font: 8.4pt ui-monospace, "DejaVu Sans Mono", monospace; background: #f3f2ef; padding: 0 2pt; border-radius: 2pt; }
.foot { position: absolute; bottom: 0; left: 0; right: 0; font-size: 7.4pt; color: #8a8984; display: flex; justify-content: space-between; border-top: .6pt solid #e6e5e0; padding-top: 4pt; }
"""


def page(number: int, body: str) -> str:
    return (f'<div class="page"><div class="strip">Update · 22 November 2026 · after version 1.0</div>{body}'
            f'<div class="foot"><span>PrimeKG Pathway Completion · additions to the version 1.0 design</span><span>{number}</span></div></div>')


findings = """
<h2><span class="n">9</span>Findings after version 1.0</h2>
<p class="lede">Pages 1–5 are the design as of version 1.0. Since then the cross-fitting rule was tightened and two components were added. All results on this page are from the 746 training pathways, out of fold, under the stricter rule.</p>
<p><b>The current system.</b> Two fixed rules select 256 proteins; the fine-tuned MOTIF network and a small scorer that also reads explicit path evidence order them; 20 are reported. Recall@20 is <b>46.14%</b> on hard input and <b>49.75%</b> on clean input.</p>
<table>
<tr><th style="width:25%">Study and question</th><th style="width:27%">Result (points, 95% interval)</th><th>Decision</th></tr>
<tr><td><b>P26, stricter rerun</b><span class="q">Does the network still help when held-out records are deleted?</span></td><td>+6.03 [+5.23, +6.81] over learned rules (+6.30 before)</td><td>Yes. Every level is about one point lower and no conclusion changes. The stricter rule is kept.</td></tr>
<tr><td><b>P27a</b><span class="q">Does explicit path evidence help?</span></td><td>+1.03 [+0.72, +1.41] hard; +0.53 [+0.22, +0.88] clean</td><td>Adopted: eight kinds of short path, counted for each supplied protein. With the evidence given to the wrong candidates the same scorer adds −0.01 [−0.09, +0.07].</td></tr>
<tr><td><b>P27b</b><span class="q">Is the evidence better inside the network?</span></td><td>−0.08 [−0.20, +0.05] against adding it at the end</td><td>Not adopted. This was the next step named on page 5; the simpler form is kept.</td></tr>
<tr><td><b>P28</b><span class="q">Do the cited records matter?</span></td><td>94% of promoted predictions leave the top 20 after three deletions, against 14% for matched records</td><td>The explanation kept is a prediction's heaviest on-path records. This shows what the model used, not a biological mechanism.</td></tr>
<tr><td><b>P29</b><span class="q">A network over the evidence records?</span></td><td>+0.14 [−0.03, +0.31], reduced training budget</td><td>Not adopted; a same-sized summary model did as well. Unresolved, not a null.</td></tr>
<tr><td><b>P30</b><span class="q">A small trained retriever?</span></td><td>−4.94 [−6.30, −3.54] points of hidden members on the list</td><td>The rules are kept. A graph-network retriever has not been tested.</td></tr>
<tr><td><b>P31</b><span class="q">A wider list; refit the scorer?</span></td><td>Wider list +0.46 [+0.24, +0.71] hard, +0.57 [+0.26, +0.94] clean; refit −0.01 [−0.15, +0.13]</td><td>256 candidates kept with the scorer unchanged. This revises "no expansion" on page 5: the earlier test used encoder and rule scorers, not the full system.</td></tr>
</table>
<p><b>Where recall is lost now.</b> The most any system could score is 79.35%, because many pathways have more than 20 hidden members. A perfect ordering of the 256-candidate list would reach 63.68%; the system reaches 46.14%. So 15.7 points are lost because members are not on the list and 17.5 in ordering it. These are upper bounds, not gains a model is certain to find.</p>
<p><b>Do not compare unlike totals.</b> The 48.85% on page 1 is version 1.0 on 134 development pathways. The 46.14% here is cross-fitted on 746 training pathways under the stricter rule. They are different evaluations, not a decline; the current system has not been scored on development pathways. The two 45.68% figures (MOTIF plus rules under the original rule; with path evidence under the stricter rule) coincide by chance.</p>
<p class="note">Decision rule from P27a on, declared before each experiment: the paired 95% interval above zero on hard input and no loss beyond half a point on clean input. Intervals are not adjusted for the number of experiments run on these pathways, and their calibration is still to be settled before the reserved-pathway confirmation.</p>
"""

alignment = f"""
<h2><span class="n">10</span>What changed in the code, and how it was checked</h2>
<p class="lede">The compact layout is kept. Version 1.0 is preserved unchanged beside this package as <code>alsayed_original/</code>; the changes below were made inside its modules.</p>
<table>
<tr><th style="width:17%">Topic</th><th style="width:35%">Version 1.0</th><th>This package</th></tr>
<tr><td><b>Membership masking</b></td><td>The query's overlap group is removed. Other pathways of a held-out fold stay in the graph during training and scoring: 2,342 to 6,582 records per query, median 4,115.</td><td><code>config.STRICT</code> (default): every pathway of the held-out fold or folds is removed as well, before retrieval, query graphs, path evidence and training. Rows are rebuilt for each of 15 held-out sets. <code>STRICT = False</code> replays version 1.0.</td></tr>
<tr><td><b>Final scorer</b></td><td>Combiner over the MOTIF, vote and walk scores (⑦).</td><td>Arm <code>motif_rules_evidence</code>: the same inputs plus eight kinds of path for each supplied protein (<code>evidence.py</code>), fitted with the combiner's recipe and nesting.</td></tr>
<tr><td><b>Candidate list</b></td><td>Union of two top-64 lists, about 115 candidates (④).</td><td>Arm <code>motif_rules_evidence_256</code>: the rules' ordering (the better of a protein's two ranks) cut at 256 (<code>retrieval.wide_pool</code>). A larger <code>POOL_PER_RULE</code> does not give this list.</td></tr>
<tr><td><b>Comparison with recorded results</b></td><td>Rows present in both tables were compared.</td><td>Every recorded query must be present exactly once; missing or duplicated rows fail.</td></tr>
<tr><td><b>Development evaluation</b></td><td>Part of <code>all</code>.</td><td>Part of the version 1.0 replay only. The current system has not been scored on development pathways.</td></tr>
<tr><td><b>Reserved set</b></td><td>125 pathways, never scored.</td><td>Unchanged. They form 94 overlap groups (page 5 said "125 groups"). Splits are 746 / 134 / 125 pathways in 436 / 93 / 94 groups.</td></tr>
</table>
<p><b>Checks completed.</b></p>
<table>
<tr><th style="width:52%">Check</th><th>Result</th></tr>
<tr><td>Version 1.0 as received: tests, recorded rows against the project's committed rows, and the whole pipeline from scratch on a separate machine</td><td>8 of 8 tests; 62,664 of 62,664 training rows and 7,236 of 7,236 comparable development rows identical; from scratch, all 62,664 training hit counts reproduced</td></tr>
<tr><td>This package, strict rule, everything refitted from scratch (90 fine-tuning runs, 15 held-out sets), against the per-query results of the original experiments</td><td>{o['strict_sentence']}</td></tr>
<tr><td>This package with <code>STRICT = False</code>, against the version 1.0 recorded rows</td><td>{o['replay_sentence']}</td></tr>
<tr><td>Software tests</td><td>{o['tests']}</td></tr>
</table>
<p><b>Not done.</b> No development or reserved pathway was scored for this update. The experiments that were not adopted (P27b, P29, P30, the P31 refit) and the deletion test (P28) were not moved into the package; their code and per-query results stay in the project repository under <code>primekg-research/primekg_project/pilots/</code>.</p>
<p class="note">Run time of <code>python -m pathway_completion all</code> under the strict rule: about {o['minutes']} minutes on two cores, against 21 for version 1.0. The row cache is built and discarded one held-out set at a time, so it stays near one gigabyte.</p>
"""

p32 = """
<h2><span class="n">11</span>Next: learn where to search and how to order</h2>
<p class="lede">P32 asks whether a graph network that learns how evidence travels through the whole graph improves the final 20 answers, and in which role. The reference is the current system (P31-B).</p>
<p><b>The architectural idea.</b> Path evidence (P27a) counts eight fixed kinds of short path. A query-conditioned graph network generalises this: it starts a signal at the five supplied proteins, passes it through the permitted graph with a learned transformation for each kind of relation, and returns a score for every protein. Its output is used as a correction to the rules' ordering. The correction starts at zero, so before training the candidate list is exactly the rules' list; the network's internal weights are initialised normally and remain trainable. This family of models is established (NBFNet, A*Net); the contribution would be the tested combination with rule-guided search and typed evidence under this evaluation.</p>
<p><b>How it learns.</b> Recorded members are hidden in training queries and the network is rewarded for scoring them above comparison proteins, including difficult ones near the edge of the list and members the rules miss. Comparison proteins are unrecorded, not verified non-members. The strict rule and the grouped folds apply to everything the network sees.</p>
<table>
<tr><th style="width:24%">Arm</th><th style="width:30%">Candidate list</th><th>Final ordering</th></tr>
<tr><td>Reference (P31-B)</td><td>Rules, 256</td><td>Frozen path-evidence scorer</td></tr>
<tr><td><b>Primary: complete procedure</b></td><td>Rules plus learned correction, 256</td><td>Scorer refitted with the network's score as one more input</td></tr>
<tr><td>Secondary: selection only</td><td>Rules plus learned correction, 256</td><td>Frozen path-evidence scorer</td></tr>
<tr><td>Secondary: ordering only</td><td>Rules, 256</td><td>Scorer refitted with the network's score as one more input</td></tr>
</table>
<p>One trained network serves all three uses, so that a difference between arms is a difference in where its score is used. The complete procedure is primary because P31 showed that members added to the list are rarely reported unless the ranker can also recognise them: of the newly listed members, 9.9% reached the top 20. The two single-role arms say where a gain comes from.</p>
<p><b>Controls.</b> A non-graph model of comparable size, given the rule scores and the P27a path counts with the same loss, sampling and budget, tests whether message passing adds to counting paths. P31's refitted scorer (−0.01 against the frozen one) is the control for refitting without new information. Scores fed to a refitted scorer are nested out-of-fold predictions.</p>
<p><b>Decision.</b> Primary outcome: paired Recall@20 of the complete procedure against P31-B on the same five folds, three seeds and four input draws, hard input, with the clean-input safeguard. Also reported: list coverage, the list's ceiling, gained and lost predictions by identity, seed variation and cost. The training budget is chosen on inner validation and fixed, with the interval method, before any outer-fold result is read.</p>
<p><b>Compute.</b> One training step of a network of this family on the whole graph (15,727 nodes, 487,160 directed edges) takes 1.0 to 1.4 seconds on two CPU cores, which puts the 15 to 45 networks the design needs at days. P32 needs a GPU or a many-core machine, and its own timing gate there.</p>
<p><b>After P32:</b> settle the interval's calibration, choose the complete procedure, then score the 125 reserved pathways once.</p>
<p class="note">Sources: the project repository's CURRENT_FINDINGS.md, experiment register and P26–P31 result notes; per-query rows in results/recorded/. Pages 6–8 were drafted by an OpenAI assistant and by Claude (Anthropic) for Carol Kiekhaefer and revised after the checks on page 7; the research team is responsible for the scientific claims.</p>
"""

html = f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>PrimeKG Pathway Completion — Design, additions</title><style>{CSS}</style></head><body>{page(6, findings)}{page(7, alignment)}{page(8, p32)}</body></html>'
with tempfile.TemporaryDirectory() as tmp:
    src, add = Path(tmp) / "addendum.html", Path(tmp) / "addendum.pdf"
    src.write_text(html, encoding="utf-8")
    subprocess.run(["google-chrome", "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={add}", src.as_uri()], check=True, capture_output=True)
    subprocess.run(["qpdf", "--empty", "--pages", str(base), "1-5", str(add), "1-z", "--", str(out)], check=True)
print("written", out)
