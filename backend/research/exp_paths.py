"""
exp_paths.py
============
E5  Learning-path sequencing on the seven curriculum graphs of the project.

Policies
  random_topo     random valid topological order
  kahn_topo       deterministic topological sort (original study-plan order)
  ips_review      IPS-ordered generations + recent-error review queue
                  (current StudyPlanGenerator logic)
  greedy_cohesion next unlocked LO with the highest cohesion S (Eq. 4)
  grl             feature-based Q-learning planner (Eq. 6), trained on the
                  *other* six graphs (leave-one-domain-out)

Learner model (cognition only): BKT latent knowledge, prerequisite readiness,
optional transfer between cohesive consecutive LOs and optional forgetting.
A LO is completed after two consecutive correct answers.  The trained weights
(all seven graphs) are exported to data/grl_weights.json for deployment.
"""

import json
import math
import os
import random
import sys

import networkx as nx
import numpy as np

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)

from modules.graph_rl_planner import (BKT_PRIOR, FEATURE_NAMES, GraphContext,  # noqa: E402
                                      GraphRLPlanner, bkt_update)
from modules.knowledge_graph import KnowledgeGraph  # noqa: E402
from research.learner_sim import LEVEL_DIFFICULTY  # noqa: E402
from research.stats_utils import mean_ci, paired_effect, paired_permutation_p  # noqa: E402

RESULTS = os.path.join(BACKEND, "research", "results")
DOMAINS = ["mathematics", "programming", "data_science", "biology", "geography", "physics", "orange"]
POLICIES = ["random_topo", "kahn_topo", "ips_review", "greedy_cohesion", "grl"]
N_EVAL = 200
N_TRAIN = 3000
SEEDS = list(range(10))

SETTINGS = {
    "both": {"transfer": 0.5, "forget": 0.004},
    "transfer_only": {"transfer": 0.5, "forget": 0.0},
    "forget_only": {"transfer": 0.0, "forget": 0.004},
    "neither": {"transfer": 0.0, "forget": 0.0},
}


class PathLearner:
    def __init__(self, rng, ctx, levels, transfer, forget, p_learn=0.25, slip=0.1, guess=0.25):
        self.rng, self.ctx = rng, ctx
        self.theta = rng.gauss(0.0, 1.0)
        self.transfer, self.forget = transfer, forget
        self.p_learn, self.slip, self.guess = p_learn, slip, guess
        self.know = {}
        for n in ctx.nodes:
            diff = LEVEL_DIFFICULTY.get(levels.get(n, "beginner"), 0.5)
            p0 = max(0.02, min(0.6, (0.25 - 0.2 * diff) * math.exp(0.4 * self.theta)))
            self.know[n] = rng.random() < p0

    def practice(self, c, last):
        correct = (self.rng.random() < 1 - self.slip) if self.know[c] else (self.rng.random() < self.guess)
        if not self.know[c]:
            preds = self.ctx.preds[c]
            ready = 1.0 if not preds else sum(self.know[p] for p in preds) / len(preds)
            coh = self.ctx.cohesion.get((last, c), 0.0) if last is not None else 0.0
            p = (self.p_learn * math.exp(0.3 * self.theta) * (0.25 + 0.75 * ready)
                 * (1.0 + self.transfer * coh))
            if self.rng.random() < min(0.95, p):
                self.know[c] = True
        if self.forget > 0:
            for n in self.ctx.nodes:
                if n != c and self.know[n] and self.rng.random() < self.forget:
                    self.know[n] = False
        return correct

    def mastery(self):
        return sum(self.know.values()) / len(self.know)


def load_domain(name):
    kg = KnowledgeGraph(name)
    levels = {n: str(d.get("level", "beginner")).lower() for n, d in kg.graph.nodes(data=True)}
    return {"name": name, "graph": kg.graph, "ctx": GraphContext(kg.graph), "levels": levels,
            "ips_order": kg.get_learning_path_by_ips(), "kahn": list(nx.topological_sort(kg.graph))}


def random_topo(rng, G):
    indeg = {n: G.in_degree(n) for n in G}
    ready = [n for n in G if indeg[n] == 0]
    order = []
    while ready:
        n = ready.pop(rng.randrange(len(ready)))
        order.append(n)
        for s in G.successors(n):
            indeg[s] -= 1
            if indeg[s] == 0:
                ready.append(s)
    return order


def run_episode(dom, policy, rng, setting, planner=None, train=False):
    ctx = dom["ctx"]
    learner = PathLearner(rng, ctx, dom["levels"], **setting)
    T = max(30, 5 * len(ctx.nodes))
    completed, consec, attempts = set(), {}, {}
    est, last_seen = {}, {}
    last = None
    order = None
    if policy == "random_topo":
        order = random_topo(rng, dom["graph"])
    elif policy == "kahn_topo":
        order = dom["kahn"]
    elif policy == "ips_review":
        order = dom["ips_order"]
    start = learner.mastery()
    coh_steps, review_steps, done_at = [], 0, None
    pending = None

    for t in range(T):
        state = {"completed": completed, "est": est, "last": last, "last_seen": last_seen, "t": t}
        phi = None
        if policy == "grl":
            a, phi = planner.select(ctx, state, greedy=not train)
        elif policy == "greedy_cohesion":
            unl = ctx.unlocked(completed)
            a = max(unl, key=lambda n: (ctx.cohesion.get((last, n), 0.0) if last else 0.0,
                                        -ctx.nodes.index(n))) if unl else None
        else:
            a = None
            if policy == "ips_review":
                review = [c for c in order if c in completed
                          and sum(1 for ok in attempts.get(c, [])[-5:] if not ok) >= 2]
                if review:
                    a = review[0]
            if a is None:
                a = next((n for n in order if n not in completed and ctx.preds[n] <= completed), None)
        if a is None:                      # everything completed: free review of the weakest LO
            if done_at is None:
                done_at = t
            a = min(ctx.nodes, key=lambda n: est.get(n, BKT_PRIOR))
            phi = planner.features(ctx, state, a) if (policy == "grl" and train) else phi

        before_known = sum(learner.know.values())
        was_completed = a in completed
        correct = learner.practice(a, last)
        if a != last and last is not None:
            coh_steps.append(ctx.cohesion.get((last, a), 0.0))
        if was_completed:
            review_steps += 1
        attempts.setdefault(a, []).append(correct)
        est[a] = bkt_update(est.get(a, BKT_PRIOR), correct)
        consec[a] = consec.get(a, 0) + 1 if correct else 0
        new_completion = False
        if not was_completed and consec[a] >= 2:
            completed.add(a)
            new_completion = True
        last, last_seen[a] = a, t

        if policy == "grl" and train and phi is not None:
            reward = (sum(learner.know.values()) - before_known) + 0.2 * new_completion - 0.02
            terminal = t == T - 1
            nxt = {"completed": completed, "est": est, "last": last, "last_seen": last_seen, "t": t + 1}
            planner.update(phi, reward, 0.0 if terminal else planner.max_q(ctx, nxt), terminal)

    if done_at is None and len(completed) == len(ctx.nodes):
        done_at = T
    return {
        "final_mastery": learner.mastery(), "gain": learner.mastery() - start,
        "completed_frac": len(completed) / len(ctx.nodes),
        "steps_to_complete": done_at if done_at is not None else T,
        "all_completed": done_at is not None,
        "path_cohesion": float(np.mean(coh_steps)) if coh_steps else 0.0,
        "review_frac": review_steps / T,
    }


def train_planner(domains, setting, seed, n_train=N_TRAIN):
    planner = GraphRLPlanner(alpha=0.01, gamma=0.9, epsilon=0.15, seed=seed)
    rng = random.Random(90_000 + seed)
    for i in range(n_train):
        dom = domains[i % len(domains)]
        planner.epsilon = max(0.02, 0.2 * (1 - i / n_train))
        run_episode(dom, "grl", rng, setting, planner=planner, train=True)
    planner.epsilon = 0.0
    return planner


def evaluate_domain(dom, setting, planner, seed):
    out = {}
    for pol in POLICIES:
        rows = []
        for i in range(N_EVAL):
            rng = random.Random(seed * 1_000_003 + i)     # common random numbers
            rows.append(run_episode(dom, pol, rng, setting, planner=planner))
        out[pol] = {k: float(np.mean([r[k] for r in rows])) for k in rows[0]}
    return out


def run_setting(domains, setting_name, seeds, n_train=N_TRAIN):
    setting = SETTINGS[setting_name]
    per_seed = []      # list over seeds of {domain: {policy: metrics}}
    weights = {}
    for seed in seeds:
        res = {}
        for k, dom in enumerate(domains):
            train_doms = [d for j, d in enumerate(domains) if j != k]
            planner = train_planner(train_doms, setting, seed, n_train=n_train)
            weights.setdefault(dom["name"], []).append(planner.w)
            res[dom["name"]] = evaluate_domain(dom, setting, planner, seed)
        per_seed.append(res)
        print(f"  [{setting_name}] seed {seed}: " + "; ".join(
            f"{d}: grl={res[d]['grl']['final_mastery']:.3f} ips={res[d]['ips_review']['final_mastery']:.3f}"
            for d in res), flush=True)
    return per_seed, weights


def summarise(per_seed, metric):
    """Per-policy mean over domains and seeds; per-seed domain-averages for tests."""
    out = {}
    for pol in POLICIES:
        seed_means = [float(np.mean([s[d][pol][metric] for d in s])) for s in per_seed]
        mu, h = mean_ci([s[d][pol][metric] for s in per_seed for d in s])
        out[pol] = {"mean": mu, "ci95": h, "per_seed": seed_means}
    return out


def main():
    os.makedirs(RESULTS, exist_ok=True)
    domains = [load_domain(d) for d in DOMAINS]
    graph_stats = {d["name"]: {"nodes": d["graph"].number_of_nodes(), "edges": d["graph"].number_of_edges(),
                               "depth": len(list(nx.topological_generations(d["graph"]))),
                               "roots": sum(1 for n in d["graph"] if d["graph"].in_degree(n) == 0)}
                   for d in domains}
    results = {"graphs": graph_stats, "config": {"n_eval": N_EVAL, "n_train": N_TRAIN, "seeds": SEEDS,
                                                  "settings": SETTINGS, "features": FEATURE_NAMES}}
    print("E5 main setting (transfer + forgetting) ...", flush=True)
    per_seed, weights = run_setting(domains, "both", SEEDS)
    results["main"] = {"per_seed": per_seed,
                       "summary": {m: summarise(per_seed, m) for m in
                                   ("final_mastery", "gain", "completed_frac", "steps_to_complete",
                                    "path_cohesion", "review_frac")},
                       "weights": weights,
                       "weights_lodo_mean": dict(zip(FEATURE_NAMES, np.mean(
                           [w for ws in weights.values() for w in ws], axis=0).tolist()))}
    tests, effects = {}, {}
    for m in ("final_mastery", "steps_to_complete"):
        flat = {pol: [s[d][pol][m] for s in per_seed for d in s] for pol in POLICIES}
        for pol in POLICIES[:-1]:
            tests[f"grl_vs_{pol}_{m}"] = paired_permutation_p(flat["grl"], flat[pol])
            effects[f"grl_vs_{pol}_{m}"] = paired_effect(flat["grl"], flat[pol])
    results["main"]["tests"] = tests
    results["main"]["effects"] = effects

    print("E5 mechanism sensitivity ...", flush=True)
    results["sensitivity"] = {}
    for name in ("transfer_only", "forget_only", "neither"):
        ps, _ = run_setting(domains, name, SEEDS[:5], n_train=N_TRAIN // 2)
        results["sensitivity"][name] = {m: summarise(ps, m) for m in ("final_mastery", "steps_to_complete")}

    print("Training deployable GRL weights on all seven graphs ...", flush=True)
    planner = train_planner(domains, SETTINGS["both"], seed=0, n_train=N_TRAIN * 2)
    planner.save(meta={"trained_on": DOMAINS, "setting": "both", "episodes": N_TRAIN * 2})
    results["deployed_weights"] = dict(zip(FEATURE_NAMES, planner.w))
    with open(os.path.join(RESULTS, "path_results.json"), "w") as f:
        json.dump(results, f, indent=1)
    print("saved path_results.json and data/grl_weights.json")


if __name__ == "__main__":
    main()
