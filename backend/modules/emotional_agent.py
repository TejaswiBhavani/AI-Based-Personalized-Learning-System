import random
import json
from .gemini_client import gemini_client
from .json_utils import extract_json

class EmotionalAgent:
    def __init__(self, api_key=None):
        # API Key handled by GeminiClient
        
        self.games = [
            {"id": "reaction", "name": "Quick Reaction", "type": "reaction", "duration": 60},
            {"id": "pattern", "name": "Pattern Match", "type": "pattern", "duration": 60},
            {"id": "memory", "name": "Memory Flip", "type": "memory", "duration": 60},
            {"id": "color", "name": "Color Click", "type": "color", "duration": 60},
        ]

    def get_response(self, emotion, topic):
        """
        Determines the appropriate intervention or response based on emotion.
        Handles both:
          - Paper-aligned states (Fig. 2): frustrated, confused, bored, engaged
          - User-facing frontend labels: exhausted, tired, good, happy, enthusiastic
        Returns a dict with 'type', 'content', and 'metadata'.
        """

        # ── Paper-Aligned Affective States (Fig. 2) ─────────────────────────
        if emotion == 'frustrated':    # High errors + slow response
            game = random.choice(self.games)
            return {
                "type": "game",
                "content": f"You seem frustrated. Let's reset with a quick {game['name']} game!",
                "metadata": game
            }

        elif emotion == 'confused':    # High errors + fast response (guessing)
            prompt = f"""
            A learner is confused about "{topic}".
            Give a single, concise re-explanation in 2-3 simple sentences.
            Use a real-world analogy. Avoid jargon. Be warm and encouraging.
            """
            text, _ = gemini_client.generate_content(prompt)
            hint = text or f"Let's break '{topic}' into smaller pieces. Which part is tricky?"
            return {
                "type": "hint",
                "content": hint.strip(),
                "metadata": {"style": "simplified_reexplanation"}
            }

        elif emotion == 'bored':       # Low errors + very slow (too easy / fatigued)
            prompt = f"""
            Generate a simple, fun bonus challenge question about "{topic}".
            Format: Just the question. Keep it engaging.
            """
            text, _ = gemini_client.generate_content(prompt)
            challenge = text or f"Can you explain {topic} to a 5-year-old?"
            return {
                "type": "challenge",
                "content": challenge.strip(),
                "metadata": {"difficulty": "easy", "reason": "boredom_prevention"}
            }

        elif emotion == 'engaged':     # Low errors + fast (flow state)
            prompt = f"""
            Generate a short, exciting encouragement message for a learner in flow state studying "{topic}".
            Max 1 sentence. High energy and motivating.
            """
            text, _ = gemini_client.generate_content(prompt)
            message = text or "You're in the zone! Keep it up!"
            return {
                "type": "message",
                "content": message.strip(),
                "metadata": {"style": "high_energy_encouragement"}
            }

        # ── Original Frontend Emotion Labels (backward compatible) ──────────
        if emotion == 'exhausted': # Frustrated 😫
            game = random.choice(self.games)
            return {
                "type": "game",
                "content": f"Let's take a quick break with a {game['name']} game!",
                "metadata": game
            }

        elif emotion == 'tired': # Tired 🥱
            print(f"Generating Story for topic: {topic}")
            story_themes = [
                "a quiet magical forest", "a futuristic calm space station", 
                "a cozy ancient library", "a peaceful underwater city", 
                "a hidden garden of knowledge"
            ]
            selected_theme = random.choice(story_themes)
            
            prompt = f"""
            You are a manga story generator. Create a short, relaxing 5-page illustrated story about "{topic}".
            Theme: {selected_theme}.
            
            STRICT JSON FORMAT REQUIRED. Do not include markdown code blocks. Just the raw JSON object.
            
            Structure:
            {{
                "title": "Creative Title Here",
                "pages": [
                    {{
                        "text": "Story paragraph for page 1...",
                        "image_prompt": "Manga style illustration of [scene], fast pencil sketch, watercolor style, soft lighting"
                    }},
                    ...
                ]
            }}
            
            Requirements:
            1. Total 4-6 pages.
            2. Each "text" should be 2-3 sentences, calm and explanatory.
            3. Each "image_prompt" must be a descriptive visual prompt for an AI image generator.
            4. Relate the story events to the concept of "{topic}".
            """
            
            text, error = gemini_client.generate_content(prompt)
            
            if not text:
                print(f"Story Generation Parsing Error: {error}")
                # Fallback static story
                return {
                    "type": "story",
                    "content": "A quiet moment...",
                    "metadata": {
                        "title": "The Silent Lesson",
                        "pages": [
                            {
                                "text": f"Even in silence, the concept of {topic} can be understood. Take a deep breath.",
                                "image_prompt": "An empty zen garden, black and white manga style"
                            }
                        ]
                    }
                }

            try:
                story_data, parse_error = extract_json(text, expect="object")
                if parse_error:
                    raise ValueError(parse_error)

                return {
                    "type": "story",
                    "content": "Story Generated", # Legacy field
                    "metadata": story_data
                }
            except Exception as e:
                print(f"Story Generation Parsing Error: {e}")
                return {
                    "type": "story",
                    "content": "A quiet moment...",
                    "metadata": {
                        "title": "The Silent Lesson",
                        "pages": [
                            {
                                "text": f"Even in silence, the concept of {topic} can be understood. Take a deep breath.",
                                "image_prompt": "An empty zen garden, black and white manga style"
                            }
                        ]
                    }
                }

        elif emotion == 'good': # Good 🙂
            prompt = f"""
            Generate a short, encouraging fun fact or appreciation message about learning "{topic}".
            Tone: Friendly and supportive. Max 1 sentence.
            """
            text, _ = gemini_client.generate_content(prompt)
            message = text or "You're doing great! Keep it up."
            return {
                "type": "message",
                "content": message.strip(),
                "metadata": {"style": "supportive"}
            }

        elif emotion == 'happy': # Happy 😃
            prompt = f"""
            Generate a simple, fun bonus challenge question about "{topic}".
            Format: Just the question.
            """
            text, _ = gemini_client.generate_content(prompt)
            challenge = text or f"Can you explain {topic} to a 5-year-old?"
            return {
                "type": "challenge",
                "content": challenge.strip(),
                "metadata": {"difficulty": "easy"}
            }

        elif emotion == 'enthusiastic': # Enthusiastic 🤩
            prompt = f"""
            Generate a thought-provoking advanced concept extension or mini-challenge related to "{topic}".
            Tone: Exciting and challenging. Max 2 sentences.
            """
            text, _ = gemini_client.generate_content(prompt)
            challenge = text or f"Ready to dive deeper into {topic}?"
            return {
                "type": "challenge",
                "content": challenge.strip(),
                "metadata": {"difficulty": "hard", "reward": "Expert Badge"}
            }

        return {
            "type": "none",
            "content": "",
            "metadata": {}
        }

    def get_intervention_content(self, action, topic):
        """
        Renders an intervention chosen by the Q-learning policy (RLAgent,
        Eq. 3) into learner-facing content, reusing the generators above.
        Returns None for the "none" action (do not interrupt the learner).
        """
        if action == "none":
            return None
        if action == "hint":
            response = self.get_response('confused', topic)
        elif action == "challenge":
            response = self.get_response('bored', topic)
        elif action == "mind_game":
            response = self.get_response('frustrated', topic)
        elif action == "easier_problem":
            prompt = f"""
            A learner is struggling with "{topic}".
            Give ONE very simple worked example (max 4 short lines) that builds confidence.
            Avoid jargon.
            """
            text, _ = gemini_client.generate_content(prompt)
            response = {
                "type": "hint",
                "content": (text or f"Let's try a simpler example of {topic} first.").strip(),
                "metadata": {"style": "easier_problem"}
            }
        elif action == "visual_aid":
            prompt = f"""
            Describe a simple diagram that explains "{topic}" in 3 short bullet points
            (what to draw, how the parts connect, what it shows).
            """
            text, _ = gemini_client.generate_content(prompt)
            response = {
                "type": "hint",
                "content": (text or f"Try sketching the key parts of {topic} and how they connect.").strip(),
                "metadata": {"style": "visual_aid"}
            }
        elif action == "break":
            response = {
                "type": "message",
                "content": "You've been working hard! Take a 5-minute break and come back refreshed.",
                "metadata": {"style": "break", "duration": 300}
            }
        elif action == "video":
            response = {
                "type": "message",
                "content": f"Let's pause for a short video recap of {topic}.",
                "metadata": {"style": "video"}
            }
        else:
            return None
        response.setdefault("metadata", {})["rl_action"] = action
        return response
