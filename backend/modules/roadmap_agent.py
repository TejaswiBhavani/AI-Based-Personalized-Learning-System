
import json
import logging
from .gemini_client import gemini_client
from .json_utils import extract_json

logger = logging.getLogger(__name__)

class RoadmapAgent:
    def __init__(self):
        pass

    def generate_roadmap(self, goal):
        """
        Generates a 5-step learning roadmap for a specific goal.
        Returns a list of steps in JSON format.
        """
        logger.info(f"Generating roadmap for goal: {goal}")
        
        prompt = f"""
        You are an expert curriculum designer. Create a structured 5-step learning roadmap for the goal: "{goal}".
        
        Strictly use the model 'gemini-2.5-flash-lite' capabilities (implied by client usage).
        
        Output Requirements:
        1. Return ONLY valid JSON. No markdown formatting.
        2. The JSON must be a list of objects.
        3. Each object must have:
           - "step": integer (1-5)
           - "topic": string (concise title)
           - "description": string (1 sentence explanation)
           - "estimated_time": string (e.g., "2 hours")
        
        Example JSON:
        [
            {{"step": 1, "topic": "Python Basics", "description": "Learn syntax and variables.", "estimated_time": "1 hour"}},
            ...
        ]
        """
        
        text, error = gemini_client.generate_content(prompt, model="gemini-2.5-flash-lite")
        
        if error:
            logger.error(f"Roadmap generation failed: {error}")
            return None, error
            
        if not text:
            return None, "No content generated."

        roadmap_data, parse_error = extract_json(text, expect="array")
        if parse_error:
            logger.error(f"JSON Parse Error: {parse_error}")
            return None, "Failed to parse roadmap data."
        return roadmap_data, None

roadmap_agent = RoadmapAgent()
