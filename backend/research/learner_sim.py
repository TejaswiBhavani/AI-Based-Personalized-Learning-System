"""
learner_sim.py
==============
Simulated learners used to evaluate the adaptive components without human
participants.  All behavioural assumptions are explicit parameters (see
``SimParams``) and are reported in the paper.

Cognitive model
  Each concept c has a binary latent knowledge state K_c (Bayesian Knowledge
  Tracing, Corbett & Anderson 1994).  P(correct) = 1 - slip if K_c else guess.
  An unknown concept is learned with probability

      p = p_T * readiness(c) * zpd(m) * affect_mod

  where readiness depends on the fraction of known prerequisites and zpd(m)
  penalises a mismatch m between presented complexity and the learner's
  developmental capacity kappa (Zone of Proximal Development).

Developmental capacity (deliberately *not* the functional form of Eq. 1)
      kappa = 2 + 5 / (1 + exp(-(age - 13) / 3)) + 0.8 * theta + 1.5 * mastery

Affect model (four states of Fig. 2, dynamics after D'Mello & Graesser 2012)
  engaged -> confused on errors (more likely when content is too hard),
  confused -> engaged when resolved / -> frustrated on repeated errors,
  frustrated -> bored (disengagement), engaged -> bored when content is too
  easy.  Response latency is log-normal with a state-dependent median and the
  per-step dropout hazard is state-dependent (boredom highest, after
  Baker et al. 2010).

Interventions
  An intervention a applied in true state s moves the learner to "engaged"
  with probability q[s][a] (the effect matrix), with action-specific side
  effects (hint boosts learning, easier_problem lowers complexity, break /
  mind_game / video consume a step, challenge raises complexity, interrupting
  an engaged learner can cause boredom).
"""

import math
import random
from dataclasses import dataclass, field

STATES = ["engaged", "confused", "frustrated", "bored"]
NEGATIVE = ("confused", "frustrated", "bored")
ACTIONS = ["hint", "visual_aid", "break", "mind_game", "video",
           "easier_problem", "challenge", "none"]

# Designer prior of intervention effectiveness q[s][a] (probability that the
# intervention returns the learner to "engaged").
DEFAULT_EFFECTS = {
    "confused":   {"hint": .45, "visual_aid": .40, "easier_problem": .35, "video": .15,
                   "break": .10, "mind_game": .10, "challenge": .02, "none": 0.0},
    "frustrated": {"mind_game": .40, "break": .35, "easier_problem": .30, "video": .25,
                   "hint": .20, "visual_aid": .15, "challenge": 0.0, "none": 0.0},
    "bored":      {"challenge": .45, "mind_game": .30, "video": .20, "break": .15,
                   "visual_aid": .10, "hint": .05, "easier_problem": 0.0, "none": 0.0},
    "engaged":    {a: 0.0 for a in ACTIONS},
}

# Rule-based Emotional Agent mapping (Fig. 2 as implemented in emotional_agent.py)
RULES = {"confused": "hint", "frustrated": "mind_game", "bored": "challenge"}

COHORTS = {"child": (8, 12), "teen": (13, 17), "adult": (18, 30)}
# Initial domain per cohort, mirroring LearnerProfile.create_learner()
COHORT_DOMAIN = {"child": "mathematics", "teen": "programming", "adult": "data_science"}
LEVEL_DIFFICULTY = {"beginner": 0.0, "intermediate": 0.5, "advanced": 1.0}


@dataclass
class SimParams:
    p_learn: float = 0.25
    slip: float = 0.10
    guess: float = 0.25
    latency_median_s: dict = field(default_factory=lambda: {
        "engaged": 15.0, "confused": 9.0, "frustrated": 42.0, "bored": 50.0})
    latency_sigma: float = 0.45
    hazard: dict = field(default_factory=lambda: {
        "engaged": 0.002, "confused": 0.008, "frustrated": 0.02, "bored": 0.03})
    affect_learning: dict = field(default_factory=lambda: {
        "engaged": 1.0, "confused": 0.7, "frustrated": 0.4, "bored": 0.6})
    interrupt_boredom: float = 0.05     # P(engaged -> bored) when interrupted needlessly
    effects: dict = field(default_factory=lambda: {s: dict(v) for s, v in DEFAULT_EFFECTS.items()})


def capacity(age, theta, mastery):
    return 2.0 + 5.0 / (1.0 + math.exp(-(age - 13.0) / 3.0)) + 0.8 * theta + 1.5 * mastery


def complexity_eq1(age, success_rate, alpha=3.0, beta=2.0, gamma=1.0):
    """Eq. 1 exactly as implemented in LearnerProfile.compute_complexity_score."""
    return alpha * math.log10(max(age, 5)) + beta * success_rate + gamma


def zpd_factor(m):
    excess = max(0.0, abs(m) - 1.0)
    return math.exp(-0.5 * excess * excess)


class SimLearner:
    def __init__(self, rng, graph, cohort=None, params=None, initial_state="engaged"):
        self.rng = rng
        self.p = params or SimParams()
        self.cohort = cohort or rng.choice(list(COHORTS))
        lo, hi = COHORTS[self.cohort]
        self.age = rng.randint(lo, hi)
        self.theta = rng.gauss(0.0, 1.0)
        self.graph = graph
        self.preds = {n: list(graph.predecessors(n)) for n in graph}
        self.know = {}
        for n, data in graph.nodes(data=True):
            diff = LEVEL_DIFFICULTY.get(str(data.get("level", "beginner")).lower(), 0.5)
            p0 = max(0.02, min(0.6, (0.25 - 0.2 * diff) * math.exp(0.4 * self.theta)))
            self.know[n] = rng.random() < p0
        self.state = initial_state
        self.dropped = False
        self.err_streak = 0
        self.history = []          # [(correct, latency_ms)]
        self.complexity_offset = 0.0
        self.offset_steps = 0
        self.learn_boost = 0.0

    # -- observable helpers -------------------------------------------------
    def mastery_fraction(self):
        return sum(self.know.values()) / len(self.know)

    def success_rate(self, window=20):
        recent = self.history[-window:]
        if not recent:
            return 0.5
        return sum(1 for c, _ in recent if c) / len(recent)

    def kappa(self):
        return capacity(self.age, self.theta, self.mastery_fraction())

    # -- one practice opportunity ------------------------------------------
    def practice(self, concept, presented_complexity):
        p = self.p
        m = presented_complexity + self.complexity_offset - self.kappa()
        if self.offset_steps > 0:
            self.offset_steps -= 1
            if self.offset_steps == 0:
                self.complexity_offset = 0.0

        slip = min(0.4, p.slip + 0.1 * max(0.0, m - 1.0)
                   + (0.1 if self.state in ("confused", "frustrated") else 0.0))
        correct = (self.rng.random() < 1 - slip) if self.know[concept] else (self.rng.random() < p.guess)

        if not self.know[concept]:
            preds = self.preds[concept]
            ready = 1.0 if not preds else sum(self.know[q] for q in preds) / len(preds)
            readiness = 0.25 + 0.75 * ready
            p_learn = (p.p_learn * math.exp(0.3 * self.theta) * readiness * zpd_factor(m)
                       * p.affect_learning[self.state] + self.learn_boost)
            if self.rng.random() < min(0.95, p_learn):
                self.know[concept] = True
        self.learn_boost = 0.0

        median = p.latency_median_s[self.state] * (1.2 if self.cohort == "child" else 1.0)
        latency_ms = int(1000 * median * math.exp(self.rng.gauss(0.0, p.latency_sigma)))
        self.history.append((correct, latency_ms))
        self.err_streak = 0 if correct else self.err_streak + 1
        self._affect_transition(correct, m)
        self._dropout_check()
        return correct, latency_ms, m

    def _affect_transition(self, correct, m):
        r = self.rng.random()
        s = self.state
        if s == "engaged":
            if not correct and r < min(0.6, 0.25 + 0.075 * max(0.0, m)):
                self.state = "confused"
            elif correct and m < -1.0 and r < 0.12 + 0.05 * abs(m):
                self.state = "bored"
            elif r < 0.0015 * len(self.history):     # slow fatigue
                self.state = "bored"
        elif s == "confused":
            if correct and r < 0.45:
                self.state = "engaged"
            elif not correct and r < 0.30 + (0.10 if self.err_streak >= 3 else 0.0):
                self.state = "frustrated"
        elif s == "frustrated":
            if correct:
                if r < 0.25:
                    self.state = "engaged"
                elif r < 0.40:
                    self.state = "confused"
            elif r < 0.10:
                self.state = "bored"
        elif s == "bored":
            if correct and r < 0.08 + (0.10 if m >= 0.0 else 0.0):
                self.state = "engaged"

    def _dropout_check(self):
        neg_run = 0
        # consecutive negative steps are approximated by the error streak
        if self.state in NEGATIVE:
            neg_run = max(0, self.err_streak - 3)
        h = self.p.hazard[self.state] + 0.005 * neg_run
        if self.rng.random() < h:
            self.dropped = True

    # -- interventions -------------------------------------------------------
    def apply_intervention(self, action):
        """Returns True if the intervention consumes the next step."""
        if action is None or action == "none":
            return False
        s = self.state
        q = self.p.effects.get(s, {}).get(action, 0.0)
        if s == "engaged":
            if self.rng.random() < self.p.interrupt_boredom:
                self.state = "bored"
        elif self.rng.random() < q:
            self.state = "engaged"
        elif action == "challenge" and s in ("confused", "frustrated") and self.rng.random() < 0.15:
            self.state = "frustrated"
        if action == "hint":
            self.learn_boost = 0.15
        elif action == "easier_problem":
            self.complexity_offset, self.offset_steps = -1.5, 2
        elif action == "challenge":
            self.complexity_offset, self.offset_steps = 1.0, 1
        if self.rng.random() < 0.5 * self.p.hazard.get(self.state, 0.0):
            self.dropped = True
        return action in ("break", "mind_game", "video")


def random_effects(rng, base=None):
    """Draws an alternative environment: for each negative state the designer
    prior's effect sizes are randomly re-assigned to actions (the best action
    changes) and jittered.  Used for the robustness analysis."""
    base = base or DEFAULT_EFFECTS
    env = {"engaged": {a: 0.0 for a in ACTIONS}}
    acts = [a for a in ACTIONS if a != "none"]
    for s in NEGATIVE:
        values = sorted((base[s][a] for a in acts), reverse=True)
        perm = acts[:]
        rng.shuffle(perm)
        env[s] = {a: max(0.0, min(0.9, v + rng.uniform(-0.05, 0.05))) for a, v in zip(perm, values)}
        env[s]["none"] = 0.0
    return env
