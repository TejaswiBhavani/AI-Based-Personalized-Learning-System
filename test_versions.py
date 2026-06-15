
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
    ("v1beta", "gemini-2.5-flash-lite-preview-02-05"),
    ("v1alpha", "gemini-2.5-flash-lite-preview-02-05"),
    ("v1beta", "gemini-2.0-flash-lite-preview-02-05")
]

print(f"Key: ...{api_key[-5:]}")

for ver, m in models:
    url = f"https://generativelanguage.googleapis.com/{ver}/models/{m}:generateContent?key={api_key}"
    print(f"\nTesting {m} ({ver})...")
    try:
        r = requests.post(url, json={"contents":[{"parts":[{"text":"Hi"}]}]})
        print(f"Status: {r.status_code}")
        if r.status_code == 200:
            print("Success")
        else:
            print(f"Error: {r.status_code} - {r.text[:100]}...")
    except Exception as e:
        print(f"Exception: {e}")
