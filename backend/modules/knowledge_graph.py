import networkx as nx
import json
import os
import math

class KnowledgeGraph:
    def __init__(self, domain):
        self.domain = domain
        self.graph = nx.DiGraph()
        self.nodes_data = {}
        self.load_graph()

    def load_graph(self):
        self.graph = self.build_graph(self.load_graph_data(self.domain))
        # Populate nodes_data
        for node in self.graph.nodes(data=True):
            self.nodes_data[node[0]] = node[1]

    def load_graph_data(self, domain):
        # Determine path to mock data
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        file_path = os.path.join(base_path, 'data', 'mock_data', f'{domain.lower().replace(" ", "_")}_graph.json')
        
        if not os.path.exists(file_path):
            # Fallback for "programming" or "mathematics" short names
            if "prog" in domain.lower():
                file_path = os.path.join(base_path, 'data', 'mock_data', 'programming_graph.json')
            elif "math" in domain.lower():
                file_path = os.path.join(base_path, 'data', 'mock_data', 'mathematics_graph.json')
            elif "data" in domain.lower():
                file_path = os.path.join(base_path, 'data', 'mock_data', 'data_science_graph.json')
            else:
                # Use GraphAgent to generate dynamically
                try:
                    from .graph_agent import graph_agent
                    print(f"Generating dynamic graph for: {domain}")
                    data, error = graph_agent.generate_graph(domain)
                    if error:
                        print(f"Error generating graph: {error}")
                        return None
                    
                    # Optional: Cache the result
                    os.makedirs(os.path.dirname(file_path), exist_ok=True)
                    with open(file_path, 'w') as f:
                        json.dump(data, f, indent=4)
                        
                    return data
                except Exception as e:
                    print(f"Failed to generate dynamic graph: {e}")
                    return None

        with open(file_path, 'r') as f:
            data = json.load(f)
            # Normalize data structure
            if 'concepts' in data and 'nodes' not in data:
                data['nodes'] = data['concepts']
            return data

    def build_graph(self, data):
        G = nx.DiGraph()
        if not data: return G
        
        # Handle nodes (could be under 'nodes' or 'concepts')
        nodes_list = data.get('nodes') or data.get('concepts', [])
        for node in nodes_list:
            G.add_node(node['id'], **node)
            
        # Handle edges format (Programming Graph)
        if 'edges' in data:
            for edge in data.get('edges', []):
                G.add_edge(edge['source'], edge['target'])
                
        # Handle prerequisites format (Data Science/Math Graph)
        for node in nodes_list:
            for prereq in node.get('prerequisites', []):
                G.add_edge(prereq, node['id'])
            
        return G

    def get_topological_sort(self):
        if not nx.is_directed_acyclic_graph(self.graph):
            raise ValueError("Graph contains cycles, cannot perform topological sort.")
        return list(nx.topological_sort(self.graph))

    def compute_cohesive_factor(self, node_i, node_j):
        """
        Computes the Cohesive Factor Score S_ij between two nodes (Equation 3):

            S_ij = I_ij + C_ij

        where:
            I_ij = number of direct edges between node_i and node_j
                   (1 if an edge exists in either direction, 0 otherwise)
            C_ij = number of common neighbors shared between node_i and node_j

        Higher S_ij indicates stronger curriculum relationship between the two nodes.
        """
        G = self.graph

        if node_i not in G or node_j not in G:
            return 0

        # I_ij: direct link count (edges in either direction)
        i_ij = int(G.has_edge(node_i, node_j)) + int(G.has_edge(node_j, node_i))

        # C_ij: common neighbors (predecessors + successors)
        neighbors_i = set(G.predecessors(node_i)) | set(G.successors(node_i))
        neighbors_j = set(G.predecessors(node_j)) | set(G.successors(node_j))
        c_ij = len(neighbors_i & neighbors_j)

        return i_ij + c_ij

    def compute_ips(self, node_id, keyword_density=None, lambda_=0.01):
        """
        Computes the Independent Importance Score (IPS) for a node (Equation 4):

            IPS(LO_i) = [I_i / (I_i + O_i + λ)] × (W_k / d_k)

        where:
            I_i    = number of inbound edges (in-degree)
            O_i    = number of outbound edges (out-degree)
            λ      = lambda_ (small constant to prevent division by zero, default: 0.01)
            W_k/d_k = keyword density weight (default: 1.0 if not provided)

        Edges point from a prerequisite to the concept that needs it, so I_i
        counts the prerequisites that converge on LO_i and O_i the concepts it
        unlocks.  IPS is therefore ~0 for root/foundational LOs and approaches 1
        for integrative LOs that consolidate several prerequisites while
        unlocking little.  (An earlier comment described the opposite reading.)
        """
        G = self.graph

        if node_id not in G:
            return 0.0

        in_degree  = G.in_degree(node_id)   # I_i
        out_degree = G.out_degree(node_id)  # O_i

        # Avoid division by zero with λ
        link_ratio = in_degree / (in_degree + out_degree + lambda_)

        # Keyword density component (W_k / d_k)
        # Uses provided value or defaults to 1.0 (neutral weight)
        wk_dk = keyword_density if keyword_density is not None else 1.0

        ips = link_ratio * wk_dk
        return round(ips, 4)

    def get_learning_path_by_ips(self):
        """
        Returns a topologically-sorted list of node IDs ordered by
        descending IPS score within each topological level.

        Topological generations guarantee prerequisite order; within a
        generation, integrative (high-IPS) nodes are listed first.
        """
        G = self.graph

        if not G.nodes:
            return []

        # Fall back to topological sort if graph has cycles
        if not nx.is_directed_acyclic_graph(G):
            return list(G.nodes())

        # Compute IPS for every node
        ips_scores = {node: self.compute_ips(node) for node in G.nodes()}

        # Topological generations: rank nodes by level (0 = no prerequisites)
        try:
            generations = list(nx.topological_generations(G))
        except Exception:
            return list(nx.topological_sort(G))

        ordered_path = []
        for generation in generations:
            # Within each level, sort nodes by IPS descending
            ordered_level = sorted(generation, key=lambda n: ips_scores.get(n, 0), reverse=True)
            ordered_path.extend(ordered_level)

        return ordered_path

    def get_node_details(self, node_id):
        return self.nodes_data.get(node_id)

    def to_json(self):
        G = self.graph

        nodes = []
        for node_id, data in G.nodes(data=True):
            ips = self.compute_ips(node_id)
            node_entry = {
                "id": node_id,
                # Normalise name: prefer 'name', then 'label', then the node id itself
                "name": data.get("name") or data.get("label") or str(node_id),
                "level": data.get("level", "beginner"),
                "description": data.get("description", ""),
                "time_estimate": data.get("time_estimate", 0),
                # Algorithmic properties (Eq. 5 — IPS Score)
                "ips": ips,
                "in_degree": G.in_degree(node_id),
                "out_degree": G.out_degree(node_id),
            }
            nodes.append(node_entry)

        links = []
        for source, target in G.edges():
            links.append({
                "source": source,
                "target": target,
            })

        return {"nodes": nodes, "links": links}
