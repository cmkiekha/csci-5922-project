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
const TINT = { teal: "E3F3EF", gray: "EEF1F2", border: "D9E1E3", cream: "F3F1EA", mist: "C9DCDA", aqua: "7FC4BB", amber: "FFF4CC" };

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
  slideNumber: { x: 11.73, y: 6.98, w: 1.0, h: 0.3, fontSize: 10, color: C.text2, align: "right" },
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
function frame(sectionTitle, kicker, title, subtitle) {
  const slide = pres.addSlide({ masterName: "CONTENT", sectionTitle });
  slide.addText(kicker, { placeholder: "kicker" });
  slide.addText(title, { placeholder: "title" });
  slide.addText(subtitle, { placeholder: "subtitle" });
  return slide;
}

// ---------- the script: one entry per slide, written to the notes and to the script file ----------
const NOTES = [];
function notes(slide, n) {
  NOTES.push(n);
  const parts = [`Slide ${NOTES.length} · ${n.section} · target ${n.time}`, `Message: ${n.message}`, "", "SCRIPT", "", n.script];
  if (n.cue) parts.push("", `Delivery cue: ${n.cue}`);
  if (n.background) parts.push("", "Background for questions:", ...n.background.map((b) => `• ${b}`));
  slide.addNotes(parts.join("\n"));
}

// =====================================================================================================
pres.addSection({ title: "Talk" });

// ---------- 1. Title ----------
{
  const s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: "Talk" });
  text(s, "Traceable Graph Evidence", { x: 0.9, y: 1.55, w: 11.2, h: 1.1, fontSize: 60, bold: true, color: TINT.cream, valign: "middle" });
  text(s, "Completing protein pathways when one clue is wrong", { x: 0.9, y: 2.85, w: 11.5, h: 0.7, fontSize: 30, color: "E6EEF0", valign: "middle" });
  text(s, "Can a graph neural network make a prediction and show the evidence it used?", { x: 0.9, y: 4.05, w: 11.5, h: 0.5, fontSize: 20, italic: true, color: TINT.mist, valign: "middle" });
  s.addShape(pres.ShapeType.line, { x: 0.9, y: 5.45, w: 1.4, h: 0, line: { color: TINT.aqua, width: 2.5 }, objectName: name("Rule") });
  text(s, [
    { text: "Carol Kiekhaefer, MD, PhD   ·   David Velarde   ·   Miguel Ramirez", options: { fontSize: 20, color: TINT.cream, breakLine: true } },
    { text: "DEEP LEARNING  ·  CSCI 5922 FINAL PRESENTATION", options: { fontSize: 13, bold: true, color: TINT.aqua, charSpacing: 2 } },
  ], { x: 0.9, y: 5.65, w: 11, h: 0.85, paraSpaceAfter: 6 });
  notes(s, {
    section: "Opening", time: "0:00 – 0:20",
    message: "A physician acts only on what can be checked. We ask the same of a neural network.",
    script: "Good afternoon. I'm Carol Kiekhaefer, presenting with David Velarde and Miguel Ramirez. In the intensive care unit, I never acted on a recommendation I could not check. Today we ask the same of a graph neural network: can it make a prediction, and show the evidence it used?",
    cue: "Stand still for the ICU sentence. Pause one beat after the question, then click.",
  });
}

// ---------- 2. The task ----------
{
  const s = frame("Talk", "THE TASK", "The task: find a pathway's missing proteins", "Five proteins in, one of them wrong. Twenty out, chosen from 10,843.");
  const y0 = 1.85, h = 4.85;

  // what goes in
  card(s, 0.6, y0, 3.75, h);
  badge(s, 1, 0.8, y0 + 0.2);
  text(s, "What goes in", { x: 1.27, y: y0 + 0.19, w: 2.9, h: 0.38, fontSize: 16, bold: true, valign: "middle" });
  text(s, "Five proteins from one study", { x: 0.8, y: y0 + 0.68, w: 3.4, h: 0.3, fontSize: 12, color: C.text2 });
  ["A", "B", "C", "D"].forEach((l, i) => node(s, 1.13 + i * 0.68, y0 + 1.75, 0.56, { label: l, fontSize: 15 }));
  node(s, 1.13 + 4 * 0.68, y0 + 1.75, 0.56, { label: "E", fill: C.background1, line: C.accent5, lineWidth: 2.25, color: C.accent5, fontSize: 15 });
  link(s, 0.85, y0 + 2.2, 3.45, y0 + 2.2, { color: C.accent1, width: 1.5 });
  text(s, "four are pathway members", { x: 0.85, y: y0 + 2.28, w: 2.6, h: 0.3, fontSize: 12, bold: true, color: C.accent1, align: "center" });
  text(s, "one is not", { x: 3.4, y: y0 + 2.28, w: 0.9, h: 0.3, fontSize: 12, bold: true, color: C.accent5, align: "center" });
  text(s, "The system is not told which protein is wrong.", { x: 0.8, y: y0 + 3.1, w: 3.35, h: 0.75, fontSize: 16, bold: true });
  text(s, "The wrong one is chosen to look as well connected as the others.", { x: 0.8, y: y0 + 3.95, w: 3.35, h: 0.75, fontSize: 14, color: C.text2 });

  // what it can read
  const bx = 4.6;
  card(s, bx, y0, 4.5, h);
  badge(s, 2, bx + 0.2, y0 + 0.2);
  text(s, "What it can read", { x: bx + 0.67, y: y0 + 0.19, w: 3.6, h: 0.38, fontSize: 16, bold: true, valign: "middle" });
  text(s, "PrimeKG, a public biomedical knowledge graph", { x: bx + 0.2, y: y0 + 0.68, w: 4.1, h: 0.3, fontSize: 12, color: C.text2 });
  const L = bx + 0.65, M = bx + 2.25, R = bx + 3.85, r1 = y0 + 1.4, r2 = y0 + 2.2, r3 = y0 + 3.0, f1 = y0 + 1.8, f2 = y0 + 2.6;
  link(s, L, r1, R, r1, { color: C.accent3, width: 2 });          // A interacts with a hidden member
  link(s, L, r1, M, f1, { color: C.accent4, width: 2 });          // A and B share function F1 with it
  link(s, L, r2, M, f1, { color: C.accent4, width: 2 });
  link(s, M, f1, R, r1, { color: C.accent4, width: 2 });
  link(s, L, r2, M, f2, { color: C.accent4, width: 2 });          // B shares function F2 with another hidden member
  link(s, M, f2, R, r2, { color: C.accent4, width: 2 });
  link(s, L, r3, R, r3, { color: C.accent3, width: 2 });          // the wrong protein leads elsewhere
  node(s, L, r1, 0.44, { label: "A" });
  node(s, L, r2, 0.44, { label: "B" });
  node(s, L, r3, 0.44, { label: "E", fill: C.background1, line: C.accent5, lineWidth: 2.25, color: C.accent5 });
  node(s, M, f1, 0.4, { square: true, fill: C.accent4, color: C.text1, label: "F" });
  node(s, M, f2, 0.4, { square: true, fill: C.accent4, color: C.text1, label: "F" });
  node(s, R, r1, 0.44, { label: "?", fill: C.background1, line: C.accent1, lineWidth: 1.75, dash: "dash", color: C.accent1 });
  node(s, R, r2, 0.44, { label: "?", fill: C.background1, line: C.accent1, lineWidth: 1.75, dash: "dash", color: C.accent1 });
  node(s, R, r3, 0.44, { fill: C.accent6 });
  // legend, two rows of two
  const lg = y0 + 3.55;
  node(s, bx + 0.32, lg, 0.2, { label: "" });
  text(s, "supplied protein", { x: bx + 0.5, y: lg - 0.14, w: 1.6, h: 0.28, fontSize: 11, color: C.text2, valign: "middle" });
  node(s, bx + 2.62, lg, 0.2, { fill: C.background1, line: C.accent1, lineWidth: 1.25, dash: "dash" });
  text(s, "hidden member", { x: bx + 2.8, y: lg - 0.14, w: 1.65, h: 0.28, fontSize: 11, color: C.text2, valign: "middle" });
  node(s, bx + 0.32, lg + 0.32, 0.2, { square: true, fill: C.accent4 });
  text(s, "shared molecular function", { x: bx + 0.5, y: lg + 0.18, w: 1.85, h: 0.28, fontSize: 11, color: C.text2, valign: "middle" });
  link(s, bx + 2.5, lg + 0.32, bx + 2.74, lg + 0.32, { color: C.accent3, width: 2 });
  text(s, "recorded interaction", { x: bx + 2.8, y: lg + 0.18, w: 1.65, h: 0.28, fontSize: 11, color: C.text2, valign: "middle" });
  text(s, "The pathway's own membership records are removed first.", { x: bx + 0.2, y: y0 + 4.12, w: 4.1, h: 0.6, fontSize: 14, bold: true, color: C.accent5 });

  // what comes out
  const cx = 9.35;
  card(s, cx, y0, 3.38, h);
  badge(s, 3, cx + 0.2, y0 + 0.2);
  text(s, "What comes out", { x: cx + 0.67, y: y0 + 0.19, w: 2.5, h: 0.38, fontSize: 16, bold: true, valign: "middle" });
  text(s, "20", { x: cx + 0.2, y: y0 + 0.9, w: 2.98, h: 1.05, fontSize: 72, bold: true, color: C.accent1, valign: "middle" });
  text(s, "proteins returned", { x: cx + 0.2, y: y0 + 2.05, w: 2.98, h: 0.35, fontSize: 16, bold: true });
  text(s, "from 10,843 candidates", { x: cx + 0.2, y: y0 + 2.42, w: 2.98, h: 0.32, fontSize: 14, color: C.text2 });
  chip(s, "0.18% of the selection space", cx + 0.2, y0 + 2.95, 2.98);
  text(s, "Scored by Recall@20: the share of the pathway's hidden members found among the twenty.", { x: cx + 0.2, y: y0 + 3.65, w: 2.98, h: 1.0, fontSize: 14 });

  notes(s, {
    section: "The task", time: "0:20 – 0:50",
    message: "Five proteins in, one wrong; twenty out of 10,843; the pathway's own records are hidden.",
    script: "Here is the task. A pathway is the set of proteins that carry out one process in a cell, and pathway databases are incomplete. We give the system five proteins. Four belong to one pathway, one does not, and it is not told which. That pathway's own records are removed from the knowledge graph. The system must return twenty proteins, out of nearly eleven thousand, that are most likely the missing members.",
    cue: "Point left to right: the five proteins, the graph, the twenty. Touch protein E when you say \"one does not.\"",
    background: [
      "PrimeKG portion used: 10,849 proteins, 171,815 interacting pairs, 48,837 protein–function links. 10,843 proteins are eligible answers.",
      "The wrong protein is matched to the real members on interaction degree and number of function annotations.",
      "Every membership record of the held-out pathway, and of pathways that overlap it, is removed before any step runs.",
      "746 pathways are scored by five-fold cross-validation; 125 more are reserved and unopened.",
    ],
  });
}

// ---------- 3. State of the art and the system ----------
{
  const s = frame("Talk", "STATE OF THE ART AND OUR SYSTEM", "Built on the state of the art, in three steps", "Gray is reused. Teal was built and trained in this project.");
  // state of the art strip
  card(s, 0.6, 1.85, 12.13, 1.0, { fill: TINT.gray, line: TINT.gray });
  text(s, "STATE OF\nTHE ART", { x: 0.8, y: 1.85, w: 1.35, h: 1.0, fontSize: 11, bold: true, color: C.text2, valign: "middle", charSpacing: 1 });
  [["Growing a protein set", "Network propagation, DIAMOnD"], ["Biomedical knowledge graphs", "BioPathNet (2026)"], ["Graph foundation models", "ULTRA, MOTIF, TRIX"]].forEach(([a, b], i) => {
    text(s, [{ text: a, options: { bold: true, fontSize: 13, breakLine: true } }, { text: b, options: { fontSize: 13, color: C.text2 } }],
      { x: 2.2 + i * 2.85, y: 1.85, w: 2.75, h: 1.0, valign: "middle" });
  });
  s.addText("No benchmark exists\nfor this task", {
    shape: pres.ShapeType.roundRect, rectRadius: 0.06, x: 10.72, y: 2.0, w: 1.86, h: 0.7, fill: { color: C.background1 }, line: { color: C.accent2, width: 1.25 },
    color: C.accent2, bold: true, fontSize: 12, align: "center", valign: "middle", margin: 0, objectName: name("Chip"),
  });

  // three steps and the output
  const y0 = 3.1, h = 2.75, w = 3.0, xs = [0.6, 4.05, 7.5];
  card(s, xs[0], y0, w, h, { fill: TINT.teal, line: T.accent1, width: 1.5 });
  badge(s, 1, xs[0] + 0.2, y0 + 0.2);
  text(s, "Two rules narrow the field", { x: xs[0] + 0.67, y: y0 + 0.14, w: 2.2, h: 0.5, fontSize: 15, bold: true, valign: "middle" });
  text(s, "A pathway-overlap vote and a graph walk. No trained weights.", { x: xs[0] + 0.2, y: y0 + 0.82, w: 2.6, h: 1.1, fontSize: 14 });
  chip(s, "10,843 → 256 proteins", xs[0] + 0.2, y0 + 2.15, 2.6, { fill: T.lt1 });
  arrow(s, xs[0] + w + 0.075, y0 + h / 2 - 0.15);

  card(s, xs[1], y0, w, h, { fill: TINT.gray, line: T.accent6, width: 1.5 });
  badge(s, 2, xs[1] + 0.2, y0 + 0.2, C.text2);
  text(s, "MOTIF scores each one", { x: xs[1] + 0.67, y: y0 + 0.14, w: 2.2, h: 0.5, fontSize: 15, bold: true, valign: "middle" });
  text(s, "A published graph foundation model (ICML 2025).", { x: xs[1] + 0.2, y: y0 + 0.82, w: 2.6, h: 0.6, fontSize: 14 });
  s.addText([{ text: "Fine-tuned here: ", options: { bold: true } }, { text: "last 2 layers and head, 50,049 of 181,185 weights" }], {
    shape: pres.ShapeType.roundRect, rectRadius: 0.06, x: xs[1] + 0.2, y: y0 + 1.6, w: 2.6, h: 0.95, fill: { color: TINT.teal }, line: { color: T.accent1, width: 1.25 },
    color: C.text1, fontSize: 13, align: "left", valign: "middle", margin: 8, objectName: name("Card"),
  });
  arrow(s, xs[1] + w + 0.075, y0 + h / 2 - 0.15);

  card(s, xs[2], y0, w, h, { fill: TINT.teal, line: T.accent1, width: 1.5 });
  badge(s, 3, xs[2] + 0.2, y0 + 0.2);
  text(s, "A ranking network decides", { x: xs[2] + 0.67, y: y0 + 0.14, w: 2.2, h: 0.5, fontSize: 15, bold: true, valign: "middle" });
  text(s, "457 weights, trained from scratch. It combines MOTIF's score, the two rules, and path evidence.", { x: xs[2] + 0.2, y: y0 + 0.82, w: 2.6, h: 1.25, fontSize: 14 });
  chip(s, "256 → 20 proteins", xs[2] + 0.2, y0 + 2.15, 2.6, { fill: T.lt1 });
  arrow(s, xs[2] + w + 0.075, y0 + h / 2 - 0.15);

  s.addText([{ text: "Top 20", options: { fontSize: 24, bold: true, breakLine: true } }, { text: "each with its supporting records", options: { fontSize: 13 } }], {
    shape: pres.ShapeType.roundRect, rectRadius: 0.08, x: 10.95, y: y0, w: 1.78, h, fill: { color: C.text1 }, line: { color: C.text1, width: 0 },
    color: C.background1, align: "center", valign: "middle", margin: 6, objectName: name("Output"),
  });

  // what path evidence is
  node(s, 0.82, 6.38, 0.3, {});
  link(s, 0.97, 6.38, 1.27, 6.38, { color: C.accent4, width: 2 });
  node(s, 1.42, 6.38, 0.3, { square: true, fill: C.accent4 });
  link(s, 1.57, 6.38, 1.87, 6.38, { color: C.accent4, width: 2 });
  node(s, 2.02, 6.38, 0.3, { fill: C.background1, line: C.accent1, lineWidth: 1.5, dash: "dash" });
  text(s, [{ text: "Path evidence: ", options: { bold: true } }, { text: "the chains of recorded links that join a candidate to each of the five proteins." }],
    { x: 2.4, y: 6.1, w: 10.3, h: 0.56, fontSize: 15, valign: "middle" });

  notes(s, {
    section: "State of the art and our system", time: "0:50 – 1:25",
    message: "We start from the strongest published methods and add a small network that reads checkable evidence.",
    script: "The state of the art for growing a protein set is network propagation. For reasoning over knowledge graphs, it is foundation models such as ULTRA and MOTIF. No benchmark exists for our task, so we built the comparison ourselves. Our system has three steps. Two simple rules narrow the field to 256 candidates. MOTIF, which we fine-tune on pathways, scores them. Then a small ranking network that we trained from scratch makes the final selection, using the chains of recorded links that join each candidate to the five proteins.",
    cue: "Name the state of the art first, with your hand on the gray strip. Then walk the three steps left to right.",
    background: [
      "Why MOTIF: it extends ULTRA from pairs of relations to patterns of three. Under one recipe it recovered 0.77 points more than ULTRA (95% interval 0.50 to 1.04). See the backup slide.",
      "Fine-tuning starts from the authors' published weights (a checkpoint) and continues training the last two of six layers and the scoring head.",
      "The rules are a squared-overlap pathway vote and a restarting graph walk (network propagation). Their formulas have no trained weights.",
      "Path evidence has eight kinds, for example protein–function–protein. We did not run BioPathNet or TRIX.",
    ],
  });
}

// ---------- 4. Results ----------
{
  const s = frame("Talk", "RESULTS", "Every part had to earn its place", "Recall@20 on 746 held-out pathways, one input wrong. Random selection: 0.18%.");
  s.addChart(pres.charts.BAR, [{
    name: "Recall@20 (%)",
    labels: ["Two rules, learned combination", "+ fine-tuned MOTIF", "+ path evidence", "+ longer list (our system)"],
    values: [38.63, 44.65, 45.68, 46.14],
  }], {
    x: 0.6, y: 1.8, w: 7.45, h: 4.35, barDir: "col", barGapWidthPct: 55,
    chartColors: [T.accent6, T.accent1, T.accent1, T.dk1],
    showTitle: true, title: "Hidden pathway members found among the twenty (%)", titleFontSize: 13, titleColor: T.dk2, titleFontFace: "+mn-lt",
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", dataLabelFontSize: 16, dataLabelFontBold: true, dataLabelColor: T.dk1, dataLabelFontFace: "+mn-lt",
    catAxisLabelFontSize: 12, catAxisLabelColor: T.dk2, catAxisLabelFontFace: "+mn-lt",
    valAxisLabelFontSize: 12, valAxisLabelColor: T.dk2, valAxisLabelFontFace: "+mn-lt", valAxisMinVal: 0, valAxisMaxVal: 50, valAxisMajorUnit: 10,
    valGridLine: { color: TINT.border, size: 0.75 }, catGridLine: { style: "none" }, showLegend: false,
    objectName: "Recall chart",
  });
  text(s, "Our system finds 46.1% with one input wrong and 49.8% with none.", { x: 0.6, y: 6.25, w: 7.45, h: 0.4, fontSize: 14, color: C.text2, valign: "middle" });

  const x = 8.35, w = 4.38;
  card(s, x, 1.85, w, 1.45);
  text(s, "+6.03", { x: x + 0.2, y: 1.85, w: 1.55, h: 1.45, fontSize: 34, bold: true, color: C.accent1, valign: "middle" });
  text(s, [{ text: "points from the fine-tuned graph network", options: { bold: true, fontSize: 14, breakLine: true } }, { text: "95% interval 5.23 to 6.81", options: { fontSize: 12, color: C.text2 } }],
    { x: x + 1.8, y: 1.85, w: 2.4, h: 1.45, valign: "middle", paraSpaceAfter: 4 });

  card(s, x, 3.45, w, 1.75);
  text(s, "+1.03", { x: x + 0.2, y: 3.45, w: 1.55, h: 1.75, fontSize: 34, bold: true, color: C.accent1, valign: "middle" });
  text(s, [{ text: "from each candidate's own path evidence", options: { bold: true, fontSize: 14, breakLine: true } }, { text: "Swap the evidence between candidates and the gain disappears (−0.01).", options: { fontSize: 12, color: C.text2 } }],
    { x: x + 1.8, y: 3.45, w: 2.4, h: 1.75, valign: "middle", paraSpaceAfter: 4 });

  card(s, x, 5.35, w, 1.3, { fill: TINT.gray, line: TINT.gray });
  text(s, [{ text: "Inside the network: ", options: { bold: true } }, { text: "two small residual networks trained on top add +0.13 (a separate signal per input) and +0.36 (messages among candidates)." }],
    { x: x + 0.2, y: 5.35, w: w - 0.4, h: 1.3, fontSize: 13, valign: "middle" });

  notes(s, {
    section: "Results", time: "1:25 – 2:00",
    message: "The network supplies most of the gain; a candidate's own evidence supplies the rest; a control shows why.",
    script: "We kept a part only if it beat a matched alternative. Random selection would find 0.18 percent of the missing members. The two rules find 39 percent. Adding fine-tuned MOTIF brings that to 45, and path evidence with a longer list brings it to 46. The key control: when each candidate was scored with another candidate's links, the gain disappeared. The network is using each candidate's own evidence.",
    cue: "Step along the four bars as you say 39, 45, 46. Slow down for \"the gain disappeared.\"",
    background: [
      "Exact values: 38.63, 44.65, 45.68, 46.14. Gains: +6.03 [5.23, 6.81], +1.03 [0.72, 1.41], +0.46 [0.23, 0.70].",
      "All four bars come from one recorded experiment: three seeds, five folds, four draws of the five proteins. Intervals resample 436 pathway groups.",
      "Scrambled-evidence control: −0.01 [−0.09, 0.07].",
      "Residual networks: separate against merged input signals +0.13 [0.05, 0.21]; candidate messages +0.36 [0.16, 0.58], and +0.31 over the same network with messages switched off.",
      "A perfect system could reach 79.4%, because 325 pathways have more than 20 hidden members.",
    ],
  });
}

// ---------- 5. The deletion test ----------
{
  const s = frame("Talk", "TESTING THE EVIDENCE", "Its evidence can be tested, not just shown", "Delete three recorded links behind a prediction, then score it again.");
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
    text(s, "the records\nit cites", { x: x + 0.25, y: y0 + 0.85, w: 1.35, h: 0.56, fontSize: 12, color: C.text2, valign: "middle" });
    text(s, "comparable\nrecords", { x: x + 0.25, y: y0 + 1.79, w: 1.35, h: 0.56, fontSize: 12, color: C.text2, valign: "middle" });
    text(s, big, { x: x + 0.25, y: y0 + 2.6, w: 2.4, h: 1.0, fontSize: 60, bold: true, color, valign: "middle" });
    text(s, "drop out of the top 20", { x: x + 0.25, y: y0 + 3.6, w: w - 0.5, h: 0.4, fontSize: 15, bold: true, valign: "middle" });
  };
  panel(0.6, "Delete the three cited records", true, "94%", C.accent2);
  panel(5.05, "Delete three comparable records", false, "14%", C.text2);
  s.addText("The records the system cites are the ones its answers depend on.", {
    shape: pres.ShapeType.roundRect, rectRadius: 0.08, x: 9.5, y: y0, w: 3.23, h, fill: { color: C.text1 }, line: { color: C.text1, width: 0 },
    color: C.background1, bold: true, fontSize: 22, align: "left", valign: "middle", margin: 18, objectName: name("Statement"),
  });
  text(s, "2,182 matched cases in 743 pathways. Difference: 80 points (95% interval 77.6 to 82.4).", { x: 0.6, y: 6.2, w: 12.13, h: 0.4, fontSize: 13, color: C.text2, valign: "middle" });

  notes(s, {
    section: "Testing the evidence", time: "2:00 – 2:35",
    message: "The cited records are the ones the answer depends on: 94% against 14%.",
    script: "Then we tested the evidence itself. For proteins that entered the top twenty because of their links, we deleted the three records the system cited and scored again. The protein dropped out 94 percent of the time. Deleting three comparable records removed it only 14 percent of the time. The records the system cites are the ones its answers depend on.",
    cue: "Give each number its own breath: ninety-four. Fourteen. Read the dark card as your last sentence.",
    background: [
      "Exact values: 94.05% against 13.83%; difference 80.19 points [77.65, 82.43].",
      "The test covers proteins promoted into the top 20 by path evidence: 2,211 selected instances, 1,115 proteins.",
      "It was run on the earlier candidate list of about 115 proteins, before the list was extended to 256.",
      "Records are chosen without looking at whether the protein is a true member.",
    ],
  });
}

// ---------- 6. Closing ----------
function motif(s, cx, cy) {
  const spokes = [[-1.75, -1.2, true], [-2.05, -0.2, true], [-1.6, 0.95, true], [1.55, -1.1, false], [1.9, 0.15, false], [1.35, 1.2, false]];
  spokes.forEach(([dx, dy, cited]) => link(s, cx, cy, cx + dx, cy + dy, { color: cited ? T.accent4 : TINT.aqua, width: cited ? 3 : 1.5 }));
  spokes.forEach(([dx, dy, cited], i) => node(s, cx + dx, cy + dy, 0.42, i === 4
    ? { fill: T.dk1, line: T.accent5, lineWidth: 2.25 } : { fill: cited ? T.accent1 : T.accent3 }));
  node(s, cx, cy, 0.95, { fill: T.accent2, label: "p", fontSize: 22 });
}
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "Talk" });
  text(s, "CLOSING", { x: 0.9, y: 0.85, w: 4, h: 0.3, fontSize: 13, bold: true, color: TINT.aqua, charSpacing: 2 });
  text(s, "A prediction that can be checked does not have to be taken on faith.", { x: 0.9, y: 1.45, w: 7.7, h: 1.3, fontSize: 32, bold: true, color: TINT.cream });
  s.addShape(pres.ShapeType.line, { x: 0.9, y: 3.05, w: 1.4, h: 0, line: { color: TINT.aqua, width: 2.5 }, objectName: name("Rule") });
  text(s, "Our system finds nearly half of a pathway's missing proteins among 20 of 10,843 candidates, with one clue wrong, and its evidence passes a deletion test.", { x: 0.9, y: 3.35, w: 7.3, h: 1.55, fontSize: 22, bold: true, color: TINT.aqua });
  text(s, "Limits: recorded links are not verified mechanisms, and 125 reserved pathways remain unopened.", { x: 0.9, y: 5.2, w: 7.3, h: 0.75, fontSize: 16, italic: true, color: TINT.mist });
  motif(s, 10.75, 3.95);
  text(s, "cited records", { x: 8.3, y: 5.35, w: 1.7, h: 0.3, fontSize: 12, color: T.accent4, align: "center" });
  notes(s, {
    section: "Closing", time: "2:35 – 3:00",
    message: "Accurate under a wrong input, and checkable. That is what makes a prediction usable.",
    script: "So the system recovers nearly half of what the database is missing, from a partly wrong starting set, and its evidence can be checked. Two limits: these are recorded links, not verified mechanisms, and 125 reserved pathways remain unopened. A prediction that can be checked does not have to be taken on faith. Thank you.",
    cue: "Slow down. Say the last sentence to the room, not to the screen, then stop. Optional final line for Professor Velasquez, in place of the limits sentence: \"The fox tells the little prince that what matters most cannot be seen with the eyes. In medicine, our work is to make it visible.\"",
    background: [
      "Retained system: 46.14% with one input wrong, 49.75% with none. Twenty of 10,843 is 0.18% of the candidates.",
      "Next step: let one relation-aware model choose the candidates, order them, and name the supporting records.",
    ],
  });
}

// ---------- 7. Thank you ----------
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "Talk" });
  text(s, "Thank you", { x: 0.9, y: 0.9, w: 7, h: 0.9, fontSize: 48, bold: true, color: TINT.cream, valign: "middle" });
  text(s, "Questions?", { x: 0.9, y: 1.8, w: 7, h: 0.6, fontSize: 28, bold: true, color: TINT.aqua, valign: "middle" });
  [["Carol Kiekhaefer, MD, PhD", "carol.kiekhaefer@ucdenver.edu", T.accent2], ["David Velarde", "dave9003@colorado.edu", T.accent3], ["Miguel Ramirez", "mira5476@colorado.edu", T.accent1]].forEach(([who, mail, color], i) => {
    const y = 2.95 + i * 0.95;
    node(s, 1.1, y + 0.2, 0.36, { fill: color });
    text(s, [{ text: who, options: { bold: true, fontSize: 20, color: TINT.cream, breakLine: true } }, { text: mail, options: { fontSize: 14, color: TINT.mist } }], { x: 1.5, y: y - 0.12, w: 6.5, h: 0.8, valign: "middle" });
  });
  text(s, "Research mentor: Omar Alsayed   ·   CSCI 5922, Professor Alvaro Velasquez", { x: 0.9, y: 5.95, w: 8.5, h: 0.4, fontSize: 14, color: TINT.mist, valign: "middle" });
  motif(s, 10.75, 3.95);
  notes(s, {
    section: "Questions", time: "after 3:00",
    message: "Leave this up during questions.",
    script: "(No script. Backup slides follow: why MOTIF, the limits we report, and the numbers.)",
  });
}

// =====================================================================================================
pres.addSection({ title: "Backup" });

function grid(s, items, cols, y0, h) {
  const gap = 0.3, w = (12.13 - gap * (cols - 1)) / cols;
  items.forEach(([head, body], i) => {
    const x = 0.6 + (i % cols) * (w + gap), y = y0 + Math.floor(i / cols) * (h + gap);
    card(s, x, y, w, h);
    text(s, head, { x: x + 0.25, y: y + 0.18, w: w - 0.5, h: 0.4, fontSize: 18, bold: true, color: C.accent1, valign: "middle" });
    text(s, body, { x: x + 0.25, y: y + 0.7, w: w - 0.5, h: h - 0.85, fontSize: 16 });
  });
}
{
  const s = frame("Backup", "BACKUP", "Backup: why MOTIF", "The best-supported choice among the models we tested.");
  grid(s, [
    ["The task needs structure", "The pathway's own records are removed, so a model with one vector per node has nothing to stand on. A model that reasons over paths in the graph does."],
    ["State of the art for transfer", "Foundation models learn how relations interact, so they work on unseen graphs. MOTIF (ICML 2025) extends ULTRA from pairs of relations to patterns of three."],
    ["Tested, not assumed", "Same fine-tuning recipe, same 746 pathways: MOTIF recovered 0.77 points more than ULTRA (95% interval 0.50 to 1.04)."],
    ["Two cautions", "The two published checkpoints had unequal pretraining: 40,000 steps against 800,000. We did not run TRIX or BioPathNet."],
  ], 2, 1.85, 2.2);
  notes(s, {
    section: "Backup", time: "if asked",
    message: "MOTIF was the best-supported choice among the models we tested, not the best possible model.",
    script: "Our task removes the pathway's own links, so we need a model that reasons over the structure of the graph. Among those, the state of the art for transfer is the knowledge-graph foundation model. MOTIF extends ULTRA from pairs of relations to patterns of three, and under one recipe it recovered 0.77 points more than ULTRA on our pathways. The two checkpoints had unequal pretraining, and we did not run TRIX or BioPathNet.",
  });
}
{
  const s = frame("Backup", "BACKUP", "Backup: limits we report", "Each is stated in the paper where the result appears.");
  grid(s, [
    ["Recorded, not verified", "A path is a recorded connection that can be inspected. It is not a verified biological mechanism."],
    ["Recall against records", "A correct protein that the database has not recorded counts as an error."],
    ["Reserved pathways", "125 pathways remain unopened. Every result here is cross-validation evidence."],
    ["Deletion test", "Run on the earlier list of about 115 candidates, on proteins promoted by path evidence."],
    ["Candidate messages", "The +0.36 result used one reference seed. A three-seed rerun is planned."],
    ["Intervals", "Nominal 95% over pathway groups, not adjusted for the number of experiments."],
  ], 3, 1.85, 2.2);
  notes(s, { section: "Backup", time: "if asked", message: "The limits are stated in the paper.", script: "These are the limits we state in the paper. The most important is the first: a recorded link is evidence that can be checked, not proof of a mechanism." });
}
{
  const s = frame("Backup", "BACKUP", "Backup: the numbers", "Recall@20 (%), 746 pathways, three seeds; 95% intervals over 436 pathway groups.");
  const head = (t, align = "center") => ({ text: t, options: { bold: true, color: C.background1, fill: { color: T.dk1 }, align } });
  const cell = (t, o = {}) => ({ text: t, options: { align: "center", ...o } });
  const rows = [
    [head("System", "left"), head("One input wrong"), head("Gain over the row above"), head("No input wrong")],
    [cell("Two rules, learned combination", { align: "left" }), cell("38.63"), cell("–"), cell("–")],
    [cell("+ fine-tuned MOTIF", { align: "left" }), cell("44.65"), cell("+6.03  [5.23, 6.81]"), cell("48.66")],
    [cell("+ path evidence", { align: "left" }), cell("45.68"), cell("+1.03  [0.72, 1.41]"), cell("49.19")],
    [cell("+ longer list (our system)", { align: "left", bold: true }), cell("46.14", { bold: true }), cell("+0.46  [0.23, 0.70]"), cell("49.75", { bold: true })],
    [cell("Random selection", { align: "left", color: C.text2 }), cell("0.18", { color: C.text2 }), cell(""), cell("")],
  ];
  s.addTable(rows, { x: 0.6, y: 1.9, w: 12.13, colW: [4.63, 2.3, 3.0, 2.2], rowH: 0.6, fontSize: 15, color: C.text1, valign: "middle", border: { type: "solid", color: TINT.border, pt: 1 }, fill: { color: T.lt1 }, margin: [0.05, 0.14, 0.05, 0.14], objectName: "Results table" });
  text(s, "Controls: scrambled evidence −0.01 [−0.09, 0.07]. Residual networks on the frozen system: separate input signals +0.13 [0.05, 0.21]; candidate messages +0.36 [0.16, 0.58].", { x: 0.6, y: 5.75, w: 12.13, h: 0.8, fontSize: 14, color: C.text2 });
  notes(s, { section: "Backup", time: "if asked", message: "Every number, with its interval.", script: "All four rows come from one recorded experiment, and each gain is a paired difference over the same pathways." });
}

// =====================================================================================================
(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  const words = (t) => t.split(/\s+/).filter(Boolean).length;
  const main = NOTES.filter((n) => /^\d:\d\d/.test(n.time));
  const total = main.reduce((a, n) => a + words(n.script), 0);
  const md = ["# Three-minute talk: script", "", `Spoken words: ${total} (about ${(total / 140).toFixed(1)} minutes at 140 words a minute).`, ""];
  NOTES.forEach((n, i) => {
    md.push(`## Slide ${i + 1}: ${n.section} (${n.time})`, "", n.script, "");
    if (n.cue) md.push(`*Delivery cue:* ${n.cue}`, "");
    if (/^\d:\d\d/.test(n.time)) md.push(`*Words:* ${words(n.script)}`, "");
  });
  fs.writeFileSync(SCRIPT_MD, md.join("\n"));
  console.log(`${NOTES.length} slides; ${total} spoken words in the timed slides`);
  main.forEach((n) => console.log(`  ${n.time}  ${String(words(n.script)).padStart(3)} words  ${n.section}`));
})();
