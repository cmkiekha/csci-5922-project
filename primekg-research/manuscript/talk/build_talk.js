// Builds the three-minute talk for the pathway-completion manuscript in the look of the October deck.
// Usage: node build_talk.js <skill directory> <assets directory> <output .pptx> <output script .md>
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const [SKILL, ASSETS, OUT, SCRIPT_MD] = process.argv.slice(2);
const { applyTheme } = require(path.join(SKILL, "scripts", "apply_theme.js"));

// Palette of the October deck: ink, slate, and the four node colors.
const THEME = {
  name: "Traceable Evidence",
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  colors: {
    dk1: "152D3A", lt1: "FFFFFF", dk2: "536773", lt2: "FCFCFA",
    accent1: "0E8C73", accent2: "E0532A", accent3: "2F6FDB", accent4: "F2B705", accent5: "E11D48", accent6: "9FB3B8",
    hlink: "217E78", folHlink: "536773",
  },
};
const T = THEME.colors;
const TINT = { midteal: "86CDBD", teal: "E3F3EF", gray: "EEF1F2", border: "D9E1E3", cream: "F3F1EA", mist: "C9DCDA", aqua: "7FC4BB", amber: "FFF4CC", slate: "6F8088", blue: "E6EEFB", orange: "FCEBE5" };

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in, as in October
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Traceable Graph Evidence for Protein Pathway Completion";
pres.author = "Carol Kiekhaefer, David Velarde, Miguel Ramirez";
const C = pres.SchemeColor;
const FOOTER = "Traceable graph evidence  ·  CSCI 5922 Final Project";

pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: T.lt2 },
  objects: [
    { text: { text: FOOTER, options: { x: 0.6, y: 6.98, w: 6, h: 0.3, fontSize: 10, color: C.text2, margin: 0 } } },
    { placeholder: { options: { name: "kicker", type: "body", x: 0.6, y: 0.13, w: 9, h: 0.28, fontSize: 11, bold: true, color: C.accent1, margin: 0, align: "left", valign: "middle" }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.4, w: 12.13, h: 0.75, fontSize: 32, bold: true, color: C.text1, margin: 0, align: "left", valign: "middle" }, text: "" } },
    { placeholder: { options: { name: "subtitle", type: "body", x: 0.6, y: 1.15, w: 12.13, h: 0.45, fontSize: 18, bold: true, color: C.accent1, margin: 0, align: "left", valign: "middle" }, text: "" } },
  ],
});
pres.defineSlideMaster({ title: "DARK_TITLE", background: { path: path.join(ASSETS, "image1.jpeg") } });
pres.defineSlideMaster({
  title: "DARK",
  background: { path: path.join(ASSETS, "image2.jpeg") },
  objects: [{ text: { text: FOOTER, options: { x: 0.9, y: 6.98, w: 6, h: 0.3, fontSize: 10, color: TINT.mist, margin: 0 } } }],
});

// ---------- small drawing helpers ----------
let serial = 0;
const name = (label) => `${label} ${++serial}`;

function text(slide, value, o) {
  slide.addText(value, { isTextBox: true, margin: 0, color: C.text1, fontSize: 14, valign: "top", objectName: name("Text"), ...o });
}
function card(slide, x, y, w, h, o = {}) {
  slide.addShape(pres.ShapeType.roundRect, {
    x, y, w, h, rectRadius: 0.08, fill: { color: o.fill || T.lt1 },
    line: { color: o.line || TINT.border, width: o.width || 1 }, objectName: name("Card"),
  });
}
function badge(slide, n, x, y, fill = C.accent1) {
  slide.addText(String(n), {
    shape: pres.ShapeType.ellipse, x, y, w: 0.36, h: 0.36, fill: { color: fill }, line: { color: fill, width: 0 },
    color: C.background1, bold: true, fontSize: 14, align: "center", valign: "middle", margin: 0, objectName: name("Badge"),
  });
}
function node(slide, cx, cy, d, o = {}) {
  slide.addText(o.label || "", {
    shape: o.square ? pres.ShapeType.roundRect : pres.ShapeType.ellipse, ...(o.square ? { rectRadius: 0.05 } : {}),
    x: cx - d / 2, y: cy - d / 2, w: d, h: d, fill: { color: o.fill || C.accent1 },
    line: { color: o.line || o.fill || C.accent1, width: o.lineWidth || 0, dashType: o.dash || "solid" },
    color: o.color || C.background1, bold: true, fontSize: o.fontSize || 13, align: "center", valign: "middle", margin: 0,
    objectName: name("Node"),
  });
}
function link(slide, x1, y1, x2, y2, o = {}) {
  slide.addShape(pres.ShapeType.line, {
    x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1),
    flipV: (x2 - x1) * (y2 - y1) < 0,
    line: { color: o.color || C.accent6, width: o.width || 1.5, dashType: o.dash || "solid" }, objectName: name("Link"),
  });
}
function arrow(slide, x, y) {
  slide.addShape(pres.ShapeType.rightArrow, { x, y, w: 0.3, h: 0.3, fill: { color: C.text2 }, line: { color: C.text2, width: 0 }, objectName: name("Arrow") });
}
function chip(slide, value, x, y, w, o = {}) {
  slide.addText(value, {
    shape: pres.ShapeType.roundRect, rectRadius: 0.12, x, y, w, h: o.h || 0.4, fill: { color: o.fill || TINT.teal },
    line: { color: o.fill || TINT.teal, width: 0 }, color: o.color || C.accent1, bold: true, fontSize: o.fontSize || 13,
    align: "center", valign: "middle", margin: 0, objectName: name("Chip"),
  });
}
// `page` is written by hand so that the four builds of one slide share a number.
function frame(sectionTitle, kicker, title, subtitle, page) {
  const slide = pres.addSlide({ masterName: "CONTENT", sectionTitle });
  slide.addText(kicker, { placeholder: "kicker" });
  slide.addText(title, { placeholder: "title" });
  slide.addText(subtitle, { placeholder: "subtitle" });
  text(slide, page, { x: 11.73, y: 6.98, w: 1.0, h: 0.3, fontSize: 10, color: C.text2, align: "right" });
  return slide;
}

// ---------- the script: one entry per slide, written to the notes and to the script file ----------
const NOTES = [];
function notes(slide, n) {
  NOTES.push(n);
  const parts = [`Slide ${n.label} · ${n.section} · target ${n.time}`, `Message: ${n.message}`, "", "SCRIPT", "", n.script];
  if (n.cue) parts.push("", `Delivery cue: ${n.cue}`);
  if (n.background) parts.push("", "Background for questions:", ...n.background.map((b) => `• ${b}`));
  slide.addNotes(parts.join("\n"));
}

// =====================================================================================================
pres.addSection({ title: "Talk" });

// ---------- 1. Title and research question ----------
{
  const s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: "Talk" });
  text(s, "Traceable Graph Evidence", { x: 0.9, y: 1.1, w: 11.2, h: 1.1, fontSize: 60, bold: true, color: TINT.cream, valign: "middle" });
  text(s, "Completing protein pathways from a partly wrong query", { x: 0.9, y: 2.3, w: 11.5, h: 0.7, fontSize: 28, color: "E6EEF0", valign: "middle" });
  text(s, "RESEARCH QUESTION", { x: 0.9, y: 3.55, w: 5, h: 0.3, fontSize: 13, bold: true, color: TINT.aqua, charSpacing: 2 });
  text(s, "Can a graph neural network rank the right nodes when one of its inputs is wrong, and can we verify the evidence behind each answer?", { x: 0.9, y: 3.9, w: 11.4, h: 1.0, fontSize: 23, bold: true, color: TINT.cream });
  s.addShape(pres.ShapeType.line, { x: 0.9, y: 5.45, w: 1.4, h: 0, line: { color: TINT.aqua, width: 2.5 }, objectName: name("Rule") });
  text(s, [
    { text: "Carol Kiekhaefer, MD, PhD   ·   David Velarde   ·   Miguel Ramirez", options: { fontSize: 20, color: TINT.cream, breakLine: true } },
    { text: "DEEP LEARNING  ·  CSCI 5922 FINAL PRESENTATION", options: { fontSize: 13, bold: true, color: TINT.aqua, charSpacing: 2 } },
  ], { x: 0.9, y: 5.65, w: 11, h: 0.85, paraSpaceAfter: 6 });
  notes(s, {
    label: "1", section: "Research question", time: "0:00 – 0:16",
    message: "One question with two halves: rank correctly from a partly wrong query, and verify the evidence.",
    script: "I'm Carol Kiekhaefer, with David Velarde and Miguel Ramirez. Our question: can a graph neural network rank the right nodes of a knowledge graph when one input is wrong, and can we verify the evidence behind each answer?",
    cue: "Read the question exactly as it is on the slide. Pause one beat, then click.",
    background: [
      "Why it matters: knowledge graphs are used to propose drug targets, and the inputs to such a query come from experiments that can be wrong.",
      "The two halves map onto the two main results: Recall@20 with one wrong input (slide 5) and the deletion test (slide 7).",
    ],
  });
}

// ---------- 2. The problem ----------
{
  const s = frame("Talk", "THE PROBLEM", "The problem: set completion from a noisy query", "Five nodes in, one of them wrong. Rank 10,843 candidates and return twenty.", "2");
  const y0 = 1.85, h = 4.85;

  card(s, 0.6, y0, 3.75, h);
  badge(s, 1, 0.8, y0 + 0.2);
  text(s, "Input: a query set", { x: 1.27, y: y0 + 0.19, w: 2.9, h: 0.38, fontSize: 16, bold: true, valign: "middle" });
  text(s, "Five protein nodes", { x: 0.8, y: y0 + 0.68, w: 3.4, h: 0.3, fontSize: 12, color: C.text2 });
  ["A", "B", "C", "D"].forEach((l, i) => node(s, 1.13 + i * 0.68, y0 + 1.75, 0.56, { label: l, fontSize: 15 }));
  node(s, 1.13 + 4 * 0.68, y0 + 1.75, 0.56, { label: "E", fill: C.background1, line: C.accent5, lineWidth: 2.25, color: C.accent5, fontSize: 15 });
  link(s, 0.85, y0 + 2.2, 3.45, y0 + 2.2, { color: C.accent1, width: 1.5 });
  text(s, "four are pathway members", { x: 0.85, y: y0 + 2.28, w: 2.6, h: 0.3, fontSize: 12, bold: true, color: C.accent1, align: "center" });
  text(s, "one is not", { x: 3.4, y: y0 + 2.28, w: 0.9, h: 0.3, fontSize: 12, bold: true, color: C.accent5, align: "center" });
  text(s, "No label says which one is wrong.", { x: 0.8, y: y0 + 3.1, w: 3.35, h: 0.75, fontSize: 16, bold: true });
  text(s, "The wrong node is matched to the others on degree, so connectivity alone cannot expose it.", { x: 0.8, y: y0 + 3.75, w: 3.35, h: 0.95, fontSize: 14, color: C.text2 });

  const bx = 4.6;
  card(s, bx, y0, 4.5, h);
  badge(s, 2, bx + 0.2, y0 + 0.2);
  text(s, "Data: PrimeKG", { x: bx + 0.67, y: y0 + 0.19, w: 3.6, h: 0.38, fontSize: 16, bold: true, valign: "middle" });
  text(s, "129,375 nodes, 4.05 million edges, 10 node types. We use three: proteins, functions, pathways.", { x: bx + 0.2, y: y0 + 0.66, w: 4.1, h: 0.56, fontSize: 12, color: C.text2 });
  const L = bx + 0.65, M = bx + 2.25, R = bx + 3.85, r1 = y0 + 1.62, r2 = y0 + 2.34, r3 = y0 + 3.06, f1 = y0 + 1.98, f2 = y0 + 2.7;
  link(s, L, r1, R, r1, { color: C.accent3, width: 2 });
  link(s, L, r1, M, f1, { color: C.accent4, width: 2 });
  link(s, L, r2, M, f1, { color: C.accent4, width: 2 });
  link(s, M, f1, R, r1, { color: C.accent4, width: 2 });
  link(s, L, r2, M, f2, { color: C.accent4, width: 2 });
  link(s, M, f2, R, r2, { color: C.accent4, width: 2 });
  link(s, L, r3, R, r3, { color: C.accent3, width: 2 });
  node(s, L, r1, 0.44, { label: "A" });
  node(s, L, r2, 0.44, { label: "B" });
  node(s, L, r3, 0.44, { label: "E", fill: C.background1, line: C.accent5, lineWidth: 2.25, color: C.accent5 });
  node(s, M, f1, 0.4, { square: true, fill: C.accent4, color: C.text1, label: "F" });
  node(s, M, f2, 0.4, { square: true, fill: C.accent4, color: C.text1, label: "F" });
  node(s, R, r1, 0.44, { label: "?", fill: C.background1, line: C.accent1, lineWidth: 1.75, dash: "dash", color: C.accent1 });
  node(s, R, r2, 0.44, { label: "?", fill: C.background1, line: C.accent1, lineWidth: 1.75, dash: "dash", color: C.accent1 });
  node(s, R, r3, 0.44, { fill: C.accent6 });
  const lg = y0 + 3.58;
  node(s, bx + 0.32, lg, 0.2, { label: "" });
  text(s, "query protein", { x: bx + 0.5, y: lg - 0.14, w: 1.6, h: 0.28, fontSize: 11, color: C.text2, valign: "middle" });
  node(s, bx + 2.62, lg, 0.2, { fill: C.background1, line: C.accent1, lineWidth: 1.25, dash: "dash" });
  text(s, "hidden member", { x: bx + 2.8, y: lg - 0.14, w: 1.65, h: 0.28, fontSize: 11, color: C.text2, valign: "middle" });
  node(s, bx + 0.32, lg + 0.3, 0.2, { square: true, fill: C.accent4 });
  text(s, "shared molecular function", { x: bx + 0.5, y: lg + 0.16, w: 1.85, h: 0.28, fontSize: 11, color: C.text2, valign: "middle" });
  link(s, bx + 2.5, lg + 0.3, bx + 2.74, lg + 0.3, { color: C.accent3, width: 2 });
  text(s, "recorded interaction", { x: bx + 2.8, y: lg + 0.16, w: 1.65, h: 0.28, fontSize: 11, color: C.text2, valign: "middle" });
  text(s, "No leakage: the target pathway's membership edges are removed first.", { x: bx + 0.2, y: y0 + 4.14, w: 4.1, h: 0.6, fontSize: 14, bold: true, color: C.accent5 });

  const cx = 9.35;
  card(s, cx, y0, 3.38, h);
  badge(s, 3, cx + 0.2, y0 + 0.2);
  text(s, "Output: a ranking", { x: cx + 0.67, y: y0 + 0.19, w: 2.5, h: 0.38, fontSize: 16, bold: true, valign: "middle" });
  text(s, "20", { x: cx + 0.2, y: y0 + 0.9, w: 2.98, h: 1.05, fontSize: 72, bold: true, color: C.accent1, valign: "middle" });
  text(s, "proteins returned", { x: cx + 0.2, y: y0 + 2.05, w: 2.98, h: 0.35, fontSize: 16, bold: true });
  text(s, "from 10,843 candidates", { x: cx + 0.2, y: y0 + 2.42, w: 2.98, h: 0.32, fontSize: 14, color: C.text2 });
  chip(s, "0.18% of the candidate pool", cx + 0.2, y0 + 2.95, 2.98);
  text(s, "Metric: Recall@20, the share of the pathway's hidden members found among the twenty.", { x: cx + 0.2, y: y0 + 3.65, w: 2.98, h: 1.0, fontSize: 14 });

  notes(s, {
    label: "2", section: "The problem", time: "0:16 – 0:37",
    message: "Set completion on a knowledge graph: a corrupted query, a graph with the answer edges removed, a top-20 ranking.",
    script: "The problem is set completion. The input is five proteins: four belong to one pathway, one does not, and nothing says which. The data is PrimeKG, a public biomedical graph, with the target pathway's membership edges removed so nothing leaks. The output is twenty proteins, ranked from 10,843 candidates.",
    cue: "Point left to right: input, data, output. Touch node E when you say \"one does not.\"",
    background: [
      "PrimeKG: 129,375 nodes and 4,050,249 relationships of 30 types across 10 node types, built from 20 resources (Chandak, Huang and Zitnik, 2023).",
      "The portion used: 10,849 proteins with at least one pathway membership, 171,815 interacting pairs, 48,837 protein–function links, 1,005 pathways of 10 to 100 members.",
      "The wrong protein is drawn from proteins with similar interaction degree and number of function annotations.",
      "All membership records of the held-out pathway, and of pathways overlapping it (Jaccard at least 0.5), are removed before any step runs.",
      "746 pathways are scored by five-fold cross-validation grouped by overlap; 125 more are reserved and unopened.",
    ],
  });
}

// ---------- 3. State of the art, adopted and new ----------
{
  const s = frame("Talk", "STATE OF THE ART", "State of the art, and what we add", "We adopt a published graph and model. The task, the ranking network, and the tests are ours.", "3");
  card(s, 0.6, 1.85, 12.13, 1.0, { fill: TINT.gray, line: TINT.gray });
  text(s, "STATE OF\nTHE ART", { x: 0.8, y: 1.85, w: 1.35, h: 1.0, fontSize: 11, bold: true, color: C.text2, valign: "middle", charSpacing: 1 });
  [["Expanding a seed set", "Network propagation, DIAMOnD"], ["Biomedical knowledge graphs", "BioPathNet (2026)"], ["Graph foundation models", "ULTRA, MOTIF, TRIX"]].forEach(([a, b], i) => {
    text(s, [{ text: a, options: { bold: true, fontSize: 13, breakLine: true } }, { text: b, options: { fontSize: 13, color: C.text2 } }],
      { x: 2.2 + i * 2.85, y: 1.85, w: 2.75, h: 1.0, valign: "middle" });
  });
  s.addText("No benchmark exists\nfor this task", {
    shape: pres.ShapeType.roundRect, rectRadius: 0.06, x: 10.72, y: 2.0, w: 1.86, h: 0.7, fill: { color: C.background1 }, line: { color: C.accent2, width: 1.25 },
    color: C.accent2, bold: true, fontSize: 12, align: "center", valign: "middle", margin: 0, objectName: name("Chip"),
  });

  const y0 = 3.05, h = 3.6;
  card(s, 0.6, y0, 5.3, h, { fill: TINT.gray, line: T.accent6, width: 1.5 });
  text(s, "ADOPTED FROM PUBLISHED WORK", { x: 0.85, y: y0 + 0.18, w: 4.8, h: 0.3, fontSize: 12, bold: true, color: C.text2, charSpacing: 1, valign: "middle" });
  [["PrimeKG knowledge graph", "Chandak et al., 2023"], ["MOTIF architecture and pretrained weights", "Huang et al., ICML 2025"],
   ["Network propagation, as one retrieval rule", "Cowen et al., 2017"], ["Order-invariant pooling over a set", "Deep Sets, Zaheer et al., 2017"]].forEach(([a, b], i) => {
    const y = y0 + 0.62 + i * 0.72;
    node(s, 1.0, y + 0.19, 0.16, { fill: C.text2 });
    text(s, [{ text: a, options: { bold: true, fontSize: 15, breakLine: true } }, { text: b, options: { fontSize: 12, color: C.text2 } }], { x: 1.25, y, w: 4.5, h: 0.62, valign: "top" });
  });

  card(s, 6.15, y0, 6.58, h, { fill: TINT.teal, line: T.accent1, width: 1.5 });
  text(s, "OUR CONTRIBUTIONS", { x: 6.4, y: y0 + 0.18, w: 6, h: 0.3, fontSize: 12, bold: true, color: C.accent1, charSpacing: 1, valign: "middle" });
  [["The task and a leakage-controlled protocol", "a corrupted query, withheld target edges, grouped cross-validation"],
   ["Fine-tuning MOTIF to rank for a query set", "last two layers and head; pairwise ranking loss"],
   ["A 457-weight ranking network", "reads typed path evidence from each input, in any order"],
   ["Tests that isolate each gain", "matched controls, and deletion of the cited evidence"]].forEach(([a, b], i) => {
    const y = y0 + 0.62 + i * 0.72;
    badge(s, i + 1, 6.4, y + 0.02);
    text(s, [{ text: a, options: { bold: true, fontSize: 15, breakLine: true } }, { text: b, options: { fontSize: 12, color: C.text2 } }], { x: 6.92, y, w: 5.6, h: 0.62, valign: "top" });
  });

  notes(s, {
    label: "3", section: "State of the art", time: "0:37 – 1:03",
    message: "Three strands of prior work; we adopt the graph and the foundation model, and contribute the task, the ranking network, and the tests.",
    script: "The state of the art has three strands: network propagation, BioPathNet for biomedical graphs, and the foundation models ULTRA, MOTIF, and TRIX. No benchmark exists for our task. We adopted PrimeKG and MOTIF's published weights. Ours are the task with its leakage controls, the fine-tuning recipe, a small ranking network that reads path evidence, and the tests that isolate each gain.",
    cue: "Hand on the gray strip for the three strands. Then left card, \"adopted\"; right card, \"ours.\"",
    background: [
      "Network propagation spreads a signal from seed nodes over a network; DIAMOnD grows a disease module one protein at a time.",
      "BioPathNet applies path-based neural reasoning (NBFNet) to biomedical knowledge graphs.",
      "ULTRA learns how relations interact, so one pretrained model transfers to unseen graphs; MOTIF generalizes the relation patterns from pairs to triples; TRIX is a more expressive alternative.",
      "We did not run BioPathNet or TRIX. MOTIF beat ULTRA by 0.77 points [0.50, 1.04] under one recipe.",
      "The learned rules-only baseline (38.63%) is the reference without a graph neural network.",
    ],
  });
}

// ---------- 4. The method: Figure 2 of the manuscript, in four builds ----------
{
  const builds = [
    ["Reused: the PrimeKG graph, and MOTIF's architecture and published weights.", "4a", "1:03 – 1:06",
     "The method. In gray, what we reuse.",
     "Start with the gray rail only: the two things we did not build."],
    ["Steps 1 to 4 prepare each query. None of them has trained weights.", "4b", "1:06 – 1:18",
     "In teal, four steps with no trained weights: form the query, withhold the pathway's edges, retrieve 256 candidates, and collect the paths linking each candidate to each input.",
     "One step per phrase; trace the arrows with your hand."],
    ["Steps 5 and 6 are trained: MOTIF is fine-tuned, and the ranking network is new.", "4c", "1:18 – 1:32",
     "Then the trained parts. MOTIF's first four layers stay frozen; we fine-tune the last two and the head, fifty thousand weights. A ranking network of 457 weights, trained from scratch, makes the final selection.",
     "Point at the hatched half for \"frozen\" and the teal half for \"fine-tune.\""],
    ["Each part is credited with the Recall@20 it adds, measured by a paired comparison.", "4d", "1:32 – 1:34",
     "(No words. Each part now carries the Recall it adds; pause one beat, then click.)",
     "Touch the three rounded labels in silence, then click straight on."],
  ];
  builds.forEach(([subtitle, label, time, script, cue], i) => {
    const s = frame("Talk", "THE METHOD", "Method: how one query becomes twenty answers", subtitle, "4");
    s.addImage({ path: path.join(ASSETS, `fig2_stage${i + 1}.png`), x: 0.865, y: 1.82, w: 11.6, h: 11.6 * 1055 / 2492, altText: `Figure 2 of the manuscript, build ${i + 1} of 4`, objectName: `Figure 2 build ${i + 1}` });
    notes(s, {
      label, section: `The method, build ${i + 1} of 4`, time,
      message: ["What is reused.", "What prepares the query.", "What is trained.", "What each part adds."][i],
      script, cue,
      background: i === 2 ? [
        "MOTIF has six relation layers and six entity layers of width 64, 181,185 weights in all. We update entity layers 5 and 6 and the scoring head: 2 × 16,704 + 16,641 = 50,049.",
        "Fine-tuning uses AdamW (learning rate 0.0001, weight decay 0.0001), four passes, and a pairwise ranking loss.",
        "The ranking network: one shared 8-to-8 layer per input, mean and max pooling over the five inputs, then 22-to-16-to-1. 457 weights.",
      ] : i === 1 ? [
        "Retrieval rules: a pathway-overlap vote (squared Jaccard) and a restarting graph walk (restart 0.5, 20 steps). Neither has trained weights.",
        "Path evidence: eight kinds of path of length up to two links, such as protein–function–protein, weighted by node degree.",
      ] : i === 3 ? [
        "+6.03 [5.23, 6.81] fine-tuned MOTIF over the learned rules; +1.03 [0.72, 1.41] path evidence; +0.46 [0.23, 0.70] longer candidate list.",
        "The dashed rows are two separate residual networks trained on top of the frozen system (+0.13 and +0.36) and the controls.",
      ] : undefined,
    });
  });
}

// ---------- 5. Reading the score, and the results ----------
{
  const s = frame("Talk", "SCORING AND RESULTS", "Reading the score: 46% against a 0.18% chance", "Recall@20 = hidden members found among the 20 answers ÷ all hidden members.", "5");
  s.addText([{ text: "Example  ", options: { bold: true } }, { text: "A pathway hides 12 members and 6 of them are among the 20 answers: Recall@20 = 6 ÷ 12 = 50%." }], {
    shape: pres.ShapeType.roundRect, rectRadius: 0.08, x: 0.6, y: 1.8, w: 12.13, h: 0.46, fill: { color: TINT.gray }, line: { color: TINT.gray, width: 0 },
    color: C.text1, fontSize: 14, align: "left", valign: "middle", margin: 10, objectName: name("Example"),
  });
  // the scale from 0 to 100 percent
  const X0 = 0.9, W = 11.53, yb = 3.22, hb = 0.4, pos = (v) => X0 + (W * v) / 100;
  const bar = (from, to, fill, line) => s.addShape(pres.ShapeType.rect, { x: pos(from), y: yb, w: pos(to) - pos(from), h: hb, fill: { color: fill }, line: { color: line || fill, width: 0.75 }, objectName: name("Scale") });
  bar(0, 100, TINT.gray, TINT.border);
  bar(0, 79.35, TINT.teal, TINT.teal);
  bar(0, 38.63, TINT.midteal, TINT.midteal);
  bar(38.63, 46.14, T.accent1, T.accent1);
  [0.18, 38.63, 46.14, 79.35].forEach((v) => link(s, pos(v), yb - 0.12, pos(v), yb + hb + 0.12, { color: C.text1, width: 1.5 }));
  text(s, "not reachable with 20 answers", { x: pos(79.35) + 0.08, y: yb, w: pos(100) - pos(79.35) - 0.16, h: hb, fontSize: 11, color: C.text2, align: "center", valign: "middle" });
  const label = (v, big, small, o = {}) => text(s, [{ text: big, options: { bold: true, fontSize: o.size || 17, color: o.color || C.text1, breakLine: true } }, { text: small, options: { fontSize: 12, color: C.text2 } }],
    { x: o.x !== undefined ? o.x : pos(v) - 1.5, y: o.below ? yb + hb + 0.16 : yb - 0.78, w: 3.0, h: 0.62, align: o.align || "center", valign: o.below ? "top" : "bottom" });
  label(0.18, "0.18%", "random selection: 20 of 10,843", { x: pos(0.18) - 0.02, align: "left" });
  label(46.14, "46.1%", "our system", { size: 22, color: C.accent1 });
  label(79.35, "79.4%", "attainable maximum");
  label(38.63, "38.6%", "two rules, learned combination", { below: true });
  text(s, "0%", { x: X0 - 0.5, y: yb, w: 0.42, h: hb, fontSize: 11, color: C.text2, align: "right", valign: "middle" });
  text(s, "100%", { x: pos(100) + 0.06, y: yb, w: 0.5, h: hb, fontSize: 11, color: C.text2, valign: "middle" });
  text(s, "+7.5 points from the two networks", { x: pos(46.14) + 0.15, y: yb + hb + 0.16, w: 3.6, h: 0.3, fontSize: 12, bold: true, color: C.accent1, valign: "middle" });

  // where the 7.5 points come from
  const gy = 4.5, gh = 1.55, gw = 3.843;
  [["+6.03", "fine-tuned graph network", "MOTIF over the learned rules alone. 95% interval 5.23 to 6.81."],
   ["+1.03", "each candidate's own path evidence", "Swap the evidence between candidates and the gain disappears (−0.01)."],
   ["+0.46", "a longer candidate list", "256 candidates, up from about 115. 95% interval 0.23 to 0.70."]].forEach(([big, head, body], i) => {
    const x = 0.6 + i * (gw + 0.3);
    card(s, x, gy, gw, gh);
    text(s, big, { x: x + 0.2, y: gy, w: 1.3, h: gh, fontSize: 30, bold: true, color: C.accent1, valign: "middle" });
    text(s, [{ text: head, options: { bold: true, fontSize: 14, breakLine: true } }, { text: body, options: { fontSize: 12, color: C.text2 } }], { x: x + 1.5, y: gy, w: gw - 1.65, h: gh, valign: "middle", paraSpaceAfter: 4 });
  });
  text(s, "46.1% is 250 times chance and 58% of the attainable maximum. With no input wrong, the same system reaches 49.8%.", { x: 0.6, y: 6.2, w: 12.13, h: 0.45, fontSize: 14, color: C.text2, valign: "middle" });

  notes(s, {
    label: "5", section: "Scoring and results", time: "1:34 – 2:04",
    message: "46% must be read against a 0.18% chance level and a 79% ceiling; the networks add 7.5 points, and a control shows why.",
    script: "Recall at 20 is the share of a pathway's hidden members found among the twenty answers. Twenty of 10,843 is 0.18 percent of the pool, so chance scores 0.18 percent, and a perfect system only 79. We score 46: 250 times chance. Path evidence adds one point, and it vanishes when evidence is swapped between candidates. Fine-tuned MOTIF adds six over the learned rules, and David checked that step independently.",
    cue: "Walk the scale left to right: chance, rules, ours, ceiling. Slow down for \"it vanishes.\" Turn to David on the last sentence and click.",
    background: [
      "Exact values: chance 0.18%; rules 38.63%; + MOTIF 44.65%; + path evidence 45.68%; retained system 46.14%; attainable maximum 79.35%.",
      "The ceiling is below 100% because 325 of 746 pathways hide more than 20 members, so 20 answers cannot contain them all.",
      "46.14 ÷ 0.184 = 250; 46.14 ÷ 79.35 = 58%.",
      "Gains are paired differences over the same pathways; intervals resample 436 pathway groups (95%).",
      "Scrambled-evidence control: −0.01 [−0.09, 0.07]. All levels come from one recorded experiment: three seeds, five folds, four draws.",
    ],
  });
}

// ---------- 6. Independent replication (David Velarde) ----------
// Every number is computed from davids folder/baseline_gnn/results/per_query_fold0_seed11.csv on davidsbranch (commit 5709d30).
{
  const s = frame("Talk", "INDEPENDENT REPLICATION", "Reproduced, and what fine-tuning adds", "One fold, one seed, one input wrong: 132 pathways and 528 queries, rerun independently.", "6");
  chip(s, "David Velarde", 10.63, 0.13, 2.1, { fill: C.accent3, color: C.background1, h: 0.34, fontSize: 12 });

  // left: three levels on one scale, with the gain marked
  const cx = 0.6, cy = 1.8, cw = 6.6, ch = 3.3;
  card(s, cx, cy, cw, ch);
  text(s, "Recall@20 on the held-out fold (%)", { x: cx + 0.25, y: cy + 0.12, w: cw - 0.5, h: 0.36, fontSize: 14, bold: true, valign: "middle" });
  const bx = cx + 2.55, bw = 3.6, bh = 0.4, sc = (v) => bx + (bw * v) / 50, rowY = (i) => cy + 0.72 + i * 0.72;
  [["Two rules, fused by rank", "no trained weights", 30.92, TINT.midteal, C.text1],
   ["MOTIF as published", "no fine-tuning", 34.42, TINT.slate, C.text1],
   ["MOTIF fine-tuned", "layers 5–6 and the head", 42.77, T.accent1, C.accent1]].forEach(([head, sub, v, fill, ink], i) => {
    const y = rowY(i);
    text(s, [{ text: head, options: { bold: true, fontSize: 13, breakLine: true } }, { text: sub, options: { fontSize: 11, color: C.text2 } }], { x: cx + 0.25, y: y - 0.06, w: 2.2, h: bh + 0.12, valign: "middle" });
    s.addShape(pres.ShapeType.rect, { x: bx, y, w: sc(v) - bx, h: bh, fill: { color: fill }, line: { color: fill, width: 0 }, objectName: name("Bar") });
    text(s, v.toFixed(1), { x: sc(v) + 0.1, y, w: 0.7, h: bh, fontSize: i === 2 ? 18 : 15, bold: true, color: ink, valign: "middle" });
  });
  link(s, bx, rowY(0) - 0.1, bx, rowY(2) + bh + 0.1, { color: C.text2, width: 1 });
  // the gain: from the end of the published bar to the end of the fine-tuned bar
  const gy = rowY(2) + bh + 0.17;
  link(s, sc(34.42), rowY(1) + bh, sc(34.42), gy, { color: C.accent2, width: 1.25, dash: "dash" });
  link(s, sc(42.77), rowY(2) + bh, sc(42.77), gy, { color: C.accent2, width: 1.25, dash: "dash" });
  s.addShape(pres.ShapeType.rect, { x: sc(34.42), y: gy - 0.03, w: sc(42.77) - sc(34.42), h: 0.07, fill: { color: C.accent2 }, line: { color: C.accent2, width: 0 }, objectName: name("Gain") });
  text(s, "+8.35 points from fine-tuning", { x: sc(34.42) - 2.6, y: gy + 0.08, w: 2.6 + sc(42.77) - sc(34.42), h: 0.3, fontSize: 13, bold: true, color: C.accent2, align: "right", valign: "middle" });

  // right: the two findings, each with its number
  const rx = 7.5, rw = 5.23, rh = 1.55;
  [["518 / 528", C.accent3, TINT.blue, "queries match the team's record", "Identical hit counts, query by query. Recall@20 is 42.77% here and 42.81% in the record."],
   ["+8.35", C.accent2, TINT.orange, "points from fine-tuning", "Published against fine-tuned MOTIF on the same queries. 95% interval 5.25 to 11.31."]].forEach(([big, ink, tint, head, body], i) => {
    const y = cy + i * (rh + 0.2);
    card(s, rx, y, rw, rh, { fill: tint, line: tint });
    text(s, big, { x: rx + 0.25, y, w: 2.15, h: rh, fontSize: 30, bold: true, color: ink, valign: "middle" });
    text(s, [{ text: head, options: { bold: true, fontSize: 14, breakLine: true } }, { text: body, options: { fontSize: 12, color: C.text2 } }], { x: rx + 2.45, y, w: rw - 2.65, h: rh, valign: "middle", paraSpaceAfter: 4 });
  });

  // bottom: one query opened up, as fifteen hidden members
  const sy = 5.3, sh = 1.2;
  card(s, cx, sy, 12.13, sh);
  text(s, [{ text: "One query, opened up", options: { bold: true, fontSize: 14, breakLine: true } }, { text: "SUMOylation of transcription factors: 15 hidden members", options: { fontSize: 12, color: C.text2 } }], { x: cx + 0.25, y: sy, w: 3.05, h: sh, valign: "middle", paraSpaceAfter: 3 });
  const dx = 4.15, pitch = 0.38, d = 0.3, dyc = sy + 0.42;
  for (let i = 0; i < 15; i++) {
    node(s, dx + d / 2 + i * pitch, dyc, d, i < 6 ? { fill: C.accent1 } : { fill: TINT.gray, line: C.accent6, lineWidth: 1.5 });
  }
  const span = (from, to) => [dx + from * pitch, dx + (to - 1) * pitch + d];
  [[span(0, 6), C.accent1, "6 on the list: all 6 found"], [span(6, 15), C.text2, "9 never reached the candidate list"]].forEach(([[x1, x2], ink, label]) => {
    link(s, x1, dyc + 0.27, x2, dyc + 0.27, { color: ink, width: 1.5 });
    text(s, label, { x: x1, y: dyc + 0.32, w: x2 - x1, h: 0.3, fontSize: 12, bold: true, color: ink, valign: "middle" });
  });
  s.addText([{ text: "37%  ", options: { bold: true, fontSize: 20 } }, { text: "of hidden members never reach the candidate list, across the fold.", options: { fontSize: 12 } }], {
    shape: pres.ShapeType.roundRect, rectRadius: 0.08, x: 10.05, y: sy + 0.15, w: 2.53, h: sh - 0.3, fill: { color: TINT.amber }, line: { color: TINT.amber, width: 0 },
    color: C.text1, align: "left", valign: "middle", margin: 8, objectName: name("Takeaway"),
  });
  text(s, "Scope: one of five folds and one of three seeds (fold 0, seed 11), with a candidate list of about 117 proteins. The paper's results use all of them.", { x: 0.6, y: 6.56, w: 12.13, h: 0.34, fontSize: 12, color: C.text2, valign: "middle" });

  notes(s, {
    label: "6", section: "Independent replication (David Velarde speaks)", time: "2:04 – 2:23",
    message: "An independent rerun reproduced the baseline, and on this fold fine-tuning adds eight points over the published model.",
    script: "I reran the fine-tuned baseline on my own computer, for one fold. It reproduced the team's record in 98 percent of queries. Without fine-tuning, MOTIF as published scores 34 percent; fine-tuned, 43. On this fold, fine-tuning adds eight points.",
    cue: "David steps forward as Carol says \"David checked that step independently.\" Point at the blue card for \"reproduced\" and at the orange mark for \"eight points.\" Carol takes the next slide.",
    background: [
      "Scope: held-out fold 0 (132 pathways in 88 overlap groups, 528 queries), seed 11, one input wrong; fine-tuned on the other 614 pathways. The paper's results use five folds and three seeds.",
      "Exact values: two rules fused by rank 30.92%; MOTIF as published 34.42%; MOTIF fine-tuned 42.77%; the team's record for the same fold and seed 42.81%.",
      "518 of 528 queries (98%) have identical hit counts. The other 10 differ by one hit (7 lower, 3 higher). The cause was not investigated; small numerical differences between computers can reorder near-ties.",
      "Paired differences on the same queries, 95% intervals from resampling the 88 groups: fine-tuned minus published +8.35 [5.25, 11.31]; published minus rules fused by rank +3.50 [1.12, 5.53].",
      "This is not the paper's +6.03, which compares fine-tuned MOTIF plus rules with the learned rules alone, over all folds and seeds.",
      "Which part of fine-tuning matters is open. An earlier experiment on the development pathways (P18) found +1.53 [0.76, 2.32] for layers 5–6 and the head over the head alone.",
      "The example: inputs BAG6 (the wrong one), FOXL2, SUMO2, MITF, PIAS4; candidate list of 121 proteins. Found: UBE2I, SUMO1, SUMO3, PIAS2, PIAS3, HIC1.",
      "Across the fold: 42.77% found; 15.26% on the list but ranked below the top 20; 4.92% on the list beyond what 20 answers can hold; 37.06% never on the list.",
    ],
  });
}

// ---------- 7. Testing the evidence ----------
{
  const s = frame("Talk", "TESTING THE EXPLANATION", "Is the explanation faithful? A deletion test", "Delete three records behind a prediction, then score it again.", "7");
  const y0 = 1.85, h = 4.2, w = 4.25;
  const panel = (x, heading, cited, big, color) => {
    card(s, x, y0, w, h);
    text(s, heading, { x: x + 0.25, y: y0 + 0.15, w: w - 0.5, h: 0.4, fontSize: 16, bold: true, valign: "middle" });
    const px = x + 3.45, py = y0 + 1.6, lx = x + 1.85;
    const rows = [0.85, 1.13, 1.41, 1.79, 2.07, 2.35].map((d) => y0 + d);
    rows.forEach((ry, i) => {
      const top = i < 3;
      link(s, lx, ry, px - 0.33, py, { color: top ? C.accent4 : C.accent6, width: top ? 2.5 : 1.5 });
      node(s, lx, ry, 0.24, { fill: top ? C.accent4 : C.accent6 });
      if (top === cited) text(s, "×", { x: lx + 0.3, y: ry + (py - ry) * 0.4 - 0.2, w: 0.4, h: 0.4, fontSize: 22, bold: true, color: C.accent5, align: "center", valign: "middle" });
    });
    node(s, px, py, 0.7, { fill: C.accent1, label: "p", fontSize: 17 });
    text(s, "the records\nthe model cites", { x: x + 0.25, y: y0 + 0.85, w: 1.45, h: 0.56, fontSize: 12, color: C.text2, valign: "middle" });
    text(s, "comparable\nrecords", { x: x + 0.25, y: y0 + 1.79, w: 1.45, h: 0.56, fontSize: 12, color: C.text2, valign: "middle" });
    text(s, big, { x: x + 0.25, y: y0 + 2.6, w: 2.4, h: 1.0, fontSize: 60, bold: true, color, valign: "middle" });
    text(s, "drop out of the top 20", { x: x + 0.25, y: y0 + 3.6, w: w - 0.5, h: 0.4, fontSize: 15, bold: true, valign: "middle" });
  };
  panel(0.6, "Delete the three cited records", true, "94%", C.accent2);
  panel(5.05, "Delete three comparable records", false, "14%", C.text2);
  s.addText("The records the model cites are the ones its answers depend on.", {
    shape: pres.ShapeType.roundRect, rectRadius: 0.08, x: 9.5, y: y0, w: 3.23, h, fill: { color: C.text1 }, line: { color: C.text1, width: 0 },
    color: C.background1, bold: true, fontSize: 22, align: "left", valign: "middle", margin: 18, objectName: name("Statement"),
  });
  text(s, "2,182 matched cases in 743 pathways. Difference: 80 points (95% interval 77.6 to 82.4).", { x: 0.6, y: 6.2, w: 12.13, h: 0.4, fontSize: 13, color: C.text2, valign: "middle" });
  notes(s, {
    label: "7", section: "Testing the explanation", time: "2:23 – 2:43",
    message: "Counterfactual deletion shows the explanation is faithful: 94% against 14%.",
    script: "Is the explanation faithful? We deleted the three records the model cited for a prediction and scored again. Ninety-four percent dropped out of the top twenty. Deleting three comparable records removed only fourteen percent. The records the model cites are the ones its answers depend on.",
    cue: "Give each number its own breath: ninety-four. Fourteen. Read the dark card as your last sentence.",
    background: [
      "Exact values: 94.05% against 13.83%; difference 80.19 points [77.65, 82.43].",
      "This is a faithfulness test of an explanation by intervention: change the input the explanation names and observe the output.",
      "Population: proteins promoted into the top 20 by path evidence, 2,211 instances and 1,115 proteins; 2,182 had a matched comparison.",
      "It was run on the earlier candidate list of about 115 proteins. Records are chosen without the membership label.",
    ],
  });
}

// ---------- 7. Closing ----------
function motif(s, cx, cy) {
  const spokes = [[-1.75, -1.2, true], [-2.05, -0.2, true], [-1.6, 0.95, true], [1.55, -1.1, false], [1.9, 0.15, false], [1.35, 1.2, false]];
  spokes.forEach(([dx, dy, cited]) => link(s, cx, cy, cx + dx, cy + dy, { color: cited ? T.accent4 : TINT.aqua, width: cited ? 3 : 1.5 }));
  spokes.forEach(([dx, dy, cited], i) => node(s, cx + dx, cy + dy, 0.42, i === 4
    ? { fill: T.dk1, line: T.accent5, lineWidth: 2.25 } : { fill: cited ? T.accent1 : T.accent3 }));
  node(s, cx, cy, 0.95, { fill: T.accent2, label: "p", fontSize: 22 });
}
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "Talk" });
  text(s, "CONCLUSION", { x: 0.9, y: 0.7, w: 4, h: 0.3, fontSize: 13, bold: true, color: TINT.aqua, charSpacing: 2 });
  text(s, "A prediction that can be checked does not have to be taken on faith.", { x: 0.9, y: 1.1, w: 7.7, h: 1.25, fontSize: 32, bold: true, color: TINT.cream });
  s.addShape(pres.ShapeType.line, { x: 0.9, y: 2.6, w: 1.4, h: 0, line: { color: TINT.aqua, width: 2.5 }, objectName: name("Rule") });
  text(s, "46% of a pathway's hidden members, from 20 of 10,843 candidates, with one input wrong, and evidence that passes a deletion test.", { x: 0.9, y: 2.85, w: 7.4, h: 1.35, fontSize: 21, bold: true, color: TINT.aqua });
  [["LIMITS", "Recorded links are not verified mechanisms. 125 reserved pathways remain unopened."],
   ["ETHICS", "Public data only; no patient data. Rankings can favor well-studied proteins. Outputs are hypotheses to test, not clinical evidence."]].forEach(([k, v], i) => {
    const y = 4.45 + i * 0.85;
    text(s, k, { x: 0.9, y: y + 0.03, w: 1.0, h: 0.3, fontSize: 12, bold: true, color: TINT.aqua, charSpacing: 1.5 });
    text(s, v, { x: 1.95, y, w: 6.5, h: 0.8, fontSize: 15, color: TINT.mist });
  });
  motif(s, 10.75, 3.75);
  text(s, "cited records", { x: 8.3, y: 5.15, w: 1.7, h: 0.3, fontSize: 12, color: T.accent4, align: "center" });
  notes(s, {
    label: "8", section: "Conclusion", time: "2:43 – 3:00",
    message: "The system ranks well from a partly wrong query and its evidence can be checked; the limits and ethical cautions are stated.",
    script: "46 percent recovered from a partly wrong query. Two cautions: the data favor well-studied proteins, and a ranked protein is a hypothesis, not clinical evidence. A prediction that can be checked does not have to be taken on faith. Thank you.",
    cue: "Slow down. Say the last sentence to the room, not to the screen, then stop.",
    background: [
      "Ethical considerations in the paper: only public PrimeKG data, no human subjects; bias enters through the data because well-studied proteins carry more annotations; the main risk of misuse is over-interpretation.",
      "Optional final line, in place of the cautions sentence if time allows: \"The fox tells the little prince that what matters most cannot be seen with the eyes. In medicine, our work is to make it visible.\"",
      "Next step: let one relation-aware model choose the candidates, order them, and name the supporting records.",
    ],
  });
}

// ---------- 8. Thank you ----------
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "Talk" });
  text(s, "Thank you", { x: 0.9, y: 0.8, w: 7, h: 0.9, fontSize: 48, bold: true, color: TINT.cream, valign: "middle" });
  text(s, "Questions?", { x: 0.9, y: 1.7, w: 7, h: 0.6, fontSize: 28, bold: true, color: TINT.aqua, valign: "middle" });
  [["Carol Kiekhaefer, MD, PhD", "carol.kiekhaefer@ucdenver.edu", T.accent2], ["David Velarde", "dave9003@colorado.edu", T.accent3], ["Miguel Ramirez", "mira5476@colorado.edu", T.accent1]].forEach(([who, mail, color], i) => {
    const y = 2.75 + i * 0.9;
    node(s, 1.1, y + 0.2, 0.36, { fill: color });
    text(s, [{ text: who, options: { bold: true, fontSize: 20, color: TINT.cream, breakLine: true } }, { text: mail, options: { fontSize: 14, color: TINT.mist } }], { x: 1.5, y: y - 0.12, w: 6.5, h: 0.8, valign: "middle" });
  });
  text(s, "Research mentor: Omar Alsayed   ·   CSCI 5922, Professor Alvaro Velasquez", { x: 0.9, y: 5.55, w: 8.5, h: 0.4, fontSize: 14, color: TINT.mist, valign: "middle" });
  text(s, "AI use: ChatGPT and Claude assisted with planning, code, checking, figures, and drafting. The authors verified the implementation, the references, and the results.", { x: 0.9, y: 6.05, w: 8.3, h: 0.6, fontSize: 12, italic: true, color: TINT.mist });
  motif(s, 10.75, 3.75);
  notes(s, {
    label: "9", section: "Questions", time: "after 3:00",
    message: "Leave this up during questions.",
    script: "(No script. Backup slides follow: why MOTIF, architecture details, limits, ethics and AI use, and the numbers.)",
  });
}

// =====================================================================================================
pres.addSection({ title: "Backup" });

function grid(s, items, cols, y0, h, size = 16) {
  const gap = 0.3, w = (12.13 - gap * (cols - 1)) / cols;
  items.forEach(([head, body], i) => {
    const x = 0.6 + (i % cols) * (w + gap), y = y0 + Math.floor(i / cols) * (h + gap);
    card(s, x, y, w, h);
    text(s, head, { x: x + 0.25, y: y + 0.18, w: w - 0.5, h: 0.4, fontSize: 18, bold: true, color: C.accent1, valign: "middle" });
    text(s, body, { x: x + 0.25, y: y + 0.7, w: w - 0.5, h: h - 0.85, fontSize: size });
  });
}
{
  const s = frame("Backup", "BACKUP", "Backup: why MOTIF", "The best-supported choice among the models we tested.", "B1");
  grid(s, [
    ["The task needs structure", "The pathway's own records are removed, so a model with one vector per node has nothing to stand on. A model that reasons over paths in the graph does."],
    ["State of the art for transfer", "Foundation models learn how relations interact, so they work on unseen graphs. MOTIF (ICML 2025) extends ULTRA from pairs of relations to patterns of three."],
    ["Tested, not assumed", "Same fine-tuning recipe, same 746 pathways: MOTIF recovered 0.77 points more than ULTRA (95% interval 0.50 to 1.04)."],
    ["Two cautions", "The two published checkpoints had unequal pretraining: 40,000 steps against 800,000. We did not run TRIX or BioPathNet."],
  ], 2, 1.85, 2.2);
  notes(s, {
    label: "B1", section: "Backup", time: "if asked",
    message: "MOTIF was the best-supported choice among the models we tested, not the best possible model.",
    script: "Our task removes the pathway's own links, so we need a model that reasons over the structure of the graph. Among those, the state of the art for transfer is the knowledge-graph foundation model. MOTIF extends ULTRA from pairs of relations to patterns of three, and under one recipe it recovered 0.77 points more than ULTRA on our pathways. The two checkpoints had unequal pretraining, and we did not run TRIX or BioPathNet.",
  });
}
{
  const s = frame("Backup", "BACKUP", "Backup: inside the two networks", "What is reused, what is fine-tuned, and what is trained from scratch.", "B2");
  grid(s, [
    ["MOTIF backbone (reused)", "Six relation layers and six entity layers of width 64: 181,185 weights. It conditions on the query and passes messages along typed edges, so a score comes from graph structure, not from a stored vector per node."],
    ["What we fine-tune", "Entity layers 5 and 6 and the scoring head: 2 × 16,704 + 16,641 = 50,049 weights. AdamW, learning rate 0.0001, four passes. Layers 1 to 4 keep the published weights."],
    ["Ranking network (ours)", "457 weights. One shared 8-to-8 layer reads each input's eight path-evidence values. Mean and max pooling over the five inputs make the order irrelevant. A 22-to-16-to-1 network gives the score."],
    ["Training signal", "Pairwise ranking loss: a recorded member should score above an unrecorded candidate. Five folds grouped by pathway overlap, three seeds, four draws of the five inputs."],
  ], 2, 1.85, 2.2, 15);
  notes(s, {
    label: "B2", section: "Backup", time: "if asked",
    message: "The parameter counts and training settings, in one place.",
    script: "MOTIF has about 181 thousand weights. We update about 50 thousand: the last two entity layers and the scoring head. The ranking network has 457 weights of its own and is invariant to the order of the five inputs, because it pools over them.",
    background: [
      "Per fine-tuned layer: linear 128-to-64 with bias 8,256; layer normalization 128; relation projection, a two-layer network, 8,320. Total 16,704.",
      "Scoring head: 128-to-128 with bias 16,512, then 128-to-1 with bias 129. Total 16,641.",
      "Ranking network training: AdamW, learning rate 0.003, 15 passes, batches of 64 queries, on out-of-fold scores.",
    ],
  });
}
{
  const s = frame("Backup", "BACKUP", "Backup: limits we report", "Each is stated in the paper where the result appears.", "B3");
  grid(s, [
    ["Recorded, not verified", "A path is a recorded connection that can be inspected. It is not a verified biological mechanism."],
    ["Recall against records", "A correct protein that the database has not recorded counts as an error."],
    ["Reserved pathways", "125 pathways remain unopened. Every result here is cross-validation evidence."],
    ["Deletion test", "Run on the earlier list of about 115 candidates, on proteins promoted by path evidence."],
    ["Candidate messages", "The +0.36 result used one reference seed. A three-seed rerun is planned."],
    ["Intervals", "Nominal 95% over pathway groups, not adjusted for the number of experiments."],
  ], 3, 1.85, 2.2);
  notes(s, { label: "B3", section: "Backup", time: "if asked", message: "The limits are stated in the paper.", script: "These are the limits we state in the paper. The most important is the first: a recorded link is evidence that can be checked, not proof of a mechanism." });
}
{
  const s = frame("Backup", "BACKUP", "Backup: ethical considerations and AI use", "Condensed from the paper's statements.", "B4");
  grid(s, [
    ["Data", "Only the public PrimeKG knowledge graph. No human subjects and no patient-level data. The system makes no predictions about individuals."],
    ["Bias and fairness", "Well-studied proteins carry more annotations and links, so the rankings, and Recall@20 itself, can favor them and steer follow-up toward biology that is already well documented."],
    ["Misuse", "The method ranks existing proteins; it does not design molecules. The main risk is over-interpretation. A ranked protein is a hypothesis for experiment, not evidence of a mechanism, and should not inform clinical decisions without validation."],
    ["AI use", "ChatGPT and Claude assisted with planning, code, the running and checking of experiments, figures, and drafting. The authors verified the implementation, the references, and the reported results."],
  ], 2, 1.85, 2.2, 15);
  notes(s, { label: "B4", section: "Backup", time: "if asked", message: "The ethical statement and the AI-use disclosure, as in the paper.", script: "The study uses only public data and makes no predictions about people. Bias enters through the data: well-studied proteins have more links, so they are easier to rank highly. The main risk of misuse is reading a ranked protein as a proven mechanism." });
}
{
  const s = frame("Backup", "BACKUP", "Backup: the numbers", "Recall@20 (%), 746 pathways, three seeds; 95% intervals over 436 pathway groups.", "B5");
  const head = (t, align = "center") => ({ text: t, options: { bold: true, color: C.background1, fill: { color: T.dk1 }, align } });
  const cell = (t, o = {}) => ({ text: t, options: { align: "center", ...o } });
  const rows = [
    [head("System", "left"), head("One input wrong"), head("Gain over the row above"), head("No input wrong")],
    [cell("Two rules, learned combination", { align: "left" }), cell("38.63"), cell("–"), cell("–")],
    [cell("+ fine-tuned MOTIF", { align: "left" }), cell("44.65"), cell("+6.03  [5.23, 6.81]"), cell("48.66")],
    [cell("+ path evidence", { align: "left" }), cell("45.68"), cell("+1.03  [0.72, 1.41]"), cell("49.19")],
    [cell("+ longer list (our system)", { align: "left", bold: true }), cell("46.14", { bold: true }), cell("+0.46  [0.23, 0.70]"), cell("49.75", { bold: true })],
    [cell("Random selection", { align: "left", color: C.text2 }), cell("0.18", { color: C.text2 }), cell(""), cell("")],
    [cell("Attainable maximum", { align: "left", color: C.text2 }), cell("79.35", { color: C.text2 }), cell(""), cell("")],
  ];
  s.addTable(rows, { x: 0.6, y: 1.9, w: 12.13, colW: [4.63, 2.3, 3.0, 2.2], rowH: 0.55, fontSize: 15, color: C.text1, valign: "middle", border: { type: "solid", color: TINT.border, pt: 1 }, fill: { color: T.lt1 }, margin: [0.05, 0.14, 0.05, 0.14], objectName: "Results table" });
  text(s, "Controls: scrambled evidence −0.01 [−0.09, 0.07]. Residual networks on the frozen system: separate input signals +0.13 [0.05, 0.21]; candidate messages +0.36 [0.16, 0.58].", { x: 0.6, y: 5.95, w: 12.13, h: 0.7, fontSize: 14, color: C.text2 });
  notes(s, { label: "B5", section: "Backup", time: "if asked", message: "Every number, with its interval.", script: "All rows come from one recorded experiment, and each gain is a paired difference over the same pathways." });
}

// =====================================================================================================
(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  const words = (t) => t.replace(/\([^)]*\)/g, " ").split(/\s+/).filter(Boolean).length; // words in parentheses are stage directions
  const timed = NOTES.filter((n) => /^\d:\d\d/.test(n.time));
  const total = timed.reduce((a, n) => a + words(n.script), 0);
  const md = ["# Three-minute talk: script", "", `Spoken words: ${total} (about ${(total / 140).toFixed(1)} minutes at 140 words a minute). Slide 4 is shown in four builds, 4a to 4d. David Velarde speaks slide 6; Carol Kiekhaefer speaks the rest.`, ""];
  NOTES.forEach((n) => {
    md.push(`## Slide ${n.label}: ${n.section} (${n.time})`, "", n.script, "");
    if (n.cue) md.push(`*Delivery cue:* ${n.cue}`, "");
    if (/^\d:\d\d/.test(n.time)) md.push(`*Words:* ${words(n.script)}`, "");
  });
  fs.writeFileSync(SCRIPT_MD, md.join("\n"));
  console.log(`${NOTES.length} slides; ${total} spoken words in the timed slides`);
  timed.forEach((n) => console.log(`  ${n.label.padEnd(3)} ${n.time}  ${String(words(n.script)).padStart(3)} words  ${n.section}`));
})();
