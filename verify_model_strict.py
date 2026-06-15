
import sys
import os

# Add backend to path
sys.path.append(os.path.join(os.getcwd(), 'backend'))

from backend.modules.gemini_client import GeminiClient

def test_strict_model():
    client = GeminiClient()
    
    print("\n--- Test 1: Strict Model (Expected: Passed to API) ---")
    # This should pass the local check. 404/429 from API is acceptable.
    content, error = client.generate_content("Hi", model="gemini-2.5-flash-lite")
    print(f"Result: content={content}, error={error}")
    
    if "Configuration Error" in str(error):
        print("FAILURE: Strict model was blocked locally!")
    else:
        print("SUCCESS: Strict model passed local check.")

    print("\n--- Test 2: Unauthorized Model (Expected: Blocked Locally) ---")
    content, error = client.generate_content("Hi", model="gemini-1.5-flash")
    print(f"Result: content={content}, error={error}")
    
    if "Configuration Error" in str(error):
        print("SUCCESS: Unauthorized model was blocked locally.")
    else:
        print("FAILURE: Unauthorized model was NOT blocked!")

if __name__ == "__main__":
    test_strict_model()
