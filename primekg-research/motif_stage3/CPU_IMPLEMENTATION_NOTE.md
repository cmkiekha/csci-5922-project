# CPU implementation correction

The pinned upstream source is `motif/rspmm/source/rspmm.cpp`, commit
`30b2ff3c64892a14f1715b3e929855fc1abd2c81`. In its CPU forward routine,
`nnz = edge_index.size(0)` evaluates to 2 for a 2-by-E edge array. The final
output row uses that value as its end pointer, so its incoming messages are
omitted when its starting pointer exceeds 2. Earlier rows use the next row's
pointer and are unaffected directly. Later layers can propagate the effect.
The CPU backward routine uses the same edge-count convention.

This is a finding about this pinned CPU implementation, not a claim about
the paper's GPU experiments or about every MOTIF implementation.

`pilot.step` uses six sparse adjacency matrices and explicitly applies the
same DistMult relation projections, summed messages, boundary injection,
linear transformation, layer normalization, ReLU, and residual update.
Matrices follow the released fused operator's edge orientation. No incoming
messages are omitted. `checks.py` compares outputs and input gradients with
an explicit per-edge reference that includes duplicate edges.

`verify_upstream.py` provides an independent comparison with the native CPU
operator. Adding one isolated final node puts the upstream defect on a node
with no incoming edges, leaving every actual node correctly computed. On a
preselected development query, the corrected sparse implementation agreed
with that native reference to 1.43e-6 in its largest logit difference. The
unmodified CPU result differed by up to 0.02364 on the same graph. This is a
one-query implementation check, not an estimate of the overall recall impact.

The earlier 64-candidate cached prediction was separately reproduced with
the unmodified native code (maximum logit discrepancy 2.38e-7). It was not
silently rewritten. All new neural arms, including the newly computed frozen
baseline, use the corrected computation. Their differences therefore do not
mix corrected and uncorrected operators. Earlier reported recall values must
not be numerically compared with this experiment without matching the query,
candidate pool, graph, operator, and scoring protocol.

The normal pilot does not compile or depend on the native RSPMM extension.
Only the optional upstream parity check needs Ninja and a C++ compiler.
