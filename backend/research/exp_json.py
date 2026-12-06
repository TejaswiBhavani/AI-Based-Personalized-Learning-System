"""
exp_json.py
===========
E7  Live LLM layer: per-agent latency and readability of AI-Tutor lessons
    across complexity bands C(u) (Eq. 1), from research/results/live_llm_calls.jsonl.
E8  Structured-output extraction:
    (a) every structured live response re-parsed with four strategies;
    (b) a perturbation corpus built from the real payloads (fences, preambles,
        trailing commentary, trailing commas, unescaped LaTeX, Python literals,
        truncation) to stress-test each strategy.
"""

import copy
import json
import os
import random
import re
import sys

import numpy as np

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)

from modules.json_utils import (extract_json, extract_json_fence_strip,  # noqa: E402
                                extract_json_first_last_brace, extract_json_naive,
                                validate_graph, validate_quiz, validate_roadmap, validate_story)

RESULTS = os.path.join(BACKEND, "research", "results")
LIVE = os.path.join(RESULTS, "live_llm_calls.jsonl")

STRATEGIES = {
    "S0_naive": lambda text, expect: extract_json_naive(text),
    "S1_fence_strip": lambda text, expect: extract_json_fence_strip(text),
    "S2_first_last_brace": lambda text, expect: extract_json_first_last_brace(text),
    "S3_balanced_repair": lambda text, expect: extract_json(text, expect=expect),
}

VALIDATORS = {
    ("ai_tutor", "quiz"): validate_quiz,
    ("study_buddy", "quiz_from_text"): validate_quiz,
    ("roadmap", "roadmap"): validate_roadmap,
    ("graph_agent", "knowledge_graph"): validate_graph,
    ("emotional_agent", "story"): validate_story,
    ("ai_tutor", "evaluate"): lambda v: isinstance(v, dict) and "score" in v,
}


# -- readability -------------------------------------------------------------

def _plain(md):
    md = re.sub(r"```.*?```", " ", md, flags=re.S)
    md = re.sub(r"`[^`]*`", " ", md)
    md = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", md)
    md = re.sub(r"^\s*#+\s*", "", md, flags=re.M)
    md = re.sub(r"^\s*[-*+]\s+", "", md, flags=re.M)
    md = re.sub(r"^\s*\d+\.\s+", "", md, flags=re.M)
    md = md.replace("**", "").replace("__", "").replace("*", "")
    # bullet / heading lines without terminal punctuation count as sentences
    lines = [ln.strip() for ln in md.splitlines() if ln.strip()]
    return " ".join(ln if ln[-1] in ".!?:" else ln + "." for ln in lines)


def _syllables(word):
    w = word.lower()
    groups = re.findall(r"[aeiouy]+", w)
    n = len(groups)
    if w.endswith("e") and not w.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(1, n)


def fk_grade(md):
    text = _plain(md)
    sentences = max(1, len(re.findall(r"[.!?:]+", text)))
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", text)
    if not words:
        return float("nan"), 0
    syl = sum(_syllables(w) for w in words)
    grade = 0.39 * len(words) / sentences + 11.8 * syl / len(words) - 15.59
    return grade, len(words)


def long_word_ratio(md):
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", _plain(md))
    return sum(1 for w in words if _syllables(w) >= 3) / max(1, len(words))


# -- live summary -------------------------------------------------------------

def load_live():
    rows = []
    with open(LIVE, encoding="utf8") as f:
        for line in f:
            rows.append(json.loads(line))
    return rows


def live_summary(rows):
    groups = {}
    for r in rows:
        key = f"{r['agent']}/{r['task']}"
        key = key if not r["task"].startswith("message_") else f"{r['agent']}/message"
        groups.setdefault(key, []).append(r)
    lat = {}
    for k, rs in groups.items():
        ok = [r for r in rs if r["status"] == 200]
        api = np.array([r["api_s"] for r in ok]) if ok else np.array([np.nan])
        tot = np.array([r["total_s"] for r in ok]) if ok else np.array([np.nan])
        lat[k] = {"n": len(rs), "ok": len(ok),
                  "api_median": float(np.median(api)), "api_p95": float(np.percentile(api, 95)),
                  "api_std": float(np.std(api, ddof=1)) if len(api) > 1 else 0.0,
                  "total_median": float(np.median(tot)),
                  "wait_median": float(np.median([r["wait_s"] for r in ok])) if ok else float("nan"),
                  "response_chars_median": float(np.median([r["response_chars"] for r in ok])) if ok else 0}
    all_ok = [r for r in rows if r["status"] == 200]
    overall = {"n": len(rows), "ok": len(all_ok),
               "http_429": sum(1 for r in rows if r["status"] == 429),
               "retried": sum(1 for r in rows if (r.get("attempts") or 1) > 1),
               "api_median": float(np.median([r["api_s"] for r in all_ok])),
               "api_p95": float(np.percentile([r["api_s"] for r in all_ok], 95)),
               "total_median": float(np.median([r["total_s"] for r in all_ok])),
               "total_p95": float(np.percentile([r["total_s"] for r in all_ok], 95)),
               "wait_mean": float(np.mean([r["wait_s"] for r in all_ok])),
               "wait_total": float(np.sum([r["wait_s"] for r in all_ok])),
               "first": rows[0]["timestamp"], "last": rows[-1]["timestamp"]}
    # readability by complexity band
    lessons = [r for r in all_ok if r["task"] == "lesson" and r["raw"]]
    read = {}
    for r in lessons:
        cu = str(r["meta"]["complexity"])
        g, n = fk_grade(r["raw"])
        read.setdefault(cu, {"fk": [], "words": [], "long": []})
        read[cu]["fk"].append(g)
        read[cu]["words"].append(n)
        read[cu]["long"].append(long_word_ratio(r["raw"]))
    read_summary = {cu: {"fk_mean": float(np.mean(v["fk"])), "fk_sd": float(np.std(v["fk"], ddof=1)),
                         "fk_values": v["fk"], "words_mean": float(np.mean(v["words"])),
                         "long_word_ratio": float(np.mean(v["long"])), "n": len(v["fk"])}
                    for cu, v in sorted(read.items(), key=lambda x: float(x[0]))}
    # Spearman correlation between C(u) and FK grade (rank-based, no scipy)
    xs = [float(r["meta"]["complexity"]) for r in lessons]
    ys = [fk_grade(r["raw"])[0] for r in lessons]
    rx = np.argsort(np.argsort(xs, kind="mergesort"), kind="mergesort").astype(float)
    ry = np.argsort(np.argsort(ys, kind="mergesort"), kind="mergesort").astype(float)
    # average ranks for ties in x
    for v in set(xs):
        idx = [i for i, x in enumerate(xs) if x == v]
        rx[idx] = np.mean(rx[idx])
    rho = float(np.corrcoef(rx, ry)[0, 1]) if len(xs) > 2 else float("nan")
    return {"latency": lat, "overall": overall, "readability": read_summary, "spearman_cu_fk": rho}


# -- extraction on live responses ------------------------------------------------

def is_success(agent, task, value, err):
    if err is not None:
        return False
    validator = VALIDATORS.get((agent, task))
    return bool(validator(value)) if validator else value is not None


def live_extraction(rows):
    structured = [r for r in rows if r.get("expect") and r["status"] == 200 and r["raw"]]
    per_task = {}
    for r in structured:
        key = f"{r['agent']}/{r['task']}"
        per_task.setdefault(key, {s: 0 for s in STRATEGIES})
        per_task[key]["n"] = per_task[key].get("n", 0) + 1
        for name, fn in STRATEGIES.items():
            v, e = fn(r["raw"], r["expect"])
            per_task[key][name] += is_success(r["agent"], r["task"], v, e)
    totals = {s: sum(t[s] for t in per_task.values()) for s in STRATEGIES}
    n = sum(t["n"] for t in per_task.values())
    fenced = sum(1 for r in structured if "```" in r["raw"])
    return {"per_task": per_task, "totals": totals, "n": n, "fenced_responses": fenced}


# -- perturbation corpus -----------------------------------------------------------

def _dumps(v):
    return json.dumps(v, ensure_ascii=False, indent=2)


def _inject_latex(value):
    """Puts an unescaped LaTeX fragment into the first string field."""
    v = copy.deepcopy(value)

    def visit(node):
        if isinstance(node, dict):
            for k in node:
                if isinstance(node[k], str):
                    node[k] = node[k] + r" (see \(x^2\) and \sqrt{y})"
                    return True
                if visit(node[k]):
                    return True
        elif isinstance(node, list):
            for item in node:
                if visit(item):
                    return True
        return False
    visit(v)
    return v


def _trailing_commas(text):
    return re.sub(r"(\S)(\s*\n\s*[}\]])", r"\1,\2", text, count=3)


def _python_literal(value):
    return repr(value)


PERTURBATIONS = ["P0_clean", "P1_fenced", "P2_preamble", "P3_trailing_note", "P4_trailing_commas",
                 "P5_unescaped_latex", "P6_python_literal", "P7_truncated"]


def perturb(kind, value, rng):
    """Returns (text, expected_value or None if the payload is unrecoverable)."""
    s = _dumps(value)
    if kind == "P0_clean":
        return s, value
    if kind == "P1_fenced":
        return f"```json\n{s}\n```", value
    if kind == "P2_preamble":
        return f"Sure! Here is the requested output:\n\n```json\n{s}\n```", value
    if kind == "P3_trailing_note":
        return f"{s}\n\nNote: replace the placeholders {{like this}} as needed [optional].", value
    if kind == "P4_trailing_commas":
        return _trailing_commas(s), value
    if kind == "P5_unescaped_latex":
        latex_value = _inject_latex(value)
        raw = _dumps(latex_value).replace("\\\\", "\\")      # model forgets to escape
        return raw, latex_value
    if kind == "P6_python_literal":
        return _python_literal(value), value
    if kind == "P7_truncated":
        return s[: int(len(s) * rng.uniform(0.6, 0.95))], None
    raise ValueError(kind)


def perturbation_corpus(rows, seed=0):
    rng = random.Random(seed)
    payloads = []
    for r in rows:
        if r.get("expect") and r["status"] == 200 and r["raw"]:
            v, e = extract_json(r["raw"], expect=r["expect"])
            if is_success(r["agent"], r["task"], v, e):
                payloads.append((r["agent"], r["task"], r["expect"], v))
    res = {p: {s: 0 for s in STRATEGIES} for p in PERTURBATIONS}
    false_accept = {s: 0 for s in STRATEGIES}
    for agent, task, expect, value in payloads:
        for p in PERTURBATIONS:
            text, expected = perturb(p, value, rng)
            for name, fn in STRATEGIES.items():
                got, err = fn(text, expect)
                if expected is None:
                    if is_success(agent, task, got, err):
                        false_accept[name] += 1
                else:
                    res[p][name] += (err is None and got == expected)
    n = len(payloads)
    recoverable = [p for p in PERTURBATIONS if p != "P7_truncated"]
    overall = {s: sum(res[p][s] for p in recoverable) / (n * len(recoverable)) for s in STRATEGIES}
    return {"n_payloads": n, "per_perturbation": res, "overall_recoverable": overall,
            "truncated_false_accept": false_accept}


def main():
    rows = load_live()
    out = {"live": live_summary(rows), "live_extraction": live_extraction(rows),
           "perturbation": perturbation_corpus(rows)}
    with open(os.path.join(RESULTS, "llm_results.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out["live"]["overall"], indent=1))
    print(json.dumps({k: {m: round(v[m], 2) for m in ("api_median", "api_p95", "total_median")}
                      for k, v in out["live"]["latency"].items()}, indent=1))
    print("readability:", json.dumps({k: (round(v["fk_mean"], 2), round(v["long_word_ratio"], 3))
                                      for k, v in out["live"]["readability"].items()}),
          "rho", round(out["live"]["spearman_cu_fk"], 3))
    print("live extraction:", json.dumps(out["live_extraction"]["totals"]), "of", out["live_extraction"]["n"],
          "fenced", out["live_extraction"]["fenced_responses"])
    print("perturbation overall:", json.dumps({k: round(v, 3) for k, v in out["perturbation"]["overall_recoverable"].items()}))
    for p, v in out["perturbation"]["per_perturbation"].items():
        print(" ", p, v)
    print("truncated false accept:", out["perturbation"]["truncated_false_accept"])


if __name__ == "__main__":
    main()
