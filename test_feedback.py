
import requests
import json

url = "http://localhost:5000/api/feedback"
data = {"topic": "AI", "emotion": "exhausted"}

try:
    res = requests.post(url, json=data)
    print(f"Status: {res.status_code}")
    print(json.dumps(res.json(), indent=2))
except Exception as e:
    print(f"Error: {e}")
