import os
from dotenv import load_dotenv

load_dotenv('backend/.env')
key = os.getenv('GEMINI_API_KEY')

if not key:
    print("ERROR: Key is Missing")
elif key.strip() != key:
    print("ERROR: Key has whitespace/newline issues")
else:
    print(f"SUCCESS: Key is valid format, length: {len(key)}")
    print(f"Key preview: {key[:4]}...{key[-4:]}")
