
import json
import logging
from .gemini_client import gemini_client
from .json_utils import extract_json, validate_quiz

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

        # Revised Algorithm 1 (balanced-bracket extraction) + schema validation
        quiz_data, parse_error = extract_json(text, expect="array")
        if parse_error:
            logger.error(f"JSON Parse Error: {parse_error}")
            return None, "Failed to parse quiz data."
        if not validate_quiz(quiz_data):
            logger.error("Quiz failed schema validation")
            return None, "Generated quiz did not match the expected format."
        return quiz_data, None

study_buddy_agent = StudyBuddyAgent()
