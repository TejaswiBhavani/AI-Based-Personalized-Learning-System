import requests
import json
import time

url = "http://localhost:5000/api/tutor/content"
payload = {"topic": "Artificial Intelligence", "level": 1}
headers = {"Content-Type": "application/json"}

print(f"Sending request to {url}...")
print(f"Payload: {payload}")

start = time.time()
try:
    response = requests.post(url, json=payload, headers=headers, timeout=60)
    print(f"Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        content = data.get('content', '')
        print(f"Content Received Length: {len(content)}")
        if len(content) > 50:
            print("SUCCESS: Content generated!")
            print(f"Preview: {content[:100]}...")
        else:
            print(f"FAILURE: Content too short or empty. '{content}'")
    else:
        print(f"FAILURE: Status {response.status_code}")
        print(f"Response: {response.text}")

except Exception as e:
    print(f"EXCEPTION: {e}")

print(f"Time taken: {time.time() - start:.2f}s")
