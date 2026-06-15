
import sys
import os

# Add backend to path
sys.path.append(os.path.join(os.getcwd(), 'backend'))

from modules.knowledge_graph import KnowledgeGraph

def test_gen():
    domain = "physics"
    print(f"Testing generation for: {domain}")
    
    kg = KnowledgeGraph(domain)
    graph_json = kg.to_json()
    
    print("Nodes:", len(graph_json.get('nodes', [])))
    print("Edges:", len(graph_json.get('links', [])))
    
    if not graph_json.get('nodes'):
        print("FAIL: No nodes generated.")
    else:
        print("SUCCESS: Graph generated.")
        print(graph_json)

if __name__ == "__main__":
    test_gen()
