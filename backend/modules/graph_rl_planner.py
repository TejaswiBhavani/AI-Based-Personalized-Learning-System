"""
graph_rl_planner.py
===================
Graph Reinforcement Learning (GRL) planner for learning-path recommendation.

The curriculum is a directed prerequisite graph G = (V, E) (edge u -> v means
"u is a prerequisite of v").  At every step the planner chooses the next
Learning Object (LO) among the *unlocked* nodes (all prerequisites completed)
or a *review* of a completed prerequisite.  Actions are scored with a linear
action-value function over graph-derived features,

    Q(s, a) = w^T phi(s, a)                                            (Eq. 6)

where phi includes the Independent Importance Score IPS(a) (Eq. 5), the
cohesive factor S_{last,a} with the previously studied LO (Eq. 4), the
estimated readiness of a's prerequisites, the remaining knowledge gap, the
number of LOs that a unlocks and, for reviews, how long ago the LO was last
practised.  The weights are learned with semi-gradient Q-learning

    w <- w + alpha [ r + gamma max_a' Q(s', a') - Q(s, a) ] phi(s, a)

on simulated learners (backend/research/exp_paths.py).  Because the features
are graph-agnostic, a policy trained on some curricula transfers to unseen
ones (leave-one-domain-out evaluation in the paper).
"""

import json
import os
import random

import networkx as nx

FEATURE_NAMES = ["bias", "ips", "cohesion", "readiness", "gap",
                 "unlock_gain", "is_review", "staleness", "depth"]

# BKT parameters used by the planner to estimate mastery from observed answers.
BKT_PRIOR = 0.2
BKT_LEARN = 0.2
BKT_SLIP = 0.1
BKT_GUESS = 0.25

DEFAULT_WEIGHTS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "grl_weights.json")


def bkt_update(p_know, correct, slip=BKT_SLIP, guess=BKT_GUESS, learn=BKT_LEARN):
    """One Bayesian Knowledge Tracing step (posterior given the answer, then
    the learning transition)."""
    if correct:
        num = p_know * (1 - slip)
        den = num + (1 - p_know) * guess
    else:
        num = p_know * slip
        den = num + (1 - p_know) * (1 - guess)
    posterior = num / den if den > 0 else p_know
    return posterior + (1 - posterior) * learn


class GraphContext:
    """Pre-computed, graph-level quantities used as features."""

    def __init__(self, graph):
        if not nx.is_directed_acyclic_graph(graph):
            raise ValueError("GRL planner requires a DAG curriculum")
        self.G = graph
        self.nodes = list(nx.topological_sort(graph))
        self.preds = {n: set(graph.predecessors(n)) for n in graph}
        self.succs = {n: set(graph.successors(n)) for n in graph}
        self.ips = {n: self._ips(n) for n in graph}
        self.cohesion = self._cohesion_matrix()
        gens = list(nx.topological_generations(graph))
        self.depth = {}
        for i, gen in enumerate(gens):
            for n in gen:
                self.depth[n] = i / max(1, len(gens) - 1)
        self.max_out = max([len(s) for s in self.succs.values()] + [1])

    def _ips(self, n, lambda_=0.01):
        # Eq. 5 with neutral keyword density (W_k/d_k = 1)
        i_n = self.G.in_degree(n)
        o_n = self.G.out_degree(n)
        return i_n / (i_n + o_n + lambda_)

    def _cohesion_matrix(self):
        # Eq. 4: S_ij = I_ij + C_ij, normalised to [0, 1]
        und = {n: self.preds[n] | self.succs[n] for n in self.G}
        raw = {}
        for i in self.G:
            for j in self.G:
                if i == j:
                    continue
                direct = int(self.G.has_edge(i, j)) + int(self.G.has_edge(j, i))
                raw[(i, j)] = direct + len(und[i] & und[j])
        top = max(raw.values()) if raw else 1
        top = top or 1
        return {k: v / top for k, v in raw.items()}

    def unlocked(self, completed):
        return [n for n in self.nodes
                if n not in completed and self.preds[n] <= completed]


class GraphRLPlanner:
    def __init__(self, weights=None, alpha=0.02, gamma=0.9, epsilon=0.1,
                 review_threshold=0.6, seed=None):
        self.w = list(weights) if weights is not None else [0.0] * len(FEATURE_NAMES)
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.review_threshold = review_threshold
        self.rng = random.Random(seed)

    # -- persistence -------------------------------------------------------
    def save(self, path=DEFAULT_WEIGHTS_PATH, meta=None):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump({"features": FEATURE_NAMES, "weights": self.w, "meta": meta or {}}, f, indent=2)

    @classmethod
    def load(cls, path=DEFAULT_WEIGHTS_PATH, **kwargs):
        with open(path) as f:
            data = json.load(f)
        return cls(weights=data["weights"], **kwargs)

    # -- action space --------------------------------------------------------
    def candidates(self, ctx, completed, est):
        """Unlocked LOs plus reviews of weak prerequisites of unlocked LOs."""
        unlocked = ctx.unlocked(completed)
        review = set()
        for n in unlocked:
            for p in ctx.preds[n]:
                if est.get(p, BKT_PRIOR) < self.review_threshold:
                    review.add(p)
        return unlocked + sorted(review, key=ctx.nodes.index)

    def features(self, ctx, state, a):
        completed, est, last, last_seen, t = (state["completed"], state["est"], state["last"],
                                              state["last_seen"], state["t"])
        preds = ctx.preds[a]
        readiness = (sum(est.get(p, BKT_PRIOR) for p in preds) / len(preds)) if preds else 1.0
        newly = sum(1 for s in ctx.succs[a]
                    if s not in completed and (ctx.preds[s] - {a}) <= completed)
        is_review = 1.0 if a in completed else 0.0
        staleness = 0.0
        if is_review:
            staleness = min(1.0, (t - last_seen.get(a, 0)) / 20.0)
        return [
            1.0,
            ctx.ips[a],
            ctx.cohesion.get((last, a), 0.0) if last is not None else 0.0,
            readiness,
            1.0 - est.get(a, BKT_PRIOR),
            newly / ctx.max_out,
            is_review,
            staleness,
            ctx.depth[a],
        ]

    def q_value(self, phi):
        return sum(wi * xi for wi, xi in zip(self.w, phi))

    def select(self, ctx, state, greedy=False):
        cands = self.candidates(ctx, state["completed"], state["est"])
        if not cands:
            return None, None
        if not greedy and self.rng.random() < self.epsilon:
            a = self.rng.choice(cands)
            return a, self.features(ctx, state, a)
        scored = [(self.q_value(self.features(ctx, state, a)), i, a) for i, a in enumerate(cands)]
        best = max(scored)[0]
        a = self.rng.choice([c for q, _, c in scored if q == best])
        return a, self.features(ctx, state, a)

    def max_q(self, ctx, state):
        cands = self.candidates(ctx, state["completed"], state["est"])
        if not cands:
            return 0.0
        return max(self.q_value(self.features(ctx, state, a)) for a in cands)

    def update(self, phi, reward, next_max_q, terminal=False):
        target = reward + (0.0 if terminal else self.gamma * next_max_q)
        td = target - self.q_value(phi)
        self.w = [wi + self.alpha * td * xi for wi, xi in zip(self.w, phi)]
        return td

    # -- deployment ------------------------------------------------------------
    def plan_order(self, graph, completed=None, est=None):
        """
        Greedy roll-out used by the study-plan API: returns all not-yet
        completed LOs in the order the learned policy would teach them,
        assuming each recommended LO is completed before moving on.
        """
        ctx = GraphContext(graph)
        completed = set(completed or [])
        est = dict(est or {})
        state = {"completed": set(completed), "est": est, "last": None,
                 "last_seen": {}, "t": 0}
        order = []
        while True:
            unlocked = ctx.unlocked(state["completed"])
            if not unlocked:
                break
            scored = [(self.q_value(self.features(ctx, state, a)), -ctx.nodes.index(a), a)
                      for a in unlocked]
            a = max(scored)[2]
            order.append(a)
            state["completed"].add(a)
            state["est"][a] = max(state["est"].get(a, BKT_PRIOR), 0.9)
            state["last"] = a
            state["last_seen"][a] = state["t"]
            state["t"] += 1
        return order


def estimate_mastery(interaction_log):
    """BKT estimate of mastery per concept from a learner's interaction log."""
    est = {}
    for log in interaction_log or []:
        cid = log.get("concept_id")
        if cid is None or log.get("is_correct") is None:
            continue
        est[cid] = bkt_update(est.get(cid, BKT_PRIOR), bool(log.get("is_correct")))
    return est
