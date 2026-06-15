
import json
import logging
import os
from .gemini_client import gemini_client

logger = logging.getLogger(__name__)

class GraphAgent:
    def __init__(self):
        pass

    def generate_graph(self, domain):
        """
        Generates a knowledge graph for a specific domain.
        Returns a dictionary with 'nodes' and 'edges'.
        """
        logger.info(f"Generating knowledge graph for domain: {domain}")
        
        prompt = f"""
        You are an expert curriculum designer. Create a comprehensive concept map (knowledge graph) for the domain: "{domain}".
        
        Strictly use the model 'gemini-2.5-flash-lite' capabilities.
        
        Output Requirements:
        1. Return ONLY valid JSON.
        2. The JSON must have two keys: "nodes" and "edges".
        3. "nodes": A list of objects, each with:
           - "id": string (unique identifier)
           - "name": string (concept name)
           - "description": string (brief definition)
           - "level": string (one of: "beginner", "intermediate", "advanced")
        4. "edges": A list of objects, each with:
           - "source": string (id of source node)
           - "target": string (id of target node)
           - "relation": string (e.g., "prerequisite", "part_of")
        
        Generate at least 15-20 nodes. Assign appropriate levels.
        
        Example JSON:
        {{
            "nodes": [
                {{"id": "c1", "name": "Variables", "description": "...", "level": "beginner"}},
                ...
            ],
            "edges": [
                {{"source": "c1", "target": "c2", "relation": "prerequisite"}}
            ]
        }}
        """
        
        text, error = gemini_client.generate_content(prompt, model="gemini-2.5-flash-lite")
        
        if error:
            logger.error(f"Graph generation failed: {error}")
            return None, error
            
        if not text:
            return None, "No content generated."

        try:
            # Clean possible markdown
            cleaned_text = text.replace("```json", "").replace("```", "").strip()
            graph_data = json.loads(cleaned_text)
            
            # Basic validation
            if 'nodes' not in graph_data or 'edges' not in graph_data:
                return None, "Invalid graph format returned by AI."
                
            return graph_data, None
        except json.JSONDecodeError as e:
            logger.error(f"JSON Parse Error: {e}. Content: {text}")
            return None, "Failed to parse graph data."
        except Exception as e:
            logger.error(f"Unexpected Error: {e}")
            return None, str(e)

graph_agent = GraphAgent()
