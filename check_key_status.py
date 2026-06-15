
import os
from dotenv import load_dotenv

# Try loading from backend/.env
backend_env_path = os.path.join('backend', '.env')
print(f"Loading env from: {os.path.abspath(backend_env_path)}")
load_dotenv(backend_env_path)

key = os.getenv("GEMINI_API_KEY")
if key:
    print(f"Loaded Key: {key[:10]}...{key[-5:]}")
    if "AIzaSyBHeq" in key:
        print("ALERT: This is the OLD key. File was not updated!")
    elif "AIzaSyDMqd" in key:
        print("SUCCESS: This is the NEW key.")
    else:
        print("Loaded a different key.")
else:
    print("No key found.")
