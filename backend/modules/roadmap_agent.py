
import json
import logging
from .gemini_client import gemini_client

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

        try:
            # Clean possible markdown
            cleaned_text = text.replace("```json", "").replace("```", "").strip()
            roadmap_data = json.loads(cleaned_text)
            return roadmap_data, None
        except json.JSONDecodeError as e:
            logger.error(f"JSON Parse Error: {e}. Content: {text}")
            return None, "Failed to parse roadmap data."
        except Exception as e:
            logger.error(f"Unexpected Error: {e}")
            return None, str(e)

roadmap_agent = RoadmapAgent()
