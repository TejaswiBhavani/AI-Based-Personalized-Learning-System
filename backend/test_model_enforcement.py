
from modules.gemini_client import gemini_client

print("--- Testing Model Enforcement ---")

# Test 1: Valid Model
print("\nTest 1: Valid Model (gemini-2.5-flash-lite-001)")
res, err = gemini_client.generate_content("Hello", model="gemini-2.5-flash-lite-001")
if err and "Strict Policy" in err:
    print("FAILURE: Valid model was blocked!")
else:
    print("SUCCESS: Valid model accepted (Note: Actual API call result ignored for this test)")

# Test 2: Invalid Model
print("\nTest 2: Invalid Model (gemini-pro)")
res, err = gemini_client.generate_content("Hello", model="gemini-pro")
if err and "Strict Policy" in err:
    print(f"SUCCESS: Invalid model blocked correctly. Eror: {err}")
else:
    print(f"FAILURE: Invalid model was NOT blocked! Result: {res}, Err: {err}")

# Test 3: Invalid Model (gemini-2.0-flash)
print("\nTest 3: Invalid Model (gemini-2.0-flash)")
res, err = gemini_client.generate_content("Hello", model="gemini-2.0-flash")
if err and "Strict Policy" in err:
    print(f"SUCCESS: Invalid model blocked correctly.")
else:
    print(f"FAILURE: Invalid model was NOT blocked!")
