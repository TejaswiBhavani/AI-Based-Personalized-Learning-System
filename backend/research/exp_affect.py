"""
exp_affect.py
=============
Experiments on the affective loop and the age-aware policy layer.

E1  Affect detection check: AffectiveAnalyzer states vs simulated (true)
    states, and how well Risk(u) (Eq. 2) anticipates dropout -- original
    millisecond implementation vs corrected units.
E2  Intervention policies: cognitive-only baseline, rule-based Emotional Agent
    (risk-gated as originally deployed, and state-triggered), Q-learning
    (Eq. 3, state-triggered) and an oracle upper bound.
E3  Robustness: the same policies in 20 environments whose intervention
    effects differ from the designer's prior.
E4  Age-aware complexity (Eq. 1) vs fixed and age-only complexity.

The Q-table trained in the default environment is exported to
``data/rl_model.json`` as the warm start of the deployed RLAgent.
"""

import json
import os
import random
import sys

import numpy as np

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)

from modules.affective_analyzer import AffectiveAnalyzer  # noqa: E402
from modules.intervention_engine import compute_reward  # noqa: E402
from modules.knowledge_graph import KnowledgeGraph  # noqa: E402
from modules.rl_agent import RLAgent  # noqa: E402
from research.learner_sim import (ACTIONS, COHORT_DOMAIN, NEGATIVE, RULES, STATES,  # noqa: E402
                                  SimLearner, SimParams, complexity_eq1, random_effects)
from research.stats_utils import auc, mean_ci, paired_effect, paired_permutation_p  # noqa: E402

RESULTS = os.path.join(BACKEND, "research", "results")
T_STEPS = 40
N_EVAL = 300
N_TRAIN = 3000
SEEDS = list(range(30))
RISK_THRESHOLD = 60          # as in app.py

_GRAPHS = {}


def graph_for(cohort):
    dom = COHORT_DOMAIN[cohort]
    if dom not in _GRAPHS:
        kg = KnowledgeGraph(dom)
        _GRAPHS[dom] = (kg.graph, kg.get_learning_path_by_ips())
    return _GRAPHS[dom]


def presented_complexity(mode, learner):
    if mode == "fixed":
        return 5.5
    if mode == "age_only":
        return complexity_eq1(learner.age, 0.5)
    return complexity_eq1(learner.age, learner.success_rate())   # "eq1"


def run_session(rng, cohort, policy, analyzer, params, agent=None, train=False,
                complexity_mode="eq1", record=None):
    graph, order = graph_for(cohort)
    learner = SimLearner(rng, graph, cohort=cohort, params=params)
    preds = {n: set(graph.predecessors(n)) for n in graph}
    start_mastery = learner.mastery_fraction()
    completed, consec, log = set(), {}, []
    pending = None
    skip = False
    neg_steps = steps = n_interventions = 0
    frus_eps = recovered = 0
    open_episode = None
    abs_mismatch = []
    state_counts = {s: 0 for s in STATES}

    for t in range(T_STEPS):
        if learner.dropped:
            break
        prev_true = learner.state
        if skip:
            skip = False
        else:
            todo = [n for n in order if n not in completed and preds[n] <= completed]
            if not todo:
                break
            concept = todo[0]
            cu = presented_complexity(complexity_mode, learner)
            correct, latency_ms, m = learner.practice(concept, cu)
            abs_mismatch.append(abs(m))
            log.append({"concept_id": concept, "is_correct": correct, "response_time_ms": latency_ms})
            consec[concept] = consec.get(concept, 0) + 1 if correct else 0
            if consec[concept] >= 2:
                completed.add(concept)

            detected = analyzer.analyze_state(log)
            risk = analyzer.get_risk_score(log)
            if record is not None:
                record.append((learner.state, detected, risk, len(log), learner.dropped))

            if agent is not None and pending is not None:
                r = compute_reward(pending[0], detected, correct)
                if learner.dropped:
                    r -= 2.0
                if train:
                    agent.learn(pending[0], pending[1], r, detected, terminal=learner.dropped)
                pending = None
            if learner.dropped:
                state_counts[learner.state] += 1
                steps += 1
                neg_steps += learner.state in NEGATIVE
                break

            action = policy(detected, risk, learner)
            if action is not None:
                if agent is not None:
                    pending = (detected, action)
                if action != "none":
                    n_interventions += 1
                skip = learner.apply_intervention(action)

        steps += 1
        state_counts[learner.state] += 1
        neg_steps += learner.state in NEGATIVE
        # frustration episodes (true state)
        if learner.state == "frustrated" and prev_true != "frustrated" and open_episode is None:
            frus_eps += 1
            open_episode = t
        if open_episode is not None:
            if learner.state == "engaged":
                recovered += 1
                open_episode = None
            elif t - open_episode >= 5:
                open_episode = None

    return {
        "completed": 0 if learner.dropped else 1,
        "gain": learner.mastery_fraction() - start_mastery,
        "neg_frac": neg_steps / max(1, steps),
        "frus_eps": frus_eps, "recovered": recovered,
        "interventions": n_interventions,
        "abs_mismatch": float(np.mean(abs_mismatch)) if abs_mismatch else 0.0,
        "confused_frac": state_counts["confused"] / max(1, steps),
        "bored_frac": state_counts["bored"] / max(1, steps),
        "cohort": cohort,
    }


# -- policies -----------------------------------------------------------------

def pol_none(detected, risk, learner):
    return None


def pol_rules_risk(detected, risk, learner):
    return RULES[detected] if (risk > RISK_THRESHOLD and detected in NEGATIVE) else None


def pol_rules_state(detected, risk, learner):
    return RULES[detected] if detected in NEGATIVE else None


def make_pol_q(agent, greedy):
    def pol(detected, risk, learner):
        return agent.choose_action(detected, greedy=greedy) if detected in NEGATIVE else None
    return pol


def make_pol_oracle(params):
    def pol(detected, risk, learner):
        s = learner.state
        if s not in NEGATIVE:
            return None
        eff = params.effects[s]
        return max(eff, key=eff.get)
    return pol


def new_agent(seed):
    agent = RLAgent(model_path=os.path.join(RESULTS, "_scratch_q.json"), actions=ACTIONS,
                    epsilon=0.2, autosave=False, seed=seed)
    agent.q_table = {}
    return agent


def train_agent(seed, params, analyzer):
    agent = new_agent(seed)
    rng = random.Random(10_000 + seed)
    pol = make_pol_q(agent, greedy=False)
    cohorts = list(COHORT_DOMAIN)
    for i in range(N_TRAIN):
        run_session(rng, cohorts[i % 3], pol, analyzer, params, agent=agent, train=True)
    return agent


def evaluate(policies, params, analyzer, seed, complexity_mode="eq1"):
    out = {}
    cohorts = list(COHORT_DOMAIN)
    for name, (pol, agent) in policies.items():
        rows = []
        for i in range(N_EVAL):
            rng = random.Random(seed * 100_003 + i)        # common random numbers
            rows.append(run_session(rng, cohorts[i % 3], pol, analyzer, params, agent=agent,
                                    train=False, complexity_mode=complexity_mode))
        out[name] = rows
    return out


def summarise(rows):
    eps = sum(r["frus_eps"] for r in rows)
    return {
        "completion": float(np.mean([r["completed"] for r in rows])),
        "recovery": (sum(r["recovered"] for r in rows) / eps) if eps else float("nan"),
        "neg_frac": float(np.mean([r["neg_frac"] for r in rows])),
        "gain": float(np.mean([r["gain"] for r in rows])),
        "interventions": float(np.mean([r["interventions"] for r in rows])),
        "abs_mismatch": float(np.mean([r["abs_mismatch"] for r in rows])),
        "confused_frac": float(np.mean([r["confused_frac"] for r in rows])),
        "bored_frac": float(np.mean([r["bored_frac"] for r in rows])),
        "frus_episodes": eps,
    }


def aggregate(per_seed, metrics=("completion", "recovery", "neg_frac", "gain", "interventions")):
    names = list(per_seed[0].keys())
    table = {}
    for n in names:
        table[n] = {}
        for m in metrics:
            vals = [s[n][m] for s in per_seed]
            mu, h = mean_ci(vals)
            table[n][m] = {"mean": mu, "ci95": h, "per_seed": vals}
    return table


# -- experiments ----------------------------------------------------------------

def exp_detection(analyzer_fixed, analyzer_legacy, params):
    """E1: detector confusion matrix and dropout-anticipation AUC."""
    rec = []
    rng = random.Random(77)
    cohorts = list(COHORT_DOMAIN)
    for i in range(2000):
        run_session(rng, cohorts[i % 3], pol_none, analyzer_fixed, params, record=rec)
    # label: dropout within the next 5 steps of the same session
    labels, risk_fixed, risk_legacy, err_only = [], [], [], []
    # rebuild per-session sequences (record is appended in order; a new session starts when len(log)==1)
    sessions, cur = [], []
    for row in rec:
        if row[3] == 1 and cur:
            sessions.append(cur)
            cur = []
        cur.append(row)
    if cur:
        sessions.append(cur)
    det_labels = ["engaged", "confused", "frustrated", "bored", "neutral"]
    conf = {s: {d: 0 for d in det_labels} for s in STATES}
    for sess in sessions:
        dropped_at = next((k for k, r in enumerate(sess) if r[4]), None)
        for k, (true_s, det, risk, n, dropped) in enumerate(sess):
            conf[true_s][det] += 1
            labels.append(dropped_at is not None and k < dropped_at <= k + 5)
    # recompute legacy risk on the same logs: re-simulate deterministically
    rng = random.Random(77)
    legacy_rec = []

    class _Both:
        """Analyzer proxy that records fixed and legacy risk on identical logs."""

        def analyze_state(self, log):
            return analyzer_fixed.analyze_state(log)

        def get_risk_score(self, log):
            win = log[-10:]
            legacy_rec.append((analyzer_fixed.get_risk_score(log), analyzer_legacy.get_risk_score(log),
                               100.0 * sum(not l["is_correct"] for l in win) / len(win),
                               sum(l["response_time_ms"] for l in win) / len(win) / 1000.0))
            return analyzer_fixed.get_risk_score(log)

    for i in range(2000):
        run_session(rng, cohorts[i % 3], pol_none, _Both(), params)
    risk_fixed = [r[0] for r in legacy_rec]
    risk_legacy = [r[1] for r in legacy_rec]
    err_only = [r[2] for r in legacy_rec]
    n = min(len(labels), len(risk_fixed))
    total = {s: sum(conf[s].values()) for s in STATES}
    acc_non_neutral = sum(conf[s][s] for s in STATES) / max(1, sum(
        conf[s][d] for s in STATES for d in STATES))
    # sensitivity of the dropout AUC to the latency weight delta (Eq. 2, seconds)
    delta_sweep = {}
    for delta in (0.0, 0.5, 1.0, 2.0, 3.0, 5.0):
        scores = [min(100, round(r[2] + delta * max(0.0, r[3] - 30.0))) for r in legacy_rec[:n]]
        delta_sweep[str(delta)] = {"auc": auc(scores, labels[:n]),
                                   "trigger_rate": float(np.mean([x > RISK_THRESHOLD for x in scores])),
                                   "saturation_rate": float(np.mean([x == 100 for x in scores]))}
    # per-class precision / recall / F1 (a "neutral" output counts as a miss for every true state)
    per_class = {}
    for s in STATES:
        tp = conf[s][s]
        pred = sum(conf[t][s] for t in STATES)
        prec = tp / pred if pred else 0.0
        rec = tp / total[s] if total[s] else 0.0
        per_class[s] = {"precision": prec, "recall": rec,
                        "f1": (2 * prec * rec / (prec + rec)) if prec + rec else 0.0,
                        "prevalence": total[s] / max(1, sum(total.values())), "predicted": pred}
    return {
        "per_class": per_class, "macro_f1": float(np.mean([v["f1"] for v in per_class.values()])),
        "delta_sweep": delta_sweep,
        "confusion": conf, "true_state_steps": total,
        "accuracy_excluding_neutral": acc_non_neutral,
        "neutral_rate": sum(conf[s]["neutral"] for s in STATES) / max(1, sum(total.values())),
        "auc_risk_fixed": auc(risk_fixed[:n], labels[:n]),
        "auc_risk_legacy_ms": auc(risk_legacy[:n], labels[:n]),
        "auc_error_only": auc(err_only[:n], labels[:n]),
        "legacy_saturation_rate": float(np.mean([r == 100 for r in risk_legacy])),
        "fixed_saturation_rate": float(np.mean([r == 100 for r in risk_fixed])),
        "trigger_rate_fixed": float(np.mean([r > RISK_THRESHOLD for r in risk_fixed])),
        "trigger_rate_legacy": float(np.mean([r > RISK_THRESHOLD for r in risk_legacy])),
        "n_steps": n, "positives": int(sum(labels[:n])),
    }


def exp_policies(analyzer, params):
    """E2: intervention policies in the default environment (one row per seed)."""
    per_seed, raw_rows = [], {}
    exported = None
    for seed in SEEDS:
        agent = train_agent(seed, params, analyzer)
        if seed == 0:
            exported = agent.q_table
        policies = {
            "cognitive_only": (pol_none, None),
            "rules_risk_gated": (pol_rules_risk, None),
            "rules_state": (pol_rules_state, None),
            "q_learning": (make_pol_q(agent, greedy=True), agent),
            "oracle": (make_pol_oracle(params), None),
        }
        res = evaluate(policies, params, analyzer, seed)
        per_seed.append({k: summarise(v) for k, v in res.items()})
        for k, v in res.items():
            raw_rows.setdefault(k, []).extend(v)
        print(f"  E2 seed {seed}: " + ", ".join(
            f"{k}={per_seed[-1][k]['completion']:.3f}/{per_seed[-1][k]['recovery']:.3f}" for k in policies), flush=True)
    table = aggregate(per_seed)
    tests = {}
    for m in ("completion", "recovery", "neg_frac", "gain"):
        base = table["cognitive_only"][m]["per_seed"]
        for k in ("rules_risk_gated", "rules_state", "q_learning", "oracle"):
            tests[f"{k}_vs_cognitive_only_{m}"] = paired_permutation_p(table[k][m]["per_seed"], base)
        tests[f"q_learning_vs_rules_state_{m}"] = paired_permutation_p(
            table["q_learning"][m]["per_seed"], table["rules_state"][m]["per_seed"])
    effects = {}
    for m in ("completion", "recovery", "gain"):
        for k in ("rules_risk_gated", "rules_state", "q_learning"):
            effects[f"{k}_vs_cognitive_only_{m}"] = paired_effect(
                table[k][m]["per_seed"], table["cognitive_only"][m]["per_seed"])
        effects[f"q_learning_vs_rules_state_{m}"] = paired_effect(
            table["q_learning"][m]["per_seed"], table["rules_state"][m]["per_seed"])
    tests["effects"] = effects
    by_cohort = {}
    for k, rows in raw_rows.items():
        by_cohort[k] = {c: summarise([r for r in rows if r["cohort"] == c]) for c in COHORT_DOMAIN}
    return table, tests, exported, by_cohort


def exp_robustness(analyzer, n_envs=50):
    """E3: policies under intervention effects that differ from the prior."""
    rows = []
    for e in range(n_envs):
        params = SimParams()
        params.effects = random_effects(random.Random(500 + e))
        agent = train_agent(1000 + e, params, analyzer)
        policies = {
            "cognitive_only": (pol_none, None),
            "rules_state": (pol_rules_state, None),
            "q_learning": (make_pol_q(agent, greedy=True), agent),
            "oracle": (make_pol_oracle(params), None),
        }
        res = evaluate(policies, params, analyzer, seed=2000 + e)
        summ = {k: summarise(v) for k, v in res.items()}
        best = {s: max(params.effects[s], key=params.effects[s].get) for s in NEGATIVE}
        rules_match = sum(best[s] == RULES[s] for s in NEGATIVE)
        rows.append({"env": e, "rules_match_best": rules_match, **{
            k: {m: summ[k][m] for m in ("completion", "recovery", "neg_frac", "gain", "interventions")}
            for k in summ}})
        print(f"  E3 env {e}: rules-correct={rules_match}/3 " + ", ".join(
            f"{k}={summ[k]['completion']:.3f}/{summ[k]['recovery']:.3f}" for k in summ), flush=True)
    agg = {}
    for k in ("cognitive_only", "rules_state", "q_learning", "oracle"):
        agg[k] = {}
        for m in ("completion", "recovery", "neg_frac", "gain"):
            vals = [r[k][m] for r in rows]
            mu, h = mean_ci(vals)
            agg[k][m] = {"mean": mu, "ci95": h, "per_env": vals}
    tests = {m: paired_permutation_p(agg["q_learning"][m]["per_env"], agg["rules_state"][m]["per_env"])
             for m in ("completion", "recovery", "neg_frac", "gain")}
    wins = sum(r["q_learning"]["completion"] > r["rules_state"]["completion"] for r in rows)
    effects = {m: paired_effect(agg["q_learning"][m]["per_env"], agg["rules_state"][m]["per_env"])
               for m in ("completion", "recovery")}
    return {"envs": rows, "aggregate": agg, "tests_q_vs_rules": tests, "effects_q_vs_rules": effects,
            "q_completion_wins": wins}


def exp_age(analyzer, params):
    """E4: complexity policy (fixed / age-only / Eq. 1), no interventions."""
    per_seed, raw = [], {}
    for seed in SEEDS:
        seed_res = {}
        for mode in ("fixed", "age_only", "eq1"):
            res = evaluate({mode: (pol_none, None)}, params, analyzer, seed, complexity_mode=mode)
            seed_res[mode] = summarise(res[mode])
            raw.setdefault(mode, []).extend(res[mode])
        per_seed.append(seed_res)
    table = aggregate(per_seed, metrics=("completion", "gain", "abs_mismatch", "confused_frac", "bored_frac"))
    by_cohort = {mode: {c: summarise([r for r in rows if r["cohort"] == c]) for c in COHORT_DOMAIN}
                 for mode, rows in raw.items()}
    tests = {f"eq1_vs_fixed_{m}": paired_permutation_p(table["eq1"][m]["per_seed"], table["fixed"][m]["per_seed"])
             for m in ("completion", "gain", "abs_mismatch")}
    tests["effects"] = {f"eq1_vs_fixed_{m}": paired_effect(table["eq1"][m]["per_seed"], table["fixed"][m]["per_seed"])
                        for m in ("completion", "gain", "abs_mismatch")}
    return table, by_cohort, tests


def main():
    os.makedirs(RESULTS, exist_ok=True)
    params = SimParams()
    analyzer = AffectiveAnalyzer()                              # corrected Eq. 2
    legacy = AffectiveAnalyzer(delta=0.3, legacy_ms_units=True)  # original implementation

    print("E1 detection ...", flush=True)
    det = exp_detection(analyzer, legacy, params)
    print(json.dumps({k: v for k, v in det.items() if k != "confusion"}, indent=1))

    print("E2 policies ...", flush=True)
    table, tests, qtable, by_cohort = exp_policies(analyzer, params)

    print("E3 robustness ...", flush=True)
    robust = exp_robustness(analyzer)

    print("E4 age-aware complexity ...", flush=True)
    age_table, age_cohort, age_tests = exp_age(analyzer, params)

    out = {"config": {"T_steps": T_STEPS, "n_eval": N_EVAL, "n_train": N_TRAIN, "seeds": SEEDS,
                      "risk_threshold": RISK_THRESHOLD, "params": params.__dict__},
           "E1_detection": det, "E2_policies": table, "E2_tests": tests, "E2_by_cohort": by_cohort,
           "E3_robustness": robust, "E4_age": age_table, "E4_by_cohort": age_cohort, "E4_tests": age_tests}
    with open(os.path.join(RESULTS, "affect_results.json"), "w") as f:
        json.dump(out, f, indent=1)
    # deployable warm start for the online Q-learning agent
    with open(os.path.join(BACKEND, "data", "rl_model.json"), "w") as f:
        json.dump(qtable, f, indent=1)
    print("saved affect_results.json and data/rl_model.json")


if __name__ == "__main__":
    main()
