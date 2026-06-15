
import os
import requests
from dotenv import load_dotenv

backend_env_path = os.path.join('backend', '.env')
load_dotenv(backend_env_path)
api_key = os.getenv("GEMINI_API_KEY")

print(f"Listing models for key ending in: ...{api_key[-5:] if api_key else 'None'}")

url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"

try:
    response = requests.get(url, timeout=10)
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        models = response.json().get('models', [])
        print(f"Found {len(models)} models:")
        for m in models:
            if 'generateContent' in m.get('supportedGenerationMethods', []):
                print(f" - {m['name']} (Supports generateContent)")
            else:
                 print(f" - {m['name']}")
    else:
        print(f"Error: {response.text}")
except Exception as e:
    print(f"Exception: {e}")
