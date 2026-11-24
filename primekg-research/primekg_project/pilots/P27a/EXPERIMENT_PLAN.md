# P27a: experiment plan

Written 21 November 2026, before any evidence arm was fitted.

## In plain language

**Where we are.** The system to beat is a graph neural network (MOTIF) whose score is combined with two simple
rules. Under the strict test it recovers 44.65% of hidden pathway members. The rules add about one point to
the network, so the network's final score does not carry everything the graph offers.

**The idea.** Both rules look at *paths*: chains of recorded connections from a supplied protein to a
candidate, such as "supplied protein interacts with a protein that shares a pathway with the candidate". But
each rule boils all of that down to one number per candidate. Two things are thrown away: which of the five
supplied proteins the support came from, and what kind of connection it was.

Consider two candidates with the same total support:

| Candidate | From protein A | B | C | D | E | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| X | 2 | 2 | 1 | 1 | 0 | 6 |
| Y | 0 | 0 | 0 | 0 | 6 | 6 |

A total cannot tell X from Y. A model that sees the separate columns can learn whether the difference
matters. We do not assume X is better. In the hard setting one supplied protein is a deliberate impostor, so
support that comes from a single protein might deserve less trust, or it might not.

**The question.** Does path evidence, kept separate for each supplied protein, improve the ranking beyond the
network-plus-rules system? And if it does, is it the separation that helps, and does it matter that each
candidate gets its own evidence?

**How we will know.** Four systems are compared on the same queries, the same candidate lists and the same
training splits:

| System | What it is given | What the comparison tests |
| --- | --- | --- |
| Baseline | MOTIF's score and the two rule scores | The established system |
| Evidence, summed | Baseline plus path evidence added up over the five supplied proteins | Whether path evidence helps at all |
| Evidence, by supplied protein | Baseline plus the separate contributions | Whether keeping the source adds value |
| Evidence, scrambled | The same model as the previous row, with each candidate given another candidate's evidence | Whether correctly assigned evidence is what helps |

**What this experiment is not.** The graph network is frozen here. P27a tests whether an ingredient is useful
before P27b tries to put it inside the network. Path features and neural networks over unordered sets are
established methods. Any contribution lies in this adaptation and in what survives the controls.

## Record

- **Experiment:** P27a, clue-resolved path evidence added after a frozen graph network. Second experiment of
  the sequence P26, P27a, conditional P27b, reserved-pathway confirmation.
- **Stage:** Training-pathway comparison with nested group folds. Development and selection evidence, not
  confirmation. No development or reserved pathway is read.
- **Data and policy:** 746 training pathways in 436 overlap groups; the five P24 folds, nested as in P26; seeds
  11, 17, 31; clue draws 20 to 23. Strict evidence policy `strict-v1` throughout: all evidence for a query is
  computed from the membership records left after deleting the query's own overlap group and the held-out folds
  of the model in question.
- **Frozen inputs:** the MOTIF scores, rule scores and candidate lists saved by P26 amendment 1, and its
  fine-tuned checkpoints. Nothing about the network is refitted.

### Path evidence (frozen)

For each supplied protein and each candidate, eight numbers, one per path type:

| Type | Path from the supplied protein to the candidate |
| --- | --- |
| P | They interact |
| PP | They share an interaction partner |
| F | They share a molecular function term |
| M | They share a visible training pathway |
| PF | A partner of the supplied protein shares a function term with the candidate |
| FP | A protein sharing a function term with the supplied protein interacts with the candidate |
| PM | A partner of the supplied protein shares a visible pathway with the candidate |
| MP | A protein sharing a visible pathway with the supplied protein interacts with the candidate |

- **Counting.** Degree-weighted path counts with damping 0.5 (Himmelstein et al., eLife 2017): each path is
  down-weighted by the degrees of the nodes it passes through, so that hubs do not dominate.
- **Simple paths only.** A path may not revisit a protein. The three-step types subtract the walks that do.
- **Scaling.** Per query and type: inverse hyperbolic sine of the count divided by the query's mean.
- **Source of pathway information.** Types M, PM and MP use only the reduced membership records.

### Systems (frozen)

- **baseline:** the P26 amendment 1 arm `motif_rules` (129 parameters), refitted here so that it can also be
  scored on clean input. Gate: the refit must reproduce the committed strict hits on every row.
- **baseline_desc:** the arm `motif_rules_desc` (177 parameters), a secondary comparator. An advance that only
  reproduces what degree and annotation counts already give is not an advance.
- **evidence_by_clue, evidence_summed, evidence_scrambled:** one module, 457 parameters. A small layer reads
  each (candidate, supplied protein) row of eight numbers and produces eight features. These are pooled over
  the five supplied proteins by mean and maximum, so their order cannot matter. A second layer reads the pooled
  evidence beside the baseline's six inputs and gives one score. Same optimiser, learning rate (0.003), passes
  (15), batch (64 queries), weight decay and pairwise loss as the baseline. No tuning.
  - *summed:* the five contributions are added before scaling and the total is placed in all five slots.
  - *scrambled:* candidates in a query are sorted by number of interaction partners and cut into blocks of
    four. Within a block each candidate receives the next one's evidence table. Nobody keeps their own table,
    donors have similar connectivity, and the set of tables in the query is unchanged. The same assignment is
    used in training and evaluation. Reordering the five supplied proteins would not be a control, because the
    model ignores their order by design.

### Inputs

Trained on hard input (four genuine clues and one impostor), as every system so far. Evaluated on hard input
and on clean input (five genuine clues). Clean-input lists are rebuilt under the strict policy and scored by
the saved strict MOTIF models. Within each input condition every system ranks the same candidate list.

### Decision rules (declared before any evidence arm is fitted)

- **Primary performance screen.** evidence_by_clue minus baseline, hard input, paired within pathway: the 95%
  interval is above zero. Half a point is the planning value only, not a requirement on the estimate.
- **Clean-input safeguard.** The same difference on clean input has its lower end above −0.5 points.
- **Mechanism contrasts.** evidence_by_clue minus evidence_summed (is it the separation?), and
  evidence_by_clue minus evidence_scrambled (is it the correct assignment?).

Passing the screen establishes a performance gain. It does not establish why. The outcome is read from this
table, checked in this order:

| Outcome | Reading and next action |
| --- | --- |
| Primary interval includes zero and lies wholly below +0.5 | No useful gain. Stop this addition; use the remaining errors to choose the next hypothesis |
| Primary interval includes zero and reaches +0.5 or more | Unresolved. Run the predefined extension once |
| Primary passes, clean-input safeguard fails | Gain on hard input only. Do not advance |
| Primary passes, by_clue minus scrambled includes zero | Gain not shown to depend on correctly assigned evidence. No path-reasoning claim; examine capacity |
| Primary passes, scrambled control passes, by_clue minus summed includes zero | Path evidence helps; the separation is not shown to add. Carry the simpler summed form forward |
| All four hold | Advance evidence kept separate by supplied protein to P27b and to the evidence-deletion test |

**Predefined extension.** Four further clue draws (24 to 27) for every training pathway, with everything else
unchanged, analysed over all eight draws. Run at most once.

### Secondary, descriptive

evidence_by_clue against baseline_desc; evidence_summed and evidence_scrambled against baseline; every system
on clean input; the primary by seed.

### Software gates, run before any evidence arm is fitted

1. **Self-test** (`results/selftest.json`). The matrix formulas for all eight path types equal a separately
   written brute-force enumeration of simple paths on 1,045 (supplied protein, candidate) pairs from 30 queries,
   222 of them with a direct interaction, where the corrections matter. Pathway evidence differs from what the
   lenient records would give on 30 of 30 queries; interaction and function evidence on none. The scrambling
   assignment is one-to-one, leaves nobody with their own evidence, and preserves the set of tables. The module's
   output does not change when the supplied proteins are reordered, and does change when candidates swap evidence.
2. **Comparator gate** (`results/comparator_gate.json`). Both refitted comparators reproduce the committed
   strict hits on all 8,952 rows.

Recorded in full: the first run of the self-test failed. The scrambling code merged a leftover candidate into
the wrong block, which left 20 candidates with their own evidence and made the assignment not one-to-one in 5
of 30 queries. The check caught it, the code was fixed, and the self-test was rerun.

### What has already been seen

All of P26 under both policies, including the comparators' strict results. The self-test and the comparator
gate. No result of any evidence arm, on hard or clean input.

### Precision to expect

From `P26/planning/power.py`, with these 746 pathways and four draws: a contrast between two closely related
combiners has a standard deviation of about 0.06 to 0.07 points, and a contrast like fusion against MOTIF alone
about 0.15. A true gain of half a point should be detected almost always; a gain of a quarter point most of
the time for closely related systems.

### What it cannot show

That the same evidence helps inside the network (P27b). Anything on development or reserved pathways. That a
cited path is a biological mechanism: the evidence is traceable to recorded links in the database and no more.
Whether the model's prediction depends on a cited path: that is the later evidence-deletion test, which will
compare deleting cited evidence with deleting a matched number and type of unique graph edges.

### Compute

Evidence tables for 14,920 hard-input records and 2,984 clean-input queries (about 14 milliseconds each); 30
comparator fits and 45 evidence fits. About 30 minutes on two CPU cores.

## Files

`p27a.py`, `protocol.json`, `results/`. After the run: `recheck.py`, `figures.py`, `RESULTS_NOTE.md`.
