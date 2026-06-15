
import os
import requests
from dotenv import load_dotenv

backend_env_path = os.path.join('backend', '.env')
load_dotenv(backend_env_path)
api_key = os.getenv("GEMINI_API_KEY")

print(f"Testing with key ending in: ...{api_key[-5:] if api_key else 'None'}")

# List of potential models to try
models = [
    "gemini-1.5-flash", 
    "gemini-1.5-flash-latest",
    "gemini-pro",
    "gemini-2.0-flash-exp"
]

for m in models:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
    headers = {'Content-Type': 'application/json'}
    data = {"contents": [{"parts": [{"text": "Hi"}]}]}
    
    try:
        response = requests.post(url, headers=headers, json=data, timeout=5)
        print(f"Model: {m} -> Status: {response.status_code}")
        if response.status_code == 200:
            print("   SUCCESS! This model works.")
        else:
            print(f"   Failed: {response.text[:100]}...")
    except Exception as e:
        print(f"   Error: {e}")
