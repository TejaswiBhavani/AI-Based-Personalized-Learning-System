
import os
import requests
import json

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    # Try reading from .env manually just in case
    try:
        with open("backend/.env", "r") as f:
            for line in f:
                if line.startswith("GEMINI_API_KEY="):
                    api_key = line.split("=", 1)[1].strip()
                    break
    except:
        pass

if not api_key:
    print("Error: API Key not found.")
    exit(1)

url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"

try:
    response = requests.get(url)
    response.raise_for_status()
    models = response.json().get('models', [])
    print(f"Found {len(models)} models. Filtering for 'flash' or 'lite':")
    for m in models:
        name = m['name']
        if "flash" in name.lower() or "lite" in name.lower():
            print(f"- {name} ({m.get('displayName', '')})")
        
except Exception as e:
    print(f"Error listing models: {e}")
