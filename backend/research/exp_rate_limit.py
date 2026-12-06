"""
exp_rate_limit.py
=================
E6  Discrete-event simulation of classroom traffic against a rolling
    15-requests-per-minute quota (the limit assumed by GeminiClient).

Each of N learners issues LLM requests as a Poisson process (one request per
120 s on average).  Service times are re-sampled from the API round-trip
times measured in the live benchmark (fallback: log-normal, median 2 s).
Strategies:
  none            send immediately, no retry
  retry_only      send immediately, exponential backoff (1,2,4,8,16 s)
  smoother        Eq. 8 time-gap smoother (Δmin = 4 s), one process, retries
  smoother_4w     Eq. 8 inside each of 4 worker processes (gunicorn -w 4), retries
  smoother_4w_legacy  as above but with the original client behaviour, which
                  treated every 429 as a daily-quota error and did not retry
  token_bucket    shared bucket (capacity 3, refill 0.25 tokens/s), retries
"""

import heapq
import json
import math
import os
import random
import sys
from collections import deque

import numpy as np

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
from research.stats_utils import mean_ci  # noqa: E402

RESULTS = os.path.join(BACKEND, "research", "results")
QUOTA, WINDOW = 15, 60.0
DELTA_MIN = 4.0
REQ_INTERVAL = 120.0
HORIZON = 3600.0
CLASS_SIZES = [5, 10, 15, 20, 25, 30, 35, 40, 50]
SEEDS = list(range(10))
STRATEGIES = ["none", "retry_only", "smoother", "smoother_4w", "smoother_4w_legacy", "token_bucket"]
ABANDON_S = 30.0


def load_service_times():
    path = os.path.join(RESULTS, "live_llm_calls.jsonl")
    vals = []
    if os.path.exists(path):
        with open(path, encoding="utf8") as f:
            for line in f:
                r = json.loads(line)
                if r.get("status") == 200 and r.get("attempts") == 1:
                    vals.append(r["api_s"])
    return vals


def simulate(strategy, n_learners, seed, service_times):
    rng = random.Random(seed * 7919 + n_learners)
    workers = 4 if strategy.startswith("smoother_4w") else 1
    retries = strategy != "none" and not strategy.endswith("legacy")
    smooth = strategy.startswith("smoother")
    bucket = strategy == "token_bucket"

    def service():
        if service_times:
            return rng.choice(service_times)
        return 2.0 * math.exp(rng.gauss(0, 0.5))

    events, seq = [], 0
    for learner in range(n_learners):
        t = rng.expovariate(1.0 / REQ_INTERVAL)
        while t < HORIZON:
            heapq.heappush(events, (t, seq, "arrive", {"arrival": t, "attempt": 0, "worker": rng.randrange(workers)}))
            seq += 1
            t += rng.expovariate(1.0 / REQ_INTERVAL)

    last_dispatch = [-1e9] * workers
    tb_time, tb_tokens, tb_cap, tb_rate = 0.0, 3.0, 3.0, QUOTA / WINDOW
    accepted = deque()
    n_calls = n_429 = 0
    done, failed = [], 0

    while events:
        t, _, kind, req = heapq.heappop(events)
        if kind == "arrive":
            # ---- client-side dispatch time (smoother / bucket) -------------
            d = t
            if smooth:
                w = req["worker"]
                d = max(t, last_dispatch[w] + DELTA_MIN)
                last_dispatch[w] = d
            elif bucket:
                t0 = max(t, tb_time)
                tokens = min(tb_cap, tb_tokens + tb_rate * (t0 - tb_time))
                if tokens >= 1.0:
                    d, tokens = t0, tokens - 1.0
                else:
                    d, tokens = t0 + (1.0 - tokens) / tb_rate, 0.0
                tb_time, tb_tokens = d, tokens
            heapq.heappush(events, (d, seq, "dispatch", req))
            seq += 1
            continue
        # ---- server-side rolling quota (events processed in dispatch order) --
        d = t
        while accepted and accepted[0] <= d - WINDOW:
            accepted.popleft()
        n_calls += 1
        if len(accepted) >= QUOTA:
            n_429 += 1
            if retries and req["attempt"] < 4:
                backoff = 2 ** req["attempt"]
                hint = min(30.0, accepted[0] + WINDOW - d)      # RetryInfo-style hint
                nxt = d + 0.2 + max(backoff, hint if strategy != "retry_only" else 0.0)
                heapq.heappush(events, (nxt, seq, "arrive", dict(req, attempt=req["attempt"] + 1)))
                seq += 1
            else:
                failed += 1
            continue
        accepted.append(d)
        done.append(d + service() - req["arrival"])

    total = len(done) + failed
    lat = np.array(done) if done else np.array([0.0])
    return {
        "requests": total,
        "api_calls": n_calls,
        "api_429_rate": n_429 / max(1, n_calls),
        "fail_rate": failed / max(1, total),
        "p50_s": float(np.percentile(lat, 50)),
        "p95_s": float(np.percentile(lat, 95)),
        "slow_rate": float((lat > ABANDON_S).sum() / max(1, total)),
        "offered_rpm": n_learners * 60.0 / REQ_INTERVAL,
    }


def main():
    os.makedirs(RESULTS, exist_ok=True)
    service_times = load_service_times()
    print(f"service-time samples from live benchmark: {len(service_times)}")
    out = {"config": {"quota_rpm": QUOTA, "delta_min_s": DELTA_MIN, "request_interval_s": REQ_INTERVAL,
                      "horizon_s": HORIZON, "seeds": SEEDS, "service_samples": len(service_times),
                      "abandon_threshold_s": ABANDON_S},
           "results": {}}
    for strat in STRATEGIES:
        out["results"][strat] = {}
        for n in CLASS_SIZES:
            runs = [simulate(strat, n, s, service_times) for s in SEEDS]
            agg = {}
            for k in runs[0]:
                mu, h = mean_ci([r[k] for r in runs])
                agg[k] = {"mean": mu, "ci95": h}
            out["results"][strat][str(n)] = agg
        print(strat, " ".join(f"N={n}:429={out['results'][strat][str(n)]['api_429_rate']['mean']:.2f}"
                              f"/fail={out['results'][strat][str(n)]['fail_rate']['mean']:.2f}"
                              f"/p95={out['results'][strat][str(n)]['p95_s']['mean']:.0f}s"
                              for n in CLASS_SIZES), flush=True)
    with open(os.path.join(RESULTS, "rate_limit_results.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
