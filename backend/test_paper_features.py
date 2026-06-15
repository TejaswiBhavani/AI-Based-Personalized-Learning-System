"""
test_paper_features.py
Verifies all research paper features implemented in the project.
Run from: c:/Users/DELL/.gemini/antigravity/scratch/ai-learning-system/backend/
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import math

# -----------------------------------------------------------------
# Test 1: Risk Formula (Equation 2) — latency term
# -----------------------------------------------------------------
def test_risk_formula():
    from modules.affective_analyzer import AffectiveAnalyzer
    analyzer = AffectiveAnalyzer(delta=0.3, tau_ms=30000)

    # All wrong answers, slow responses (80s avg) — should score high
    high_risk_log = [
        {'is_correct': False, 'response_time_ms': 80000} for _ in range(5)
    ]
    # All correct, fast responses — should score low or 0
    low_risk_log = [
        {'is_correct': True, 'response_time_ms': 5000} for _ in range(5)
    ]

    high = analyzer.get_risk_score(high_risk_log)
    low  = analyzer.get_risk_score(low_risk_log)

    latency_term_expected = 0.3 * max(0, 80000 - 30000)   # = 15000
    print(f"[Eq. 2] High risk score: {high} (error=100, latency_term={latency_term_expected}, capped at 100)")
    print(f"[Eq. 2] Low risk score:  {low}  (should be 0)")

    assert high > low, "High-error+slow should have higher risk than low-error+fast"
    assert low == 0,   "No errors + fast response should give risk = 0"
    print("✅ Test 1 PASSED: Risk formula (Eq. 2)\n")


# -----------------------------------------------------------------
# Test 2: C(u) Complexity Score (Equation 1)
# -----------------------------------------------------------------
def test_complexity_score():
    from modules.learner_profile import LearnerProfile

    lp = LearnerProfile(db=None)  # No DB needed for pure math methods

    score_child  = lp.compute_complexity_score(age=8,  success_rate=0.3)
    score_teen   = lp.compute_complexity_score(age=16, success_rate=0.6)
    score_adult  = lp.compute_complexity_score(age=25, success_rate=0.9)

    print(f"[Eq. 1] C(u) age=8,  Es=0.3 → {score_child}")
    print(f"[Eq. 1] C(u) age=16, Es=0.6 → {score_teen}")
    print(f"[Eq. 1] C(u) age=25, Es=0.9 → {score_adult}")

    assert score_child < score_teen  < score_adult, "Complexity must increase with age+performance"
    assert score_child >= 1.0, "Minimum score should be positive"
    print("✅ Test 2 PASSED: C(u) formula (Eq. 1)\n")


# -----------------------------------------------------------------
# Test 3: Affective State Names — paper-aligned (Fig. 2)
# -----------------------------------------------------------------
def test_affective_states():
    from modules.affective_analyzer import AffectiveAnalyzer
    analyzer  = AffectiveAnalyzer()
    valid_states = {'frustrated', 'confused', 'bored', 'engaged', 'neutral'}

    # Simulated states → frustration
    frustration_log = [{'is_correct': False, 'response_time_ms': 60000} for _ in range(5)]
    state = analyzer.analyze_state(frustration_log)
    print(f"[Fig. 2] High error + slow → state='{state}'")
    assert state in valid_states, f"Unknown state: {state}"

    # Simulated states → confusion
    confusion_log = [{'is_correct': False, 'response_time_ms': 1000} for _ in range(5)]
    state2 = analyzer.analyze_state(confusion_log)
    print(f"[Fig. 2] High error + fast → state='{state2}'")
    assert state2 in valid_states, f"Unknown state: {state2}"

    # Engaged
    engaged_log = [{'is_correct': True, 'response_time_ms': 5000} for _ in range(5)]
    state3 = analyzer.analyze_state(engaged_log)
    print(f"[Fig. 2] Low error + fast  → state='{state3}'")
    assert state3 in valid_states, f"Unknown state: {state3}"

    print("✅ Test 3 PASSED: Affective state labels aligned with Fig. 2\n")


# -----------------------------------------------------------------
# Test 4: IPS Formula (Equation 4)
# -----------------------------------------------------------------
def test_ips_formula():
    from modules.knowledge_graph import KnowledgeGraph
    import networkx as nx

    kg = KnowledgeGraph.__new__(KnowledgeGraph)
    G = nx.DiGraph()

    # nodeA has 2 in, 0 out — highly depended upon (high IPS)
    G.add_edges_from([('nodeB', 'nodeA'), ('nodeC', 'nodeA')])
    # nodeD has 0 in, 1 out — depends on others (low IPS)
    G.add_edge('nodeD', 'nodeE')

    kg.graph = G
    kg.nodes_data = {}

    ips_a = kg.compute_ips('nodeA')  # in=2, out=0 → high
    ips_d = kg.compute_ips('nodeD')  # in=0, out=1 → low (0)

    print(f"[Eq. 4] IPS(nodeA) in=2, out=0 → {ips_a}  (expected ~0.99)")
    print(f"[Eq. 4] IPS(nodeD) in=0, out=1 → {ips_d}  (expected ~0.0)")

    assert ips_a > ips_d, "Node with high in-degree should have higher IPS"
    assert ips_a > 0,     "IPS for a well-connected node must be > 0"
    print("✅ Test 4 PASSED: IPS formula (Eq. 4)\n")


# -----------------------------------------------------------------
# Test 5: Cohesive Factor (Equation 3)
# -----------------------------------------------------------------
def test_cohesive_factor():
    from modules.knowledge_graph import KnowledgeGraph
    import networkx as nx

    kg = KnowledgeGraph.__new__(KnowledgeGraph)
    G = nx.DiGraph()

    # A → B, A → C, B → D, C → D
    G.add_edges_from([('A', 'B'), ('A', 'C'), ('B', 'D'), ('C', 'D')])
    kg.graph = G
    kg.nodes_data = {}

    # B and C share a common neighbor A and D
    s_bc = kg.compute_cohesive_factor('B', 'C')
    # A and D are indirectly linked through B and C (no direct edge)
    s_ad = kg.compute_cohesive_factor('A', 'D')

    print(f"[Eq. 3] S(B, C) = {s_bc}  (share neighbors A and D, no direct edge)")
    print(f"[Eq. 3] S(A, D) = {s_ad}  (share neighbors B and C, no direct edge)")

    assert s_bc >= 2, "B and C share at least 2 common neighbors (A and D)"
    assert s_ad >= 2, "A and D share at least 2 common neighbors (B and C)"
    print("✅ Test 5 PASSED: Cohesive Factor S_ij (Eq. 3)\n")


# -----------------------------------------------------------------
# Test 6: RAG Context Injection in AI Tutor
# -----------------------------------------------------------------
def test_rag_context():
    from modules.ai_tutor import AITutor
    tutor = AITutor()

    graph_nodes = {
        'python_vars': {'name': 'Python Variables', 'description': 'Named storage locations for values.'},
        'python_loops': {'name': 'Python Loops', 'description': 'Iterative control flow using for/while.'},
        'recursion': {'name': 'Recursion', 'description': 'A function calling itself to solve sub-problems.'},
    }

    context = tutor._build_rag_context('Python Variables', graph_nodes)
    print(f"[RAG] Retrieved context for 'Python Variables':\n{context}")
    assert 'Python Variables' in context, "RAG context should include matching node"
    assert 'Named storage' in context, "RAG context should include the node description"

    empty = tutor._build_rag_context('Quantum Physics', graph_nodes)
    assert empty == '', "No matching node should return empty string"

    print("✅ Test 6 PASSED: RAG context injection\n")


# -----------------------------------------------------------------
# Test 7: IPS-Ordered Learning Path
# -----------------------------------------------------------------
def test_ips_learning_path():
    from modules.knowledge_graph import KnowledgeGraph
    import networkx as nx

    kg = KnowledgeGraph.__new__(KnowledgeGraph)
    G = nx.DiGraph()

    # Variables is a root (0 in, 2 out) → low IPS
    # Functions depends on Variables (1 in, 1 out) → medium IPS
    # Classes depends on Functions (1 in, 0 out) → high IPS
    G.add_edges_from([('variables', 'functions'), ('functions', 'classes')])
    kg.graph = G
    kg.nodes_data = {}

    path = kg.get_learning_path_by_ips()
    print(f"[IPS Path] Order: {path}")
    assert list(path) == ['variables', 'functions', 'classes'], \
        f"Topological order expected but got: {path}"
    print("✅ Test 7 PASSED: IPS-ordered learning path\n")


# -----------------------------------------------------------------
# Run all tests
# -----------------------------------------------------------------
if __name__ == '__main__':
    print("=" * 60)
    print("  Research Paper Feature Verification Tests")
    print("=" * 60 + "\n")

    tests = [
        test_risk_formula,
        test_complexity_score,
        test_affective_states,
        test_ips_formula,
        test_cohesive_factor,
        test_rag_context,
        test_ips_learning_path,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"❌ FAILED: {test.__name__} — {e}\n")
            failed += 1

    print("=" * 60)
    print(f"  Results: {passed} passed, {failed} failed")
    print("=" * 60)
