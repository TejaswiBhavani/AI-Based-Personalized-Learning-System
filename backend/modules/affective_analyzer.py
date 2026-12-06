from datetime import datetime
import math

class AffectiveAnalyzer:
    """
    Affective state detection and risk scoring as described in the paper:
    - Equation 2: Risk(u) = (ΣE_inc / N_window) × 100 + δ × max(0, Δt_res − τ)
    - Fig. 2 states: engaged, confused, bored, frustrated

    Parameters:
        delta (float): Weighting factor δ for the latency component, in risk
                       points per *second* of latency above τ (default: 1.0).
        tau_ms (int): Expected baseline response time τ in ms (default: 30000 = 30s)
        window_size (int): Number of recent interactions to analyze
        legacy_ms_units (bool): Reproduces the original implementation, which
                       applied δ to the latency excess expressed in
                       milliseconds.  With δ = 0.3 this saturated the score at
                       100 as soon as the mean latency exceeded τ by 0.34 s.
                       Kept only for the ablation in backend/research.
    """

    def __init__(self, delta=1.0, tau_ms=30000, window_size=10, legacy_ms_units=False):
        self.delta = delta      # δ — latency weighting factor (Eq. 2)
        self.tau_ms = tau_ms    # τ — expected baseline response time (Eq. 2)
        self.window_size = window_size
        self.legacy_ms_units = legacy_ms_units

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
        avg_latency_ms = sum(log.get('response_time_ms', 0) or 0 for log in recent_logs) / len(recent_logs)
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
            δ        = self.delta (risk points per second above τ)
            Δt_res   = average response time in the window (seconds)
            τ        = self.tau_ms / 1000 (expected baseline time in seconds)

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
        avg_latency_ms = sum(log.get('response_time_ms', 0) or 0 for log in recent_logs) / n
        if self.legacy_ms_units:
            latency_term = self.delta * max(0, avg_latency_ms - self.tau_ms)
        else:
            latency_term = self.delta * max(0.0, (avg_latency_ms - self.tau_ms) / 1000.0)

        raw_risk = error_term + latency_term

        # Cap at 100 and round
        return min(round(raw_risk), 100)
