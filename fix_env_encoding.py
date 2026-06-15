
import os

env_path = os.path.join("backend", ".env")

try:
    # Read with utf-8-sig to handle BOM
    with open(env_path, "r", encoding="utf-8-sig") as f:
        content = f.read()
    
    # Write back as standard utf-8 (no BOM)
    with open(env_path, "w", encoding="utf-8") as f:
        f.write(content)
        
    print("Successfully removed BOM from .env file.")
    
except Exception as e:
    print(f"Error fixing encoding: {e}")
