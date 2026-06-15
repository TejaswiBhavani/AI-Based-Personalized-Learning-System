from dotenv import load_dotenv
load_dotenv(dotenv_path='backend/.env')

from backend.modules.gemini_client import gemini_client
import time
import threading

# Re-initialize to pick up the env var if it wasn't there
gemini_client.initialize()

def stress_test():
    print("Starting stress test with 5 rapid requests...")
    start_time = time.time()
    
    for i in range(5):
        print(f"\n--- Request {i+1} ---")
        req_start = time.time()
        # Simple prompt to minimalize generation time
        text, error = gemini_client.generate_content(f"Say 'Hello {i}'")
        duration = time.time() - req_start
        
        if text:
            print(f"Success ({duration:.2f}s): {text.strip()}")
        else:
            print(f"Failure ({duration:.2f}s): {error}")
            
    total_time = time.time() - start_time
    print(f"\nTotal Time: {total_time:.2f}s")
    print("If Rate Limiting worked, this should be at least 16-20 seconds (4s * 4 gaps).")

if __name__ == "__main__":
    stress_test()
