from datetime import datetime
import math

class AffectiveAnalyzer:
    """
    Affective state detection and risk scoring as described in the paper:
    - Equation 2: Risk(u) = (ΣE_inc / N_window) × 100 + δ × max(0, Δt_res − τ)
    - Fig. 2 states: engaged, confused, bored, frustrated
    
    Parameters:
        delta (float): Weighting factor for latency component (default: 0.3)
        tau_ms (int): Expected baseline response time in ms (default: 30000 = 30s)
        window_size (int): Number of recent interactions to analyze
    """

    def __init__(self, delta=0.3, tau_ms=30000, window_size=10):
        self.delta = delta      # δ — latency weighting factor (Eq. 2)
        self.tau_ms = tau_ms    # τ — expected baseline response time (Eq. 2)
        self.window_size = window_size

    def analyze_state(self, interaction_log):
        """
        Maps interaction patterns to affective states aligned with Fig. 2 of the paper:
          - frustrated: high errors + high latency (struggling hard)
          - confused:   high errors + low latency (fast guessing)
          - bored:      low errors + high latency (too easy / fatigued)
          - engaged:    low errors + low latency (flow state)
          - neutral:    default / insufficient data
        """
        if not interaction_log:
            return "neutral"

        recent_logs = interaction_log[-5:]  # Analyze last 5 interactions

        # 1. Error Rate (0.0 – 1.0)
        incorrect_count = sum(1 for log in recent_logs if not log.get('is_correct', True))
        error_rate = incorrect_count / len(recent_logs)

        # 2. Latency Score — normalized to [0, 1] (cap at 60 s = 60000 ms)
        avg_latency_ms = sum(log.get('response_time_ms', 0) for log in recent_logs) / len(recent_logs)
        latency_score = min(avg_latency_ms / 60000.0, 1.0)

        # Weighted Decision — paper Fig. 2 state mapping
        if error_rate > 0.6:
            if latency_score > 0.5:
                return "frustrated"   # High error + slow → frustrated (struggling)
            else:
                return "confused"     # High error + fast → confused (guessing)

        if error_rate < 0.2:
            if latency_score > 0.8:
                return "bored"        # Low error + very slow → bored / fatigued
            elif latency_score < 0.4:
                return "engaged"      # Low error + fast → engaged (flow state)

        return "neutral"

    def get_risk_score(self, interaction_log):
        """
        Computes Affective Risk Score using Equation 2 from the paper:

            Risk(u) = (ΣE_inc / N_window) × 100 + δ × max(0, Δt_res − τ)

        where:
            ΣE_inc   = count of incorrect interactions in the window
            N_window = window size
            δ        = self.delta (latency weighting factor)
            Δt_res   = average response time in the window (ms)
            τ        = self.tau_ms (expected baseline time in ms)

        The latency term penalizes unusually slow responses, capturing
        cognitive load or disengagement beyond pure error rate.
        """
        if not interaction_log:
            return 0

        recent_logs = interaction_log[-self.window_size:]
        n = len(recent_logs)

        # Error rate component
        error_count = sum(1 for log in recent_logs if not log.get('is_correct', True))
        error_term = (error_count / n) * 100

        # Latency component — δ × max(0, Δt_res − τ)
        avg_latency_ms = sum(log.get('response_time_ms', 0) for log in recent_logs) / n
        latency_term = self.delta * max(0, avg_latency_ms - self.tau_ms)

        raw_risk = error_term + latency_term

        # Cap at 100 and round
        return min(round(raw_risk), 100)

