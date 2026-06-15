
import requests
import os
import json

# Load Key
api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    # Manual fallback
    try:
        with open("backend/.env", "r") as f:
            for line in f:
                if line.startswith("GEMINI_API_KEY="):
                    api_key = line.split("=", 1)[1].strip()
                    break
    except:
        pass

if not api_key:
    print("No API Key found")
    exit(1)

models_to_test = [
    "gemini-1.5-flash",
    "gemini-2.5-flash-lite-preview-02-05",
    "gemini-2.0-flash-lite-preview-02-05"
]

print(f"Testing with Key: ...{api_key[-5:]}")

for model in models_to_test:
    print(f"\n--- Testing {model} ---")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    data = {
        "contents": [{"parts": [{"text": "Hello, simply reply with 'OK'."}]}]
    }
    
    try:
        response = requests.post(url, json=data)
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            print("Success!")
            print(response.json()['candidates'][0]['content']['parts'][0]['text'])
        else:
            print(f"Error: {response.text}")
    except Exception as e:
        print(f"Exception: {e}")
