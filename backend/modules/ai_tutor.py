import json
from .gemini_client import gemini_client

class AITutor:
    def __init__(self, api_key=None):
        # API Key is now handled by GeminiClient, but we keep the signature for compatibility
        pass

    def _build_rag_context(self, topic, graph_nodes=None):
        """
        Lightweight RAG (Retrieval-Augmented Generation):
        Retrieves relevant Knowledge Graph node descriptions matching the topic
        and builds a context string to inject into the LLM prompt.

        This grounds the AI Tutor in the curriculum's defined learning objects
        without needing a vector database.

        Args:
            topic (str): The topic being taught.
            graph_nodes (dict): Optional dict of {node_id: node_data} from KnowledgeGraph.

        Returns:
            str: A formatted retrieved context block, or empty string if unavailable.
        """
        if not graph_nodes:
            return ""

        topic_lower = topic.lower()
        relevant = []

        for node_id, node_data in graph_nodes.items():
            name = str(node_data.get('name', node_id)).lower()
            description = str(node_data.get('description', ''))
            if topic_lower in name or any(word in name for word in topic_lower.split()):
                if description:
                    relevant.append(f"- {node_data.get('name', node_id)}: {description}")

        if not relevant:
            return ""

        context_block = (
            "\n\n## Retrieved Curriculum Context (RAG)\n"
            "The following definitions come from the course knowledge graph — "
            "align your explanation with these:\n"
            + "\n".join(relevant[:5])  # Limit to 5 most relevant to avoid token overflow
        )
        return context_block

    def generate_content(self, topic, level=1):
        # --- FALLBACK CONTENT REPOSITORY ---
        FALLBACK_DATA = {
            "data": {
                "content": """
# Data: The Fuel of Artificial Intelligence

**1. Introduction**
Data is simply information recorded in a format that computers can read and process. Think of it like the raw ingredients for a recipe. Without data (ingredients), an AI model (the chef) cannot cook up any results.

**2. Core Concepts**
*   **Structured Data**: Highly organized information, like an Excel spreadsheet with rows and columns (e.g., Names, Ages, Dates).
*   **Unstructured Data**: Messy information that doesn't fit in a box, like emails, videos, tweets, or images. AI is special because it can understand this "messy" data!
*   **Big Data**: When we have so much information that normal computers crash trying to open it, we call it Big Data.

**3. Real World Analogy**
Imagine you are learning to spy a bird.
*   **Data**: The photos of birds you study.
*   **Training**: Looking at those photos.
*   **Model**: Your brain's ability to recognize a bird later.
If you only look at photos of pigeons (Bad Data), you won't recognize an eagle!

**4. Key Takeaways**
*   Data is the foundation of all modern AI.
*   "Garbage In, Garbage Out": If you feed an AI bad data, it will give you bad answers.
                """,
                "quiz": [
                    {"id": 1, "question": "What is 'Structured Data'?", "options": ["Messy video files", "Organized likes tables/sheets", "Random noise", "Only numbers"], "correct_answer": "Organized likes tables/sheets"},
                    {"id": 2, "question": "Which is an example of Unstructured Data?", "options": ["An Excel file", "A SQL database", "An email or video", "A phone book"], "correct_answer": "An email or video"},
                    {"id": 3, "question": "What does 'Garbage In, Garbage Out' mean?", "options": ["AI cleans trash", "Bad input leads to bad output", "AI recycles data", "Data is always perfect"], "correct_answer": "Bad input leads to bad output"},
                    {"id": 4, "question": "What is the 'Fuel' of AI?", "options": ["Electricity", "Code", "Data", "Robots"], "correct_answer": "Data"},
                    {"id": 5, "question": "Big Data refers to...", "options": ["Large fonts", "Massive datasets hard to process", "Important numbers", "Long videos"], "correct_answer": "Massive datasets hard to process"}
                ]
            }
        }
        
    def generate_content(self, topic, level=1, learning_style="visual", complexity_score=None, graph_nodes=None):
        """
        Generates pedagogical content for a topic.

        Args:
            topic (str): The subject to teach.
            level (int): Legacy integer level (1=beginner, 2=intermediate, 3=advanced).
            learning_style (str): 'visual', 'socratic', 'kinesthetic', or 'analogy-based'.
            complexity_score (float): Optional C(u) score from Eq. 1. When provided,
                                      overrides the integer `level` for finer-grained
                                      depth control.
            graph_nodes (dict): Optional knowledge graph nodes for RAG context.
        """

        # Style-specific instructions
        style_instruction = ""
        if learning_style.lower() == "socratic":
            style_instruction = "Verify the user understands by asking 1-2 guiding questions within the content. Do not just lecture; encourage thought."
        elif learning_style.lower() == "kinesthetic":
            style_instruction = "Include a 'Try It Yourself' section with a concrete, hands-on mental or physical exercise related to the topic."
        elif learning_style.lower() == "analogy-based":
            style_instruction = "Use vivid, real-world analogies for every abstract concept. Relate complex ideas to everyday objects."
        else: # Visual (Default)
            style_instruction = "Focus on descriptive language that helps visualize the concept. Suggest mental diagrams."

        # —— Complexity Guidance via C(u) score (Eq. 1) ——
        if complexity_score is not None:
            # C(u) ranges roughly 2–9. Map to human-readable depth instruction.
            if complexity_score < 3.5:
                level_context = (
                    f"[C(u)={complexity_score}] Very simple language, basic vocabulary. "
                    "Avoid all jargon. Explain as if to a young learner (age 8-12)."
                )
            elif complexity_score < 5.5:
                level_context = (
                    f"[C(u)={complexity_score}] Moderate depth. Use clear explanations "
                    "with some technical terms, defined inline. Aimed at a teen learner."
                )
            elif complexity_score < 7.0:
                level_context = (
                    f"[C(u)={complexity_score}] Intermediate-advanced. Include reasoning, "
                    "trade-offs, and application examples. Assumes foundational knowledge."
                )
            else:
                level_context = (
                    f"[C(u)={complexity_score}] Advanced synthesis. High abstraction, "
                    "complex scenarios, critical comparison of approaches."
                )
        else:
            # Fallback to legacy integer level
            level_context = "Simplify concepts, focus on basics and clear explanations."
            if level > 1:
                level_context = "Go deeper into reasoning and application, assumes basic knowledge."
            if level > 2:
                level_context = "Advanced analysis, complex scenarios, and high-level synthesis."

        # —— RAG: Retrieve relevant curriculum context ——
        rag_context = self._build_rag_context(topic, graph_nodes)

        prompt = f"""
        You are an expert AI Tutor. Rewrite and restructure content on the topic: "{topic}" into a clear, consistent, and well-organized lesson.
        {rag_context}

        STRICT Structure Guidelines:
        1. **Introduction**: Start with a brief, level-appropriate introduction. Clearly state the goal or focus.
        2. **Core Concepts**: Explain 3-5 key concepts. Use clear subheadings (###) for each. Present ideas from simple to complex.
        3. **Real-World Examples**: Provide concrete scenarios or applications.
        4. **Activity**: A short thought experiment or active learning exercise.
        5. **Key Takeaways**: A bulleted summary of what was learned.

        Complexity Level Context: {level_context}
        Learning Style: {learning_style}
        Style Instruction: {style_instruction}

        Formatting Rules:
        - Use Markdown with clear headings and bold terms.
        - Keep paragraphs short and readable.
        - Use bullet points where applicable.
        - Separate explanations, examples, and activities clearly.
        - Do NOT add new random concepts; stick to the topic.
        - Do NOT include placeholder text.

        Length: Approx 500-800 words.
        Tone: Encouraging, clear, and educational.
        """

        text, error = gemini_client.generate_content(prompt)
        
        if error:
            print(f"API Error/Quota Limit ({error}).")
            return None, error
        
        if not text:
             return None, "No content generated."

        # Cleanup markdown blocks if present
        lines = text.split('\n')
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        
        return "\n".join(lines).strip(), None

    def generate_quiz(self, content):
        """
        Generates a 5-question quiz based on the provided content.
        """
        prompt = f"""
        Based on the following content, create a 5-question multiple-choice quiz.
        
        Content:
        {content}
        
        STRICT JSON FORMAT REQUIRED. Do not include markdown code blocks. Just the raw JSON object.
        
        Example:
        [
            {{
                "id": 1,
                "question": "Question text here?",
                "options": ["Option A", "Option B", "Option C", "Option D"],
                "correct_answer": "Option A"
            }}
        ]
        """
        
        text, error = gemini_client.generate_content(prompt)
        
        if error or not text:
            print(f"Quiz API Error: {error}")
            return []

        try:
            # Robust JSON cleanup: Find the first [ and last ]
            start_idx = text.find('[')
            end_idx = text.rfind(']')
            
            if start_idx != -1 and end_idx != -1:
                json_str = text[start_idx:end_idx+1]
                return json.loads(json_str)
            return []
        except Exception as e:
            print(f"Error parsing quiz JSON: {e}")
            print(f"Raw Text received: {text}") # Debug log
            return []

    def evaluate_quiz(self, content, user_answers, quiz_questions):
        """
        Evaluates the user's quiz answers and provides feedback.
        """
        prompt = f"""
        You are an AI Tutor. A user just took a quiz on the following content.
        
        Content:
        {content}
        
        Quiz Questions & Correct Answers:
        {json.dumps(quiz_questions)}
        
        User's Answers:
        {json.dumps(user_answers)}
        
        Please evaluate the quiz and return a STRICT JSON object with this structure:
        {{
            "score": <int, number of correct answers>,
            "total": <int, total questions>,
            "summary": "<string, brief encouraging summary>",
            "next_steps": "<string, specific recommendation on what to review or learn next>",
            "results": [
                {{
                    "id": <int, question id>,
                    "question": "<string>",
                    "user_answer": "<string>",
                    "correct_answer": "<string>",
                    "is_correct": <boolean>,
                    "explanation": "<string, brief explanation of why the answer is correct/incorrect>"
                }}
            ]
        }}
        Do not include any markdown formatting (like ```json) in the response, just the raw JSON string.
        """
        
        text, error = gemini_client.generate_content(prompt)
        
        if error or not text:
            print(f"Evaluation API Error ({error})")
            return None

        try:
            # Robust JSON cleanup
            start_idx = text.find('{')
            end_idx = text.rfind('}')
            
            if start_idx != -1 and end_idx != -1:
                json_str = text[start_idx:end_idx+1]
                return json.loads(json_str)
            return None
        except Exception as e:
            print(f"Error parsing evaluation JSON: {e}")
            return None
