
import os

env_path = os.path.join("backend", ".env")

print(f"Checking {env_path}...")
if not os.path.exists(env_path):
    print("File does not exist.")
else:
    try:
        with open(env_path, "r") as f:
            content = f.read()
            print(f"File Size: {len(content)} bytes")
            print("--- Content Preview ---")
            for line in content.splitlines():
                if "API_KEY" in line:
                    parts = line.split("=")
                    if len(parts) > 1:
                        key = parts[1].strip()
                        masked = key[:5] + "..." + key[-5:] if len(key) > 10 else "***"
                        print(f"{parts[0]}={masked}")
                    else:
                        print(f"Found line with API_KEY but no '=': {line}")
                else:
                    print(f"Line: {line}")
            print("--- End Preview ---")
    except Exception as e:
        print(f"Error reading file: {e}")
