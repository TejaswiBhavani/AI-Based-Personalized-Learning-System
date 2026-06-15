
import requests
import os
import time

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    try:
        with open("backend/.env", "r") as f:
            for line in f:
                if line.startswith("GEMINI_API_KEY="):
                    api_key = line.split("=", 1)[1].strip()
                    break
    except: pass

models = [
    "gemini-2.5-flash-lite-preview-02-05",
    "gemini-2.0-flash-lite-preview-02-05",
    "gemini-1.5-flash",
    "gemini-1.5-flash-001"
]

print(f"Key ends with: {api_key[-5:]}")

for m in models:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
    try:
        r = requests.post(url, json={"contents":[{"parts":[{"text":"Hi"}]}]})
        print(f"Model: {m} -> Status: {r.status_code}")
        if r.status_code != 200:
            print(f"Error: {r.text[:100]}...")
    except Exception as e:
        print(f"Error: {e}")
    time.sleep(1)
