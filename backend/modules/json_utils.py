"""
json_utils.py
=============
Robust extraction of structured (JSON) payloads from free-form LLM output.

This module implements the *revised* Algorithm 1 of the paper ("Robust JSON
Boundary Extraction").  The original algorithm took the substring between the
first '{' and the last '}'.  That heuristic silently fails for top-level JSON
arrays (e.g. a quiz returned as ``[{...}, {...}]`` becomes ``{...}, {...}``)
and for responses that contain braces in trailing commentary.  The revised
version:

  1. strips Markdown code fences,
  2. tries a direct parse (fast path),
  3. scans candidate start positions ('{' or '[') and finds the *balanced*
     closing bracket while respecting string literals and escape sequences,
  4. applies a small set of conservative repairs (trailing commas, invalid
     backslash escapes such as LaTeX ``\\(``, typographic quotes, Python-style
     literals) before giving up.

The legacy strategies are kept as separate functions so that they can be
benchmarked against each other (see ``backend/research/exp_json.py``).
"""

import ast
import json
import re

_FENCE_RE = re.compile(r"```[ \t]*(?:json|JSON|javascript|js)?[ \t]*\n?|```")
_TRAILING_COMMA_RE = re.compile(r",(\s*[}\]])")
_VALID_ESCAPES = set('"\\/bfnrtu')


def _fix_invalid_escapes(text):
    """Doubles backslashes that do not start a valid JSON escape sequence
    (typically LaTeX such as ``\\frac`` or ``\\(`` inside string values) while
    leaving valid pairs such as ``\\\\`` or ``\\n`` untouched."""
    out = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "\\":
            nxt = text[i + 1] if i + 1 < n else ""
            valid = nxt != "" and nxt in _VALID_ESCAPES
            if nxt == "u":
                valid = re.match(r"[0-9a-fA-F]{4}", text[i + 2:i + 6]) is not None
            if valid:
                out.append(ch + nxt)
                i += 2
                continue
            out.append("\\\\")
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def strip_markdown(text):
    """Removes Markdown code fences (```json ... ```) from an LLM response."""
    if text is None:
        return ""
    return _FENCE_RE.sub("", text).strip()


def find_balanced_end(text, start):
    """
    Returns the index of the bracket that closes the bracket at ``text[start]``
    (``{`` or ``[``), or -1 if the structure is never closed.  Brackets that
    appear inside JSON string literals are ignored.
    """
    pairs = {"{": "}", "[": "]"}
    if start < 0 or start >= len(text) or text[start] not in pairs:
        return -1
    stack = []
    in_string = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch in pairs:
            stack.append(pairs[ch])
        elif ch in "}]":
            if not stack or stack[-1] != ch:
                return -1  # mismatched bracket -> malformed candidate
            stack.pop()
            if not stack:
                return i
    return -1


def _repairs(candidate):
    """Yields progressively repaired variants of a JSON candidate string."""
    fixed = _TRAILING_COMMA_RE.sub(r"\1", candidate)
    yield fixed
    fixed = _fix_invalid_escapes(fixed)
    yield fixed
    if '"' not in fixed and ("“" in fixed or "”" in fixed):
        yield fixed.replace("“", '"').replace("”", '"')


def _loads_with_repair(candidate):
    try:
        return json.loads(candidate), None
    except (ValueError, TypeError) as exc:
        first_error = str(exc)
    for variant in _repairs(candidate):
        try:
            return json.loads(variant), None
        except (ValueError, TypeError):
            continue
    # Last resort: Python-literal syntax (single quotes, True/False/None).
    # ast.literal_eval only evaluates literals, so this is safe.
    try:
        value = ast.literal_eval(candidate)
        if isinstance(value, (dict, list)):
            return value, None
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        pass
    return None, first_error


def extract_json(text, expect=None, max_candidates=8):
    """
    Extracts the first well-formed JSON object/array from ``text``.

    Args:
        text: raw LLM response.
        expect: ``"array"``, ``"object"`` or ``None`` (accept either).
        max_candidates: number of start positions to try.

    Returns:
        (value, error) where ``error`` is ``None`` on success.
    """
    if not text or not str(text).strip():
        return None, "Empty response"

    clean = strip_markdown(str(text))
    wanted = {"array": (list,), "object": (dict,)}.get(expect, (dict, list))

    # Fast path: the whole response is valid JSON.
    try:
        value = json.loads(clean)
        if isinstance(value, wanted):
            return value, None
    except (ValueError, TypeError):
        pass

    openers = {"array": "[", "object": "{"}.get(expect, "{[")
    starts = [i for i, ch in enumerate(clean) if ch in openers][:max_candidates]
    last_error = "No JSON structure found"
    for start in starts:
        end = find_balanced_end(clean, start)
        if end == -1:
            last_error = "Unbalanced or truncated JSON"
            continue
        value, err = _loads_with_repair(clean[start:end + 1])
        if err is None and isinstance(value, wanted):
            return value, None
        last_error = err or "Unexpected JSON type"
    return None, last_error


# ---------------------------------------------------------------------------
# Legacy strategies (kept for benchmarking / backward comparison)
# ---------------------------------------------------------------------------

def extract_json_naive(text):
    """Strategy S0: direct ``json.loads`` on the raw response."""
    try:
        return json.loads(text), None
    except (ValueError, TypeError) as exc:
        return None, str(exc)


def extract_json_fence_strip(text):
    """Strategy S1: strip ```json fences then ``json.loads`` (used previously by
    the Study Buddy, Roadmap, Graph and Story generators)."""
    try:
        cleaned = (text or "").replace("```json", "").replace("```", "").strip()
        return json.loads(cleaned), None
    except (ValueError, TypeError) as exc:
        return None, str(exc)


def extract_json_first_last_brace(text):
    """Strategy S2: the original Algorithm 1 -- substring between the first
    '{' and the last '}'."""
    clean = strip_markdown(text or "")
    start, end = clean.find("{"), clean.rfind("}")
    if start == -1 or end <= start:
        return None, "No braces"
    try:
        return json.loads(clean[start:end + 1]), None
    except (ValueError, TypeError) as exc:
        return None, str(exc)


# ---------------------------------------------------------------------------
# Schema validation helpers
# ---------------------------------------------------------------------------

def validate_quiz(value, min_questions=1):
    """True if ``value`` is a list of MCQ items whose correct answer is one of
    the listed options."""
    if not isinstance(value, list) or len(value) < min_questions:
        return False
    for item in value:
        if not isinstance(item, dict):
            return False
        question = item.get("question")
        options = item.get("options")
        answer = item.get("correct_answer", item.get("correct"))
        if not isinstance(question, str) or not question.strip():
            return False
        if not isinstance(options, list) or len(options) < 2:
            return False
        if answer not in options:
            return False
    return True


def validate_roadmap(value):
    return isinstance(value, list) and len(value) > 0 and all(
        isinstance(s, dict) and "topic" in s and "description" in s for s in value)


def validate_graph(value):
    return (isinstance(value, dict) and isinstance(value.get("nodes"), list)
            and isinstance(value.get("edges"), list) and len(value["nodes"]) > 0)


def validate_story(value):
    return (isinstance(value, dict) and isinstance(value.get("pages"), list)
            and len(value["pages"]) > 0)
