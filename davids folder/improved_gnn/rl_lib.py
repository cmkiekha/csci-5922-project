"""Helpers for run_rl.py: pathway completion as a 20-pick game, played by the baseline GNN.

The GNN is the agent's backbone. Every decision is made by running fine-tuned MOTIF (the baseline network) on
the query graph, with every protein picked so far marked exactly the way the baseline marks the five clues: an
edge from the query node (node 0) to that protein, on the membership relation and its inverse. So after each
pick the GNN "sees" a bigger clue set and re-scores the remaining candidates.

On top of MOTIF's node states sit three small heads:
  * policy head  = MOTIF's own scoring head (unchanged), softmax over the candidates not yet picked
  * value head   = new MLP on pooled MOTIF states: how many more true members will the next picks find?
  * member head  = two numbers (scale, shift) that turn a MOTIF score into a probability of membership;
                   used only by the tree search, which cannot look at the answers
"""
import io
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "baseline_gnn"))
from baseline_lib import B, C, data, log  # noqa: E402,F401  (team package and baseline helpers, unchanged)
import baseline_lib as L  # noqa: E402

torch.set_num_threads(1)
FIRST = 1 + C.N_CLUES  # node index of candidate 0 in the query graph (node 0 = query node, then 5 clues)


# ---------------------------------------------------------------------------
# The game
# ---------------------------------------------------------------------------
class PathwayEnv:
    """One query as a game. State: the picks so far. Action: one candidate not yet picked (and visible).
    Reward: +1 if the pick is a hidden pathway member. 20 picks, so the total reward is hits@20."""

    def __init__(self, row, k=C.TOP_K):
        self.row, self.k = row, k
        self.reset()

    def reset(self):
        self.picked = []
        self.hits = 0
        return self.picked

    def legal_actions(self):
        ok = self.row["visible"].copy()
        ok[self.picked] = False
        return np.flatnonzero(ok)

    @property
    def done(self):
        return len(self.picked) >= self.k or len(self.legal_actions()) == 0

    def step(self, j):
        assert self.row["visible"][j] and j not in self.picked, "illegal pick"
        self.picked.append(int(j))
        reward = int(self.row["target"][j])
        self.hits += reward
        return reward, self.done

    @property
    def recall(self):
        return self.hits / self.row["den"]


def mark(adj, picks):
    """Adjacency with each picked candidate attached to the query node like a clue (relation 0 and inverse 3)."""
    if len(picks) == 0:
        return adj
    nodes = torch.as_tensor([FIRST + j for j in picks], dtype=torch.long)
    zero = torch.zeros_like(nodes)
    out = list(adj)
    n = adj[0].shape[0]
    for r, (rows, cols) in ((0, (zero, nodes)), (3, (nodes, zero))):
        extra = torch.sparse_coo_tensor(torch.stack([rows, cols]), torch.ones(len(nodes)), (n, n))
        out[r] = (adj[r] + extra).coalesce()
    return out


# ---------------------------------------------------------------------------
# The network: fine-tuned MOTIF + policy / value / member heads
# ---------------------------------------------------------------------------
class PolicyValueNet(B.Ranker):
    """Baseline MOTIF (layers 5-6 + scoring head trainable, as in the baseline) with a value head and member head."""

    def __init__(self, seed=11):
        super().__init__("motif", seed, "partial")
        torch.manual_seed(seed)
        self.value_mlp = nn.Sequential(nn.Linear(5 * 64 + 2, 64), nn.ReLU(), nn.Linear(64, 1))
        self.member = nn.Parameter(torch.tensor([1.0, -2.0]))  # p(member) = sigmoid(a * score + b)

    def gnn_params(self):
        return [p for p in self.model.parameters() if p.requires_grad]

    def head_params(self):
        return list(self.value_mlp.parameters()) + [self.member]

    def states(self, row, picks=()):
        """MOTIF node states for the query graph with `picks` marked as extra clues.
        With no picks this is exactly the baseline (cached frozen layers 1-4, then layers 5-6)."""
        view = row["views"]["motif"]
        rel = view["rel"]
        boundary = torch.zeros_like(view["h"])
        boundary[0] = rel[0, 0]
        if len(picks):
            adj = mark(row["adj"], picks)
            with torch.no_grad():  # layers 1-4 are frozen, but they must see the new marks too
                h = boundary
                for layer in self.model.entity_model.layers[:C.FROZEN_LAYERS]:
                    h = B.step(layer, h, boundary, rel, adj)
        else:
            adj, h = row["adj"], view["h"]
        for layer in self.model.entity_model.layers[C.FROZEN_LAYERS:]:
            h = B.step(layer, h, boundary, rel, adj)
        return h

    def evaluate(self, row, picks=(), k=C.TOP_K):
        """One GNN pass. Returns (scores for every candidate = policy logits, value estimate)."""
        h = self.states(row, picks)
        n = len(row["pool"])
        cand = h[FIRST:FIRST + n]
        rel = row["views"]["motif"]["rel"][0, 0]
        score = self.model.entity_model.mlp(torch.cat([cand, rel.expand(n, -1)], -1)).squeeze(-1)
        legal = torch.as_tensor(row["visible"]).clone()
        legal[list(picks)] = False
        hd = h.detach()  # the value head reads the GNN's states but does not train the GNN
        c = hd[FIRST:FIRST + n]
        picked = c[list(picks)].mean(0) if len(picks) else torch.zeros(64)
        feats = torch.cat([hd[0], hd[1:FIRST].mean(0), picked, c[legal].mean(0), c[legal].max(0).values,
                           torch.tensor([(k - len(picks)) / k, len(picks) / k])])
        return score, self.value_mlp(feats).squeeze(-1)

    def member_prob(self, score):
        return torch.sigmoid(self.member[0] * score + self.member[1])


def load(weights, seed=11):
    """Policy/value net with the baseline's fine-tuned MOTIF weights (new heads freshly initialised)."""
    net = PolicyValueNet(seed)
    state = torch.load(weights, weights_only=True)
    missing, unexpected = net.load_state_dict(state, strict=False)
    assert not unexpected and all(k.startswith(("value_mlp", "member")) for k in missing), (missing, unexpected)
    return net.eval()


# ---------------------------------------------------------------------------
# Playing the game
# ---------------------------------------------------------------------------
def best(score, legal, row, kg):
    """Highest-scoring legal candidate, ties broken exactly as the baseline's Recall@20 does."""
    s = np.asarray(score, dtype=np.float64)[legal]
    return int(legal[np.lexsort((kg.tie[row["pool"][legal]], -s))[0]])


@torch.no_grad()
def play_greedy(net, row, kg, refresh=1):
    """Pick the top candidate, mark it, re-score, repeat. refresh = re-run the GNN every this many picks
    (0 = never, which is the baseline's one-shot top 20)."""
    env = PathwayEnv(row)
    score = None
    while not env.done:
        if score is None or (refresh and len(env.picked) % refresh == 0):
            score = net.evaluate(row, env.picked)[0].numpy()
        env.step(best(score, env.legal_actions(), row, kg))
    return env


def play_sampled(net, row, refresh=1, temperature=1.0, rng=None):
    """One episode sampled from the policy, keeping what REINFORCE needs (with gradients)."""
    env = PathwayEnv(row)
    steps = []  # (log prob, entropy, value at the last refresh, reward collected since that refresh)
    while not env.done:
        if not steps or (refresh and len(env.picked) % refresh == 0):
            score, value = net.evaluate(row, env.picked)
            since = 0.0
        legal = torch.as_tensor(env.legal_actions())
        logp = torch.log_softmax(score[legal] / temperature, 0)
        i = torch.multinomial(logp.exp(), 1, generator=rng).item()
        entropy = -(logp.exp() * logp).sum()
        reward, _ = env.step(int(legal[i]))
        steps.append((logp[i], entropy, value, since, reward))
        since += reward
    return env, steps


def reinforce_loss(steps, entropy_coef, value_coef):
    """Policy gradient with the value head as baseline: push up picks that did better than the value head
    expected, push down picks that did worse. The value head learns to predict hits still to come."""
    rewards = np.array([s[4] for s in steps], dtype=np.float32)
    to_go = torch.tensor(np.cumsum(rewards[::-1])[::-1].copy())  # hits from this pick to the end
    expected = torch.stack([s[2] - s[3] for s in steps])  # value head's guess at this pick
    advantage = (to_go - expected).detach()
    policy = -(torch.stack([s[0] for s in steps]) * advantage).mean()
    entropy = torch.stack([s[1] for s in steps]).mean()
    value = ((torch.stack([s[2] for s in steps]) - (to_go + torch.tensor([s[3] for s in steps]))) ** 2).mean()
    return policy - entropy_coef * entropy + value_coef * value, float(advantage.abs().mean())


def train_on_own_picks(net, kg, rows_for_draw, draws, seed=11, lr=C.LR, positions=2):
    """Teach the GNN to read a clue set that contains its own earlier picks (imitation with a teacher who knows
    the answers, in the style of DAgger / AlphaZero's policy target). For every training query: the current GNN
    plays a greedy 20-pick game with picks fed back; at `positions` random points of that game, the GNN is
    trained with the baseline's own pairwise loss to rank the members not yet picked above the other candidates
    not yet picked. Same optimiser, learning rate and clipping as the baseline."""
    params = net.gnn_params()
    opt = torch.optim.AdamW(params, lr=lr, weight_decay=C.WEIGHT_DECAY)
    rng = np.random.default_rng(seed)
    losses = []
    for draw in draws:
        rows = rows_for_draw(draw)
        epoch = []
        for n, i in enumerate(rng.permutation(len(rows))):
            row = rows[i]
            net.eval()
            picks = play_greedy(net, row, kg, refresh=1).picked
            net.train()
            for t in rng.integers(0, len(picks), positions):
                legal = row["visible"].copy()
                legal[picks[:t]] = False
                positive = torch.tensor(row["target"] & legal)
                negative = torch.tensor(legal & ~row["target"])
                if not positive.any() or not negative.any():
                    continue
                score = net.evaluate(row, picks[:t])[0]
                loss = nn.functional.softplus(score[negative][None, :] - score[positive][:, None]).mean()
                opt.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(params, C.CLIP)
                opt.step()
                epoch.append(float(loss.detach()))
            if (n + 1) % 500 == 0:
                log(f"    draw {draw}: {n + 1} of {len(rows)} games, loss {np.mean(epoch[-500:]):.4f}")
        losses.append(float(np.mean(epoch)))
    return net.eval(), losses


def train_reinforce(net, rows_for_draw, draws, seed=11, lr=1e-5, head_lr=1e-3, refresh=1, entropy_coef=0.01,
                    value_coef=0.5):
    """REINFORCE fine-tuning of the GNN policy (MOTIF layers 5-6 + scoring head, as in the baseline) and the
    value head. Same schedule as the baseline's fine_tune: one pass per training draw, seeded order, AdamW,
    gradient clipping. Every query is played once as a sampled 20-pick game with picks fed back into the GNN."""
    opt = torch.optim.AdamW([dict(params=net.gnn_params(), lr=lr), dict(params=net.head_params(), lr=head_lr)],
                            weight_decay=C.WEIGHT_DECAY)
    params = net.gnn_params() + net.head_params()
    rng = np.random.default_rng(seed)
    gen = torch.Generator().manual_seed(seed)
    history = []
    net.train()
    for draw in draws:
        rows = rows_for_draw(draw)
        hits, adv = [], []
        for n, i in enumerate(rng.permutation(len(rows))):
            env, steps = play_sampled(net, rows[i], refresh, rng=gen)
            loss, a = reinforce_loss(steps, entropy_coef, value_coef)
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, C.CLIP)
            opt.step()
            hits.append(env.hits)
            adv.append(a)
            if (n + 1) % 250 == 0:
                log(f"    draw {draw}: {n + 1} of {len(rows)} games, sampled hits {np.mean(hits[-250:]):.2f}, "
                    f"mean |advantage| {np.mean(adv[-250:]):.2f}")
        history.append(dict(draw=draw, sampled_hits=float(np.mean(hits)), mean_abs_advantage=float(np.mean(adv))))
    return net.eval(), history


def fit_heads(net, rows, kg, epochs=2, lr=1e-3, seed=11, refresh=1):
    """Train only the value and member heads (the GNN is untouched) on greedy games of the training queries.
    Value target: hits still to come from each position. Member target: is each candidate a hidden member."""
    torch.manual_seed(seed)
    opt = torch.optim.Adam(net.head_params(), lr=lr)
    rng = np.random.default_rng(seed)
    games = []
    with torch.no_grad():
        for row in rows:
            env = play_greedy(net, row, kg, refresh)
            games.append(env.picked)
    hist = []
    for _ in range(epochs):
        tot = []
        for i in rng.permutation(len(rows)):
            row, picks = rows[i], games[i]
            t = rng.integers(0, len(picks))  # one random position of the game per query per epoch
            score, value = net.evaluate(row, picks[:t])
            score = score.detach()  # only the heads learn here
            to_go = float(row["target"][picks[t:]].sum())
            legal = row["visible"].copy()
            legal[picks[:t]] = False
            p = net.member_prob(score[legal])
            bce = nn.functional.binary_cross_entropy(p, torch.tensor(row["target"][legal], dtype=torch.float32))
            loss = (value - to_go) ** 2 / 10 + bce
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot.append(float(loss.detach()))
        hist.append(float(np.mean(tot)))
    return hist


# ---------------------------------------------------------------------------
# Tree search (PUCT, AlphaZero-style), without peeking at the answers
# ---------------------------------------------------------------------------
class Node:
    __slots__ = ("picks", "actions", "prior", "reward", "N", "W", "children", "value")

    def __init__(self, picks):
        self.picks, self.children = picks, {}


@torch.no_grad()
def expand(net, row, node, width, k):
    score, value = net.evaluate(row, node.picks, k)
    legal = row["visible"].copy()
    legal[node.picks] = False
    legal = np.flatnonzero(legal)
    top = legal[np.argsort(-score.numpy()[legal], kind="stable")[:width]]  # only the GNN's top `width` moves
    node.actions = top
    node.prior = torch.softmax(score[top], 0).numpy()
    node.reward = net.member_prob(score[top]).numpy()  # the GNN's own guess of each move's reward
    node.N = np.zeros(len(top))
    node.W = np.zeros(len(top))
    node.value = max(float(value), 0.0)
    return node.value


@torch.no_grad()
def search(net, row, kg, sims=16, width=8, c_puct=1.5, k=C.TOP_K, budget=None):
    """At each of the 20 picks: run `sims` simulations from the current position, then take the most-visited move.
    A simulation walks down the tree by PUCT (prior x exploration + estimated hits so far), expands one new
    position with a GNN pass, and backs up (estimated reward of each move + value head at the leaf).
    The answers are never used: rewards inside the tree are the member head's probabilities.
    `budget` = only search for the first this many picks, then continue greedily (cheaper)."""
    env = PathwayEnv(row)
    root = Node([])
    expand(net, row, root, width, k)
    while not env.done:
        if budget is not None and len(env.picked) >= budget:
            score = net.evaluate(row, env.picked)[0].numpy()
            env.step(best(score, env.legal_actions(), row, kg))
            continue
        for _ in range(sims):
            node, path = root, []
            while True:
                total = node.N.sum()
                q = np.where(node.N > 0, node.W / np.maximum(node.N, 1), 0.0)
                u = c_puct * node.prior * math.sqrt(total + 1) / (1 + node.N)
                a = int(np.argmax(node.reward + q + u))
                path.append((node, a))
                if len(node.picks) + 1 >= k:
                    leaf = 0.0
                    break
                child = node.children.get(a)
                if child is None:
                    child = node.children[a] = Node(node.picks + [int(node.actions[a])])
                    leaf = expand(net, row, child, width, k)
                    break
                node = child
            g = leaf
            for nd, a in reversed(path):  # back up: W stores hits expected after taking move a
                nd.N[a] += 1
                nd.W[a] += g
                g += nd.reward[a]
        a = int(np.argmax(root.N + 1e-6 * root.prior))  # most visited; prior breaks ties
        env.step(int(root.actions[a]))
        if env.done:
            break
        if a in root.children:  # reuse the subtree already searched
            root = root.children[a]
        else:
            root = Node(env.picked.copy())
            expand(net, row, root, width, k)
    return env


# ---------------------------------------------------------------------------
# Evaluation in parallel worker processes (each worker builds its own query graphs; Windows-safe)
# ---------------------------------------------------------------------------
_W = {}


def _init_eval(blobs):
    torch.set_num_threads(1)
    L._init()
    _W["nets"] = {}
    for name, blob in blobs.items():
        net = PolicyValueNet()
        net.load_state_dict(torch.load(io.BytesIO(blob), weights_only=True))
        _W["nets"][name] = net.eval()


def _eval_one(job):
    (u, draw, held), arms = job
    kg = L._STATE["kg"]
    row = torch.load(io.BytesIO(L._build((u, draw, held))), weights_only=False)
    out = []
    for arm, (net_name, how, opts) in arms.items():
        net = _W["nets"][net_name]
        env = search(net, row, kg, **opts) if how == "mcts" else play_greedy(net, row, kg, **opts)
        out.append(dict(arm=arm, path=row["path"], group=row["group"], draw=row["draw"], hidden=row["den"],
                        on_list=int(row["target"].sum()), hits=env.hits, recall=env.recall,
                        seq=[int(row["target"][j]) for j in env.picked]))
    return out


def evaluate_parallel(jobs, nets, arms, workers):
    """jobs: (pathway, draw, held) as in the baseline. nets: name -> net. arms: arm -> (net name, 'greedy'|'mcts', opts)."""
    blobs = {}
    for name, net in nets.items():
        buf = io.BytesIO()
        torch.save(net.state_dict(), buf)
        blobs[name] = buf.getvalue()
    main = sys.modules["__main__"]
    saved = main.__dict__.pop("__file__", None)  # same Windows trick as baseline_lib.build_rows
    records = []
    try:
        with ProcessPoolExecutor(max_workers=workers, initializer=_init_eval, initargs=(blobs,)) as ex:
            for i, recs in enumerate(ex.map(_eval_one, [(j, arms) for j in jobs], chunksize=4)):
                records += recs
                if (i + 1) % 100 == 0:
                    log(f"  scored {i + 1} of {len(jobs)} queries")
    finally:
        if saved is not None:
            main.__file__ = saved
    return records
