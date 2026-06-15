
import sys
import os
from unittest.mock import MagicMock

# Add backend to path
sys.path.append(os.path.join(os.getcwd(), 'backend'))

# Mock GeminiClient BEFORE importing ai_tutor
from backend.modules.gemini_client import GeminiClient
original_generate = GeminiClient.generate_content
GeminiClient.generate_content = MagicMock(return_value=(None, "Simulated API Error 429"))

from backend.modules.ai_tutor import AITutor

def test_fallback_removal():
    tutor = AITutor()
    print("Testing generate_content with simulated error...")
    content, error = tutor.generate_content("Data Science")
    
    print(f"Result: content={content}, error={error}")
    
    if content is None and error == "Simulated API Error 429":
        print("SUCCESS: Error propagated, no fallback content.")
    else:
        print("FAILURE: Validation failed.")
        if content:
            print(f"Unexpected content: {content[:100]}...")

    # Test Quiz
    print("\nTesting generate_quiz with simulated error...")
    quiz = tutor.generate_quiz("some content")
    print(f"Quiz Result: {quiz}")
    if quiz == []:
        print("SUCCESS: Quiz returned empty list.")
    else:
        print("FAILURE: Quiz returned data.")

if __name__ == "__main__":
    test_fallback_removal()
