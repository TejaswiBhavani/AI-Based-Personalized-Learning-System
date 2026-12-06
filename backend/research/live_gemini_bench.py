"""
live_gemini_bench.py
====================
Live benchmark of the LLM layer through the *project's own agents*.

Every agent call goes through ``modules.gemini_client.gemini_client`` (time-gap
smoother, Eq. 8, and retry policy).  The client is wrapped so that the raw
response text, smoother wait, API round-trip time and attempt count of every
call are recorded to ``research/results/live_llm_calls.jsonl``.  The raw texts
are later re-parsed offline by ``exp_json.py`` with every extraction strategy,
so the parsing results are reproducible without calling the API again.

Usage (from backend/):  python -m research.live_gemini_bench
"""

import json
import os
import sys
import time

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(BACKEND, ".env"))

from modules.gemini_client import gemini_client  # noqa: E402
from modules.ai_tutor import AITutor  # noqa: E402
from modules.study_buddy_agent import study_buddy_agent  # noqa: E402
from modules.roadmap_agent import roadmap_agent  # noqa: E402
from modules.graph_agent import graph_agent  # noqa: E402
from modules.emotional_agent import EmotionalAgent  # noqa: E402

RESULTS = os.path.join(BACKEND, "research", "results")
OUT = os.path.join(RESULTS, "live_llm_calls.jsonl")

TOPICS = ["Variables and Data Types", "Fractions", "Photosynthesis",
          "Newton's Laws of Motion", "Linear Regression"]
COMPLEXITY_LEVELS = [3.0, 4.5, 6.2, 7.8]   # one C(u) value per prompt band
GOALS = ["Become a junior web developer", "Learn the basics of machine learning",
         "Prepare for a high-school algebra exam", "Understand how computers work",
         "Learn Python for data analysis", "Learn the fundamentals of chemistry",
         "Get started with mobile app development", "Understand basic statistics"]
GRAPH_DOMAINS = ["Basic Chemistry", "Web Development", "Statistics", "World History"]

_original = gemini_client.generate_content
_context = {}


def _recording_generate(prompt, model="gemini-2.5-flash-lite"):
    t0 = time.time()
    text, error = _original(prompt, model=model)
    call = dict(gemini_client.last_call)
    record = {
        "agent": _context.get("agent"), "task": _context.get("task"),
        "meta": _context.get("meta", {}), "expect": _context.get("expect"),
        "prompt_chars": len(prompt), "response_chars": len(text or ""),
        "total_s": round(time.time() - t0, 4), "wait_s": round(call.get("wait_s", 0.0), 4),
        "api_s": round(call.get("api_s", 0.0), 4), "attempts": call.get("attempts"),
        "status": call.get("status"), "error": error, "raw": text,
        "quota_ids": call.get("quota_ids", []),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    with open(OUT, "a", encoding="utf8") as f:
        f.write(json.dumps(record) + "\n")
    print(f"[{record['agent']}/{record['task']}] status={record['status']} "
          f"api={record['api_s']:.2f}s wait={record['wait_s']:.2f}s chars={record['response_chars']}"
          + (f" ERROR={error}" if error else ""), flush=True)
    return text, error


def _ctx(agent, task, expect=None, **meta):
    _context.clear()
    _context.update({"agent": agent, "task": task, "expect": expect, "meta": meta})


def main():
    os.makedirs(RESULTS, exist_ok=True)
    if os.path.exists(OUT):
        os.replace(OUT, OUT + ".bak")
    gemini_client.generate_content = _recording_generate

    tutor = AITutor()
    emo = EmotionalAgent()
    lessons = []

    # 1. AI Tutor lessons across C(u) bands (latency + readability analysis)
    for topic in TOPICS:
        for cu in COMPLEXITY_LEVELS:
            _ctx("ai_tutor", "lesson", None, topic=topic, complexity=cu)
            text, err = tutor.generate_content(topic, learning_style="visual", complexity_score=cu)
            if text:
                lessons.append((topic, cu, text))

    # 2. AI Tutor quiz generation (JSON array) from the lowest/highest band lessons
    for topic, cu, text in [x for x in lessons if x[1] in (3.0, 7.8)]:
        _ctx("ai_tutor", "quiz", "array", topic=topic, complexity=cu)
        tutor.generate_quiz(text)

    # 3. Study Buddy quiz from "uploaded" study text (JSON array)
    for topic, cu, text in [x for x in lessons if x[1] in (4.5, 6.2)]:
        _ctx("study_buddy", "quiz_from_text", "array", topic=topic, complexity=cu)
        study_buddy_agent.generate_quiz_from_text(text)

    # 4. Roadmap agent (JSON array)
    for goal in GOALS:
        _ctx("roadmap", "roadmap", "array", goal=goal)
        roadmap_agent.generate_roadmap(goal)

    # 5. Graph agent (large JSON object)
    for domain in GRAPH_DOMAINS:
        _ctx("graph_agent", "knowledge_graph", "object", domain=domain)
        graph_agent.generate_graph(domain)

    # 6. Emotional agent: story (JSON object) and short affective messages (text)
    for topic in TOPICS[:4]:
        _ctx("emotional_agent", "story", "object", topic=topic)
        emo.get_response("tired", topic)
    for state, topics in (("confused", TOPICS[:4]), ("bored", TOPICS[:4]), ("engaged", TOPICS[:2])):
        for topic in topics:
            _ctx("emotional_agent", f"message_{state}", None, topic=topic)
            emo.get_response(state, topic)

    # 7. AI Tutor quiz evaluation (JSON object)
    for topic, cu, text in lessons[:4]:
        quiz = [{"id": 1, "question": f"What is the main idea of {topic}?",
                 "options": ["A", "B", "C", "D"], "correct_answer": "A"}]
        _ctx("ai_tutor", "evaluate", "object", topic=topic)
        tutor.evaluate_quiz(text[:1500], {"1": "B"}, quiz)

    gemini_client.generate_content = _original
    print("client stats:", json.dumps(gemini_client.stats))
    with open(os.path.join(RESULTS, "live_llm_client_stats.json"), "w") as f:
        json.dump(gemini_client.stats, f, indent=2)


if __name__ == "__main__":
    main()
