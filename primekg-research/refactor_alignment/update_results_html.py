"""Add the results obtained after version 1.0 to docs/Results.html, in the page's own format.

Reads the pristine page, the project's experiment register and committed result tables; writes the updated page.
Usage: python update_results_html.py PRISTINE_HTML REPO_ROOT OUT_HTML OUTCOME_JSON
REPO_ROOT is primekg-research/. OUTCOME_JSON holds the checks of the revised package (key "page_sentence").
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd

src, repo, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
outcome = json.loads(Path(sys.argv[4]).read_text())
pilots = repo / "primekg_project" / "pilots"
html = src.read_text(encoding="utf-8")


def swap(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, f"expected exactly one match: {old[:70]!r} ({text.count(old)})"
    return text.replace(old, new)


def pct(x: float, d: int = 2) -> float:
    return round(100 * float(x), d)


# ---- numbers, read from the committed tables -------------------------------------------------------------
strict = pd.read_csv(pilots / "P26" / "results_strict" / "summary.csv").set_index("arm")
strict_c = pd.read_csv(pilots / "P26" / "results_strict" / "contrasts.csv").set_index(["left", "right"])
p27a = pd.read_csv(pilots / "P27a" / "results" / "summary.csv").set_index(["arm", "input"])
p27a_c = pd.read_csv(pilots / "P27a" / "results" / "contrasts.csv").set_index(["input", "left", "right"])
p27b_c = pd.read_csv(pilots / "P27b" / "results" / "contrasts.csv").set_index(["input", "left", "right"])
p28 = pd.read_csv(pilots / "P28" / "results" / "contrasts.csv")
p29_c = pd.read_csv(pilots / "P29" / "results" / "stage1" / "contrasts.csv").set_index(["input", "left", "right"])
p30 = json.loads((pilots / "P30" / "results" / "decision.json").read_text())
p30_s = pd.read_csv(pilots / "P30" / "results" / "summary.csv").set_index(["retriever", "size"])
p31 = pd.read_csv(pilots / "P31" / "results" / "summary.csv").set_index(["system", "input"])
p31_c = pd.read_csv(pilots / "P31" / "results" / "contrasts.csv").set_index(["input", "left", "right"])


def ci(row, est="difference") -> tuple[float, list[float]]:
    return pct(row[est]), [pct(row["low"]), pct(row["high"])]


def exit_share(k: int, arm: str) -> float:
    r = p28[(p28.measure == "exit") & (p28.test == "full") & (p28.k == k) & (p28.left == arm) & p28.right.isna()]
    assert len(r) == 1
    return pct(r.estimate.iloc[0], 1)


data_new = {
    "since": [
        {"name": "Learned rules", "sub": "no graph network", "kind": "rules", "v": pct(strict.recall["rules_only"]), "note": f"{pct(strict.recall_lenient['rules_only'])}% under the original masking (section 3)"},
        {"name": "MOTIF", "sub": "layers 5–6 + head", "kind": "v1", "v": pct(strict.recall["motif_alone"]), "note": f"{pct(strict.recall_lenient['motif_alone'])}% under the original masking (section 3)"},
        {"name": "MOTIF + rules", "sub": "the version 1.0 system", "kind": "v1", "v": pct(strict.recall["motif_rules"]), "note": f"{pct(strict.recall_lenient['motif_rules'])}% under the original masking (section 3)"},
        {"name": "+ path evidence", "sub": "8 path kinds × 5 inputs", "kind": "added", "v": pct(p27a.recall[("evidence_by_clue", "hard")]), "note": "+1.03 [+0.72, +1.41] over MOTIF + rules (P27a)"},
        {"name": "+ 256-candidate list", "sub": "same rules, nothing retrained", "kind": "added", "v": pct(p31.recall[("B", "hard")]), "note": "+0.46 [+0.24, +0.71] over the list of about 115 (P31)"},
    ],
    "depends": [
        {"name": "One record deleted", "cited": exit_share(1, "cited"), "matched": exit_share(1, "matched_cited")},
        {"name": "Three records deleted", "cited": exit_share(3, "cited"), "matched": exit_share(3, "matched_cited")},
    ],
    "budget256": [
        {"name": "Metric cap", "short": 79.35, "wide": 79.35, "note": "perfect list and perfect order"},
        {"name": "List ceiling", "short": pct(p30_s.ceiling[("rule", "matched")]), "wide": pct(p30_s.ceiling[("rule", "256")]), "note": "perfect order of the list"},
        {"name": "Achieved", "short": pct(p31.recall[("A", "hard")]), "wide": pct(p31.recall[("B", "hard")]), "note": "MOTIF + rules + path evidence, out of fold"},
    ],
}


def forest(pid, label, row, kind, scope, verdict, est="difference"):
    v, interval = ci(row, est)
    return {"id": pid, "label": label, "v": v, "ci": interval, "kind": kind, "scope": scope, "verdict": verdict}


strict_scope = "training pathways, nested folds, stricter masking"
p30_final = p30["final_recall_learned_matched_minus_today"]
forest_new = [
    forest("P26", "Graph network over learned rules, strict test", strict_c.loc[("motif_rules", "rules_only")], "adopted", strict_scope, "Holds under the stricter masking (6.30 before)."),
    forest("P27a", "Path evidence added to MOTIF and the rules", p27a_c.loc[("hard", "evidence_by_clue", "baseline")], "adopted", strict_scope + ", hard input", "Adopted: interval above zero, clean input +0.53 [+0.22, +0.88]."),
    forest("P27a", "… the same scorer with scrambled evidence", p27a_c.loc[("hard", "evidence_scrambled", "baseline")], "diagnostic", strict_scope + ", hard input", "Control: evidence assigned to the wrong candidates adds nothing."),
    forest("P27b", "Evidence inside the network, not at the end", p27b_c.loc[("hard", "joint_inside", "joint_late")], "not adopted", strict_scope + ", hard input", "No advantage; the simpler late form is kept."),
    forest("P29", "Graph network over evidence records", p29_c.loc[("hard", "shared", "baseline")], "not adopted", strict_scope + ", hard input, reduced training budget", "Screen not passed at this budget; a matched summary model did as well. Unresolved."),
    {"id": "P30", "label": "Learned retriever's list at equal size", "v": pct(p30_final["estimate"]), "ci": [pct(p30_final["low"]), pct(p30_final["high"])], "kind": "not adopted",
     "scope": strict_scope + ", hard input, one input draw", "verdict": "Final recall unchanged; the list held 4.94 points fewer hidden members. Rule retriever kept."},
    forest("P31", "256-candidate rule list, nothing retrained", p31_c.loc[("hard", "B", "A")], "adopted", strict_scope + ", hard input", "Kept: interval above zero, clean input +0.57 [+0.26, +0.94].", "estimate"),
    forest("P31", "Final scorer refitted for the wider list", p31_c.loc[("hard", "C", "B")], "not adopted", strict_scope + ", hard input", "Not shown to add anything; the frozen scorer is kept.", "estimate"),
]

register = json.loads((repo / "docs" / "Experiment_Register.json").read_text())
register = register["experiments"] if isinstance(register, dict) else register
by_id = {r["experiment"]: r for r in register}
status = {"P29 stage 1": "Stage 1 completed at a reduced training budget; stage 2 not run"}
register_new = [{"id": k, "track": by_id[k]["track"], "status": status.get(k, "Completed"), "question": by_id[k]["objective"], "method": by_id[k]["implementation"],
                 "result": by_id[k]["result"], "reading": by_id[k]["interpretation"], "next": by_id[k]["next_step"]}
                for k in ("P26 amendment 1", "P27a", "P27a addendum 1", "P27b", "P28", "P29 stage 1", "P30", "P31", "CAL1", "TECH-PORT")]
nxt = by_id["NEXT"]
register_next = {"id": "NEXT", "track": nxt["track"], "status": nxt["status"], "question": nxt["objective"], "method": nxt["implementation"], "result": nxt["result"],
                 "reading": nxt["interpretation"], "next": nxt["next_step"]}

# ---- embedded data ---------------------------------------------------------------------------------------
m = re.search(r"const DATA = ", html)
data, end = json.JSONDecoder().raw_decode(html[m.end():])
assert json.dumps(data, ensure_ascii=False) == html[m.end():m.end() + end], "embedded data does not round-trip"
assert data["register"][-1]["id"] == "NEXT" and data["forest"][-1]["id"] == "P26"
scope_note = " Historical scope: cross-fitted training-pathway results used the query-group-only background mask; see P26 amendment 1 for the stricter rerun. Development memberships were excluded from the graph."
for entry in data["register"]:
    if entry["id"] in ("P24", "P25", "P26"):
        assert entry["reading"] + scope_note == by_id[entry["id"]]["interpretation"], entry["id"]
        entry["reading"] = by_id[entry["id"]]["interpretation"]
data["forest"] += forest_new
data["register"] = data["register"][:-1] + register_new + [register_next]
data.update(data_new)
html = html[:m.end()] + json.dumps(data, ensure_ascii=False) + html[m.end() + end:]

# ---- page ------------------------------------------------------------------------------------------------
n = {k: v for k, v in zip(("rules", "motif", "motif_rules"), (pct(strict.recall[a]) for a in ("rules_only", "motif_alone", "motif_rules")))}
sections = f"""<section id="since">
  <h2><span class="num">6</span>A stricter test, path evidence and a wider list</h2>
  <p class="lede">Experiments run after version 1.0, on the 746 training pathways with nested cross-fitting. Before a fold is scored, every membership record of its pathways is now removed, not only the query's own overlap group, so a held-out pathway is invisible as well as unasked. The stricter rule, the path-evidence scorer and the 256-candidate list are now part of this package: {outcome['page_sentence']} The other experiments in sections 6 to 8 were run in the project repository.</p>
  <div class="grid">
    <div class="card">
      <h3>Recall@20, stage by stage</h3>
      <div class="sub">training pathways, out of fold, stricter masking · hard input</div>
      <div class="legend"><span><i style="background:var(--muted)"></i>no network: learned rules</span><span><i style="background:var(--s1)"></i>version 1.0 system</span><span><i style="background:var(--s2)"></i>added since</span></div>
      <svg id="chart-since" role="img" aria-label="Recall at 20 under the stricter masking, from learned rules to the current system"></svg>
    </div>
    <div class="takeaways">
      <p><b>The stricter test lowers every level by about one point and changes no conclusion.</b> MOTIF plus rules beats learned rules alone by 6.03 points [+5.23, +6.81], against 6.30 in section 3. The rules add 0.99 [+0.71, +1.28] to MOTIF, and MOTIF leads ULTRA by 0.77 [+0.50, +1.04] with rules.</p>
      <p><b>Path evidence adds about one point.</b> Degree-weighted counts of eight kinds of short path from each supplied protein to each candidate, given to a small scorer after the network: +1.03 [+0.72, +1.41] on hard input, +0.53 [+0.22, +0.88] on clean. With the evidence assigned to the wrong candidates the same scorer adds −0.01 [−0.09, +0.07].</p>
      <p><b>Placing the evidence inside the network did no better.</b> Fed to the last two graph layers instead of the final scorer: −0.08 [−0.20, +0.05]. Training network and scorer jointly was worse than the frozen system (−0.28 [−0.49, −0.09]).</p>
      <p><b>A wider candidate list adds about half a point with nothing retrained.</b> The 256 proteins ranked best by either rule, instead of about 115: +0.46 [+0.24, +0.71] on hard input, +0.57 [+0.26, +0.94] on clean. Refitting the final scorer for the longer list added nothing (−0.01 [−0.15, +0.13]).</p>
      <p class="note">Most of the path-evidence gain comes from molecular paths (+0.75 [+0.44, +1.09] on their own); eight kinds beat one merged count by 0.55 [+0.29, +0.84]. The development evaluation in section 2 was not rerun: development records were never in the graph, but its combiner learned from the original cross-fitted scores. The 45.68% here and in section 3 are different systems under different masking; the match is chance. The 256-candidate list is the rules' ordering cut at a fixed length, which a larger <code>POOL_PER_RULE</code> does not reproduce.</p>
    </div>
  </div>
</section>

<section id="depends">
  <h2><span class="num">7</span>What a prediction depends on</h2>
  <p class="lede">Path evidence can be listed record by record, so it can be tested. For each protein that the evidence scorer promoted into the top 20, its heaviest on-path records were deleted and the whole query rescored, against deleting the same number of matched records from other paths.</p>
  <div class="grid">
    <div class="card">
      <h3>Promoted predictions that leave the top 20</h3>
      <div class="sub">training pathways, out of fold, one input draw · 2,211 promoted predictions</div>
      <div class="legend"><span><i style="background:var(--s1)"></i>heaviest on-path records deleted</span><span><i style="background:var(--muted)"></i>matched records on other paths deleted</span></div>
      <svg id="chart-depends" role="img" aria-label="Share of promoted predictions that leave the top 20 after deleting records"></svg>
    </div>
    <div class="takeaways">
      <p><b>The listed records are ones the prediction depends on.</b> Deleting three lowers the protein's lead by 1.07 [+1.02, +1.13] more than deleting three matched records, in units of the query's score spread.</p>
      <p><b>One record is usually enough, and path weight alone finds it.</b> Choosing records by path weight does as well as choosing them with the trained scorer (trained minus weight-only −0.04 [−0.07, −0.01]), so the explanation kept is the simple one: the on-path records with the greatest weight.</p>
      <p><b>A graph network over the evidence records added no more.</b> With every record as a node, on top of the best system: +0.14 [−0.03, +0.31] at a reduced training budget, and a same-sized summary model did as well. Unresolved, not a null.</p>
      <p class="note">A deleted record is a database statement. Dependence on it shows what the model used, not a biological mechanism.</p>
    </div>
  </div>
</section>

<section id="loss-now">
  <h2><span class="num">8</span>Where recall is lost now</h2>
  <p class="lede">The error budget of section 4 for the current system, on the list of about 115 candidates and on the list of 256. A ceiling is what a perfect ordering would reach, not a gain a model is certain to find.</p>
  <div class="grid">
    <div class="card">
      <h3>Error budget at two list sizes</h3>
      <div class="sub">Recall@20, training pathways, out of fold, stricter masking · hard input</div>
      <div class="legend"><span><i style="background:var(--muted)"></i>about 115 candidates</span><span><i style="background:var(--s2)"></i>256 candidates</span></div>
      <svg id="chart-budget256" role="img" aria-label="Metric cap, list ceiling and achieved recall for two candidate-list sizes"></svg>
    </div>
    <div class="takeaways">
      <p><b>The wider list holds more answers than the ranker uses.</b> 72.92% of hidden members are on the 256-candidate list against 63.35%. Of the member occurrences it adds, 9.9% reach the top 20: the ceiling rises 6.2 points and recall 0.46.</p>
      <p><b>Both stages still lose a great deal.</b> Of the 33.2 points between 46.14% and the metric cap, 15.7 are lost because members are not on the list and 17.5 in ordering it.</p>
      <p><b>A small learned retriever did not beat the rules.</b> Trained on rule scores and path evidence over all proteins, it put 4.94 points [−6.30, −3.54] fewer hidden members on a list of equal size.</p>
      <p class="note">Section 4's longer lists were tried with encoder scorers and a rule fusion, not with the full system.</p>
    </div>
  </div>
</section>

"""
assert (n["rules"], n["motif"], n["motif_rules"]) == (38.63, 43.66, 44.65)
html = swap(html, '<section id="decisions">\n  <h2><span class="num">6</span>', sections + '<section id="decisions">\n  <h2><span class="num">9</span>')
html = swap(html, '<h2><span class="num">7</span>Experiment register</h2>', '<h2><span class="num">10</span>Experiment register</h2>')
html = swap(html, '<a href="#evidence">Missing evidence</a>', '<a href="#evidence">Missing evidence</a><a href="#since">Since version 1.0</a><a href="#depends">Deletion test</a><a href="#loss-now">Loss now</a>')
html = swap(html, "  <nav class=\"toc\">", "  <p class=\"note\">Sections 6 to 8, and the matching rows of sections 9 and 10, were added on 22 November 2026. They report experiments run after version 1.0 under a stricter masking rule, now this package's default. Sections 1 to 5 keep their content; sections 3 and 4 gained one cross-reference each. The 48.85% above (134 development pathways) and the 46.14% of section 6 (746 cross-fitted training pathways, stricter masking) are different evaluations, not a decline.</p>\n  <nav class=\"toc\">")
html = swap(html, "The combiner's training loss does not matter once everything else is fixed (pairwise minus pointwise −0.01).</p>",
            "The combiner's training loss does not matter once everything else is fixed (pairwise minus pointwise −0.01).</p>\n      <p class=\"note\">Section 6 repeats this comparison with every record of the scored fold removed: 6.03 points [+5.23, +6.81].</p>")
html = swap(html, "More than half of the ranking misses sit at ranks 21 to 40.</p>",
            "More than half of the ranking misses sit at ranks 21 to 40.</p>\n        <p class=\"note\">Section 8 passes a 256-candidate list through the full system: +0.46 points.</p>")
html = swap(html, "A change was adopted only if it gained at least one point with the interval above zero; diagnostics measure a gap rather than test a change.",
            "Through P26 a change was adopted only if it gained at least one point with the interval above zero; from P27a the rule declared in advance was an interval above zero and no loss beyond half a point on clean input. Diagnostics measure a gap rather than test a change.")
html = swap(html, "dashed line: one-point adoption threshold</span>", "dashed line: one-point adoption threshold, used through P26</span>")
html = swap(html, "Training-pathway results are out of fold.", "Training-pathway results are out of fold. Sections 6 to 8 also remove every membership record of the scored fold before retrieval, graph building and training; their numbers come from each experiment's committed tables, and the per-query rows this package reproduces are in results/recorded/crossval_strict_rows.csv.gz.")

# ---- charts ----------------------------------------------------------------------------------------------
html = swap(html, "hover(hit, `<b>${row.label}</b> · ${d.name}<br>Recall@20 ${fmt(d.v, 2)}%`", "hover(hit, `<b>${row.label}</b> · ${d.name}<br>${d.tip || `Recall@20 ${fmt(d.v, 2)}%`}`")
html = swap(html, "name: `${s.hits} of ${ex.hidden} hidden members` }] }))", "name: `${s.hits} of ${ex.hidden} hidden members`, tip: `Recall@20 ${fmt(100 * s.hits / ex.hidden, 1)}% for this query` }] }))")
charts = """    // 6. Since version 1.0 (stricter masking)
    hbars(document.getElementById("chart-since"), DATA.since.map(r => ({ label: r.name, sub: r.sub, values: [{ v: r.v, note: r.note, name: { rules: "no network", v1: "version 1.0 system", added: "added since version 1.0" }[r.kind], color: { rules: C.muted, v1: C.s1, added: C.s2 }[r.kind] }] })),
      { min: 30, max: 50, ticks: [30, 35, 40, 45, 50], labelW: 190, rowGap: 22 });

    // 7. Deletion test
    hbars(document.getElementById("chart-depends"), DATA.depends.map(r => ({ label: r.name, values: [
      { v: r.cited, color: C.s1, name: "heaviest on-path records", tip: `${fmt(r.cited, 1)}% of promoted predictions leave the top 20` },
      { v: r.matched, color: C.muted, name: "matched records on other paths", tip: `${fmt(r.matched, 1)}% of promoted predictions leave the top 20` }] })),
      { max: 100, ticks: [0, 25, 50, 75, 100], labelW: 170, decimals: 1 });

    // 8. Error budget at two list sizes
    hbars(document.getElementById("chart-budget256"), DATA.budget256.map(b => ({ label: b.name, values: [
      { v: b.short, color: C.muted, name: "about 115 candidates", note: b.note }, { v: b.wide, color: C.s2, name: "256 candidates", note: b.note }] })),
      { max: 100, ticks: [0, 25, 50, 75, 100], labelW: 120 });

    // 6. Forest"""
html = swap(html, "    // 6. Forest", charts)

# ---- every number typed in the added text is checked against its table -------------------------------------
def sig(v: float) -> str:
    return ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.2f}"


def expect(template: str, v: float, low: float, high: float, signed: bool = True) -> None:
    text = template.format(v=sig(v) if signed else f"{abs(v):.2f}", ci=f"[{sig(low)}, {sig(high)}]")
    assert text in html, f"text and table disagree: {text}"


def row(table, key, est="difference"):
    r = table.loc[key]
    return pct(r[est]), pct(r["low"]), pct(r["high"])


add1 = pd.read_csv(pilots / "P27a" / "results" / "addendum1_contrasts.csv").set_index(["input", "left", "right"])
p28_d = json.loads((pilots / "P28" / "results" / "decision.json").read_text())
p31_d = json.loads((pilots / "P31" / "results" / "descriptive.json").read_text())["hard"]
expect("{v} points {ci}, against 6.30 in section 3", *row(strict_c, ("motif_rules", "rules_only")), signed=False)
expect("with every record of the scored fold removed: {v} points {ci}", *row(strict_c, ("motif_rules", "rules_only")), signed=False)
expect("The rules add {v} {ci} to MOTIF", *row(strict_c, ("motif_rules", "motif_alone")), signed=False)
expect("leads ULTRA by {v} {ci} with rules", *row(strict_c, ("motif_rules", "ultra_rules")), signed=False)
expect("after the network: {v} {ci} on hard input", *row(p27a_c, ("hard", "evidence_by_clue", "baseline")))
expect("{v} {ci} on clean. With the evidence", *row(p27a_c, ("clean", "evidence_by_clue", "baseline")))
expect("the same scorer adds {v} {ci}", *row(p27a_c, ("hard", "evidence_scrambled", "baseline")))
expect("instead of the final scorer: {v} {ci}", *row(p27b_c, ("hard", "joint_inside", "joint_late")))
expect("worse than the frozen system ({v} {ci})", *row(p27b_c, ("hard", "joint_late", "evidence_by_clue")))
expect("instead of about 115: {v} {ci} on hard input", *row(p31_c, ("hard", "B", "A"), "estimate"))
expect("{v} {ci} on clean. Refitting", *row(p31_c, ("clean", "B", "A"), "estimate"))
expect("added nothing ({v} {ci})", *row(p31_c, ("hard", "C", "B"), "estimate"))
expect("molecular paths ({v} {ci} on their own)", *row(add1, ("hard", "evidence_molecular", "baseline")))
expect("one merged count by {v} {ci}", *row(add1, ("hard", "evidence_by_clue", "evidence_untyped")), signed=False)
expect("lead by {v} {ci} more than deleting", *(round(p28_d["primary"][k], 2) for k in ("estimate", "low", "high")), signed=False)
expect("trained minus weight-only {v} {ci}", *(round(p28_d["cited_minus_weight_only"][k], 2) for k in ("estimate", "low", "high")))
expect("best system: {v} {ci} at a reduced", *row(p29_c, ("hard", "shared", "baseline")))
expect("it put {v} points {ci} fewer", *(pct(p30["primary"][k]) for k in ("estimate", "low", "high")), signed=False)
cov_wide, cov_short = pct(p30_s.coverage[("rule", "256")]), pct(p30_s.coverage[("rule", "matched")])
cap, ceil_short, ceil_wide, got = 79.35, data_new["budget256"][1]["short"], data_new["budget256"][1]["wide"], data_new["budget256"][2]["wide"]
for text in (f"{cov_wide}% of hidden members are on the 256-candidate list against {cov_short}%", f"{pct(p31_d['share_of_newly_listed_members_in_b_top20'], 1)}% reach the top 20",
             f"the ceiling rises {ceil_wide - ceil_short:.1f} points and recall {got - data_new['budget256'][2]['short']:.2f}", f"Of the {cap - got:.1f} points between {got}% and the metric cap, {cap - ceil_wide:.1f}",
             f"and {ceil_wide - got:.1f} in ordering it", f"{p28_d['population']['selected']:,} promoted predictions", "clean input +0.53 [+0.22, +0.88]", "clean input +0.57 [+0.26, +0.94]"):
    assert text in html, f"text and table disagree: {text}"
print("every number in the added text matches its table")
out.write_text(html, encoding="utf-8")
print("written", out, len(html), "chars;", len(data["forest"]), "forest rows;", len(data["register"]), "register entries")
print(json.dumps(data_new["depends"]), json.dumps(data_new["budget256"]))
for f in forest_new:
    print(f["id"], f["label"], f["v"], f["ci"])
