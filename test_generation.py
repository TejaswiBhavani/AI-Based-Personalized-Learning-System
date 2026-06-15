import os
import sys
# Add backend to path
sys.path.append(os.path.join(os.getcwd(), 'backend'))
from modules.ai_tutor import AITutor
from dotenv import load_dotenv

load_dotenv('backend/.env')
api_key = os.getenv('GEMINI_API_KEY')
print(f"Key loaded: ...{api_key[-4:] if api_key else 'None'}")

tutor = AITutor(api_key)
print("Attempting to generate content...")
content = tutor.generate_content("Planetary Motion", level=1)

if content and "Error" not in content and len(content) > 100:
    print("SUCCESS: Content generated!")
    print(content[:200] + "...")
else:
    print(f"FAILURE: {content}")
