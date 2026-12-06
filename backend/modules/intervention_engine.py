from .rl_agent import RLAgent

NEGATIVE_STATES = ("frustrated", "confused", "bored")


def compute_reward(prev_state, new_state, is_correct=None):
    """
    Observable reward used both online and in the simulation testbed:
    leaving a negative affective state is rewarded, staying in (or entering)
    one is penalised, and a correct answer adds a small bonus.
    """
    if new_state == "engaged":
        reward = 1.0
    elif new_state == "neutral":
        reward = 0.3
    else:
        reward = -1.0
    if prev_state in NEGATIVE_STATES and new_state not in NEGATIVE_STATES:
        reward += 0.5  # recovery bonus
    if is_correct:
        reward += 0.2
    return reward


class InterventionEngine:
    def __init__(self, rl_agent=None):
        self.rl_agent = rl_agent or RLAgent()
        # learner_id -> (state, action) awaiting its reward
        self.pending = {}

    def choose_action(self, learner_id, affective_state):
        """Selects an intervention with the Q-learning policy (Eq. 3) and
        remembers it so the next interaction can provide the reward."""
        action = self.rl_agent.choose_action(affective_state)
        self.pending[learner_id] = (affective_state, action)
        return action

    def observe_outcome(self, learner_id, new_state, is_correct=None):
        """Closes the RL loop: rewards the last intervention given to this
        learner using the newly detected affective state."""
        if learner_id not in self.pending:
            return None
        prev_state, action = self.pending.pop(learner_id)
        reward = compute_reward(prev_state, new_state, is_correct)
        self.rl_agent.learn(prev_state, action, reward, new_state)
        return {"state": prev_state, "action": action, "reward": reward, "next_state": new_state}

    def get_intervention(self, affective_state, current_concept):
        # Use RL Agent to choose action based on state
        action = self.rl_agent.choose_action(affective_state)
        return self.describe_action(action, current_concept)

    @staticmethod
    def describe_action(action, current_concept):
        # Map RL actions to intervention objects
        if action == "hint":
            return {"type": "hint", "message": "Here is a hint to help you...", "action": "show_hint"}
        elif action == "visual_aid":
            return {
                "type": "visual_aid",
                "message": f"Here is a visual diagram for {current_concept}.",
                "action": "show_visual"
            }
        elif action == "break":
            return {
                "type": "break",
                "message": "You've been working hard! Take a 5-minute break.",
                "action": "suggest_break"
            }
        elif action == "mind_game":
            return {
                "type": "mind_game",
                "message": "Feeling tired? Let's play a quick mind game to refocus!",
                "action": "start_game"
            }
        elif action == "video":
            return {
                "type": "video",
                "message": "Let's take a moment to relax with a short video.",
                "action": "play_video"
            }
        elif action == "easier_problem":
            return {
                "type": "easier_problem",
                "message": "Let's try a simpler example first.",
                "action": "decrease_difficulty"
            }
        elif action == "challenge":
            return {
                "type": "challenge",
                "message": f"Ready for a bonus challenge on {current_concept}?",
                "action": "show_challenge"
            }
        return None

    def get_recommendation(self, risk_score, current_domain):
        if risk_score > 70:
            return {
                "action": "Review Foundations",
                "reason": "High risk of dropout detected. Strengthening basics is recommended.",
                "target": "beginner_concepts"
            }
        elif risk_score > 40:
            return {
                "action": "Practice More",
                "reason": "You're doing okay, but a bit more practice will help solidify concepts.",
                "target": "practice_problems"
            }
        else:
            return {
                "action": "Advance to Next Level",
                "reason": "Great performance! You are ready for more advanced topics.",
                "target": "advanced_concepts"
            }
