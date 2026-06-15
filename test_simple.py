
import requests
import os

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
    "gemini-1.5-flash",
    "gemini-2.5-flash-lite-preview-02-05"
]

print(f"Key: ...{api_key[-5:]}")

for m in models:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
    print(f"\nTesting {m}...")
    try:
        r = requests.post(url, json={"contents":[{"parts":[{"text":"Hi"}]}]})
        print(f"Status: {r.status_code}")
        if r.status_code == 200:
            print("Success")
        else:
            print(f"Error Body: {r.text}")
    except Exception as e:
        print(f"Exception: {e}")
