import requests
import json
import os

try:
    print("Sending request...")
    response = requests.post(
        'http://localhost:5000/api/tutor/content',
        json={'topic': 'Algorithm Design', 'level': 1},
        headers={'Content-Type': 'application/json'}
    )
    
    if response.status_code == 200:
        data = response.json()
        print("Successfully fetched content. Saving to algo_content.json")
        with open('algo_content.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
    else:
        print(f"Error fetching content. Status Code: {response.status_code}")
        print(response.text)

except Exception as e:
    print(f"An error occurred: {e}")

