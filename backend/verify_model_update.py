
from modules.gemini_client import gemini_client
import os

print(f"Base URL: {gemini_client.base_url}")
# We can't easily check the default arg of a method without inspecting signature, 
# but we can check if the generate_content uses it.
import inspect
sig = inspect.signature(gemini_client.generate_content)
print(f"Default Model: {sig.parameters['model'].default}")

if "gemini-2.5-flash-lite" in gemini_client.base_url and "gemini-2.5-flash-lite" in sig.parameters['model'].default:
    print("SUCCESS: Model updated to Gemini 2.5 Flash Lite")
else:
    print("FAILURE: Model not updated")
