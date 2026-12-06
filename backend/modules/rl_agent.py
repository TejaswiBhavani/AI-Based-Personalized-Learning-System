import random
import json
import os

# Intervention actions available to the Emotional Agent (Fig. 2 / Eq. 3).
# The first six are the original RL actions; "challenge" (used by the
# rule-based agent for boredom) and "none" (do not interrupt) were added so
# that the learned policy's action space contains the hand-written rules.
DEFAULT_ACTIONS = ["hint", "visual_aid", "break", "mind_game", "video",
                   "easier_problem", "challenge", "none"]


class RLAgent:
    """
    Tabular Q-learning agent over affective states (Eq. 3):

        Q(s_t, a_t) <- Q(s_t, a_t) + α [ r_{t+1} + γ max_a Q(s_{t+1}, a) − Q(s_t, a_t) ]

    The Q-table can be warm-started from a policy pre-trained in the
    simulation testbed (backend/research/exp_affect.py writes
    data/rl_model.json) and keeps learning online from live interactions.
    """

    def __init__(self, model_path=None, actions=None, learning_rate=0.1,
                 discount_factor=0.9, epsilon=None, autosave=True, seed=None):
        self.q_table = {} # State -> {Action: Value}
        self.actions = list(actions or DEFAULT_ACTIONS)
        self.learning_rate = learning_rate
        self.discount_factor = discount_factor
        if epsilon is None:
            epsilon = float(os.getenv("RL_EPSILON", "0.1"))
        self.epsilon = epsilon # Exploration rate
        self.autosave = autosave
        self.rng = random.Random(seed)

        self.base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.model_path = model_path or os.path.join(self.base_path, 'data', 'rl_model.json')
        self.load_model()

    def get_state_key(self, affective_state):
        return affective_state

    def _ensure_state(self, state_key):
        row = self.q_table.setdefault(state_key, {})
        for a in self.actions:
            row.setdefault(a, 0.0)
        return row

    def choose_action(self, state, greedy=False):
        state_key = self.get_state_key(state)
        row = self._ensure_state(state_key)

        # Epsilon-greedy strategy
        if not greedy and self.rng.random() < self.epsilon:
            return self.rng.choice(self.actions)

        # Exploit: Choose max Q-value (random tie-break)
        best = max(row[a] for a in self.actions)
        return self.rng.choice([a for a in self.actions if row[a] == best])

    def learn(self, state, action, reward, next_state, terminal=False):
        state_key = self.get_state_key(state)
        next_state_key = self.get_state_key(next_state)

        row = self._ensure_state(state_key)
        next_row = self._ensure_state(next_state_key)

        current_q = row[action]
        max_next_q = 0.0 if terminal else max(next_row.values())

        # Q-Learning Update Rule
        new_q = current_q + self.learning_rate * (reward + self.discount_factor * max_next_q - current_q)
        row[action] = new_q

        if self.autosave:
            self.save_model()

    def load_model(self):
        if self.model_path and os.path.exists(self.model_path):
            try:
                with open(self.model_path, 'r') as f:
                    self.q_table = json.load(f)
            except (OSError, ValueError):
                self.q_table = {}

    def save_model(self):
        if not self.model_path:
            return
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        with open(self.model_path, 'w') as f:
            json.dump(self.q_table, f, indent=1)
