from .knowledge_graph import KnowledgeGraph
from .graph_rl_planner import GraphRLPlanner, DEFAULT_WEIGHTS_PATH, estimate_mastery
import networkx as nx
import os

RECENT_ATTEMPTS = 5   # review window per concept


class StudyPlanGenerator:
    def __init__(self, learner_profile, kg_loader, lp_manager):
        self.learner = learner_profile
        self.kg_loader = kg_loader
        self.lp_manager = lp_manager

    def _path_order(self, G, completed, interaction_log, strategy):
        """
        Orders the Learning Objects of the domain graph.

        strategy="grl": Graph-RL policy (Eq. 6) learned in the simulation
                        testbed (data/grl_weights.json); falls back to IPS.
        strategy="ips": IPS-ordered topological generations (Section IV-A).
        """
        if strategy == "grl" and os.path.exists(DEFAULT_WEIGHTS_PATH):
            try:
                planner = GraphRLPlanner.load(DEFAULT_WEIGHTS_PATH)
                est = estimate_mastery(interaction_log)
                grl_order = planner.plan_order(G, completed=completed, est=est)
                # completed nodes keep their topological position for display
                done = [n for n in nx.topological_sort(G) if n in completed]
                return done + grl_order, "grl"
            except Exception as e:
                print(f"DEBUG: GRL planner unavailable ({e}); falling back to IPS order")
        try:
            return self.kg_loader.get_learning_path_by_ips(), "ips"
        except Exception:
            # Graceful fallback to standard topological sort
            return list(nx.topological_sort(G)), "topological"

    def generate_plan(self, learner_id, domain, strategy="grl"):
        """
        Generates a personalized study plan using the knowledge graph + spaced review.

        Algorithm:
        1. Load Knowledge Graph for the domain.
        2. Identify 'Completed' concepts from learner profile.
        3. Identify 'Struggling' concepts (Review Queue): completed concepts
           with >= 2 errors among their most recent attempts.
        4. Order the remaining concepts with the Graph-RL policy (or IPS).
        5. Prioritize Review concepts at the top of the list.
        """
        graph_data = self.kg_loader.load_graph_data(domain)
        if not graph_data:
            return []

        G = self.kg_loader.build_graph(graph_data)

        learner = self.lp_manager.get_learner(learner_id)
        completed = set(learner.get('completed_concepts', []))

        # 1. Identify Review Candidates (Simple Spaced Repetition)
        # Only recent attempts count, so a concept leaves the review queue once
        # the learner answers it correctly again (previously, any two historical
        # errors kept a concept in review permanently).
        review_candidates = set()
        interaction_log = learner.get('interaction_log', [])
        attempts = {}

        for log in interaction_log:
            cid = log.get('concept_id')
            if cid is None:
                continue
            attempts.setdefault(cid, []).append(bool(log.get('is_correct', True)))

        for cid, history in attempts.items():
            recent_errors = sum(1 for ok in history[-RECENT_ATTEMPTS:] if not ok)
            if cid in completed and recent_errors >= 2:
                review_candidates.add(cid)

        # 2. Path order (GRL policy, IPS fallback)
        topo_order, used_strategy = self._path_order(G, completed, interaction_log, strategy)

        plan = []

        print(f"DEBUG: Completed concepts: {completed} (path strategy: {used_strategy})")

        # Add Review Items First
        for concept_id in review_candidates:
            concept_data = next((c for c in graph_data['nodes'] if c['id'] == concept_id), None)
            if concept_data:
                plan.append({
                    **concept_data,
                    "status": "review", # New status for frontend
                    "reason": "High error rate detected recently"
                })

        # Add New Content
        for concept_id in topo_order:
            if concept_id in review_candidates:
                continue # Already added as review

            concept_data = next((c for c in graph_data['nodes'] if c['id'] == concept_id), None)
            if not concept_data: continue

            # Check prerequisites
            prereqs = set(G.predecessors(concept_id))

            if concept_id in completed:
                status = "completed"
            elif prereqs.issubset(completed):
                status = "unlocked"
            else:
                status = "locked"

            plan.append({
                **concept_data,
                "status": status,
                "path_strategy": used_strategy
            })

        return plan
