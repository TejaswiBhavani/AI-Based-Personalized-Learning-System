
import json
import logging
from .gemini_client import gemini_client

logger = logging.getLogger(__name__)

class StudyBuddyAgent:
    def __init__(self):
        pass

    def generate_quiz_from_text(self, study_text):
        """
        Generates a 5-question quiz based on the provided study text.
        Returns a list of questions in JSON format.
        """
        logger.info("Generating quiz from text...")
        
        # Safe truncation to avoid hitting token limits purely with text dumping
        # 10k chars is a safe conservative limit for a single prompt context
        truncated_text = study_text[:10000]
        
        prompt = f"""
        You are a strict and helpful tutor. Generate a 5-question multiple-choice quiz based ONLY on the provided text below.
        
        Strictly use the model 'gemini-2.5-flash-lite' capabilities.
        
        Text Content:
        "{truncated_text}"
        
        Output Requirements:
        1. Return ONLY valid JSON.
        2. The JSON must be a list of objects.
        3. Each object must have:
           - "question": string
           - "options": list of 4 strings
           - "correct_answer": string (must match one of the options exactly)
           - "explanation": string (brief explanation of why it is correct)
        
        Example JSON:
        [
            {{"question": "...", "options": ["A", "B", "C", "D"], "correct_answer": "A", "explanation": "..."}}
        ]
        """
        
        text, error = gemini_client.generate_content(prompt, model="gemini-2.5-flash-lite")
        
        if error:
            logger.error(f"Quiz generation failed: {error}")
            return None, error
            
        if not text:
            return None, "No content generated."

        try:
            # Clean possible markdown
            cleaned_text = text.replace("```json", "").replace("```", "").strip()
            quiz_data = json.loads(cleaned_text)
            return quiz_data, None
        except json.JSONDecodeError as e:
            logger.error(f"JSON Parse Error: {e}. Content: {text}")
            return None, "Failed to parse quiz data."
        except Exception as e:
            logger.error(f"Unexpected Error: {e}")
            return None, str(e)

study_buddy_agent = StudyBuddyAgent()
