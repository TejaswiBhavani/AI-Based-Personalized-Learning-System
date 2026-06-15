import requests

try:
    response = requests.get('http://localhost:5000/api/learners/guest_user')
    if response.status_code == 200:
        print("DATABASE CHECK: SUCCESS (Guest user retrieved)")
    else:
        print(f"DATABASE CHECK: FAILURE (Status {response.status_code})")
except Exception as e:
    print(f"DATABASE CHECK: EXCEPTION ({e})")
