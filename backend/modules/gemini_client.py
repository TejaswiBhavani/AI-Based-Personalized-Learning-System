import requests
import json
import os
import time
import logging
import threading

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class GeminiClient:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(GeminiClient, cls).__new__(cls)
            cls._instance.initialize()
        return cls._instance

    def initialize(self):
        self.api_key = os.getenv("GEMINI_API_KEY")
        self.base_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite-001:generateContent"
        self.last_request_time = 0
        self.min_interval = 4.0
        self.lock = threading.Lock() # Thread safety
        # Deduplication state
        self.last_prompt = None
        self.last_dedupe_time = 0

    def _wait_for_rate_limit(self):
        """
        Enforces the 15 RPM API rate limit using Equation 6 (time-gap smoother):

            t_wait = max(0, Δ_min − (t_now − t_last))

        where Δ_min = 4.0 seconds (self.min_interval).
        Requests are spaced at least 4 seconds apart to stay within quota.
        """
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.min_interval:
            wait_time = self.min_interval - time_since_last
            logger.info(f"Rate Limiter: Sleeping for {wait_time:.2f}s")
            time.sleep(wait_time)
        
        self.last_request_time = time.time()

    def generate_content(self, prompt, model="gemini-2.5-flash-lite"):
        """
        Generates content with robust error handling, exponential backoff, and thread safety.
        """
        # Strict enforcement of gemini-2.5-flash-lite
        # User Instruction: "Always reference the model name exactly as gemini-2.5-flash-lite"
        ALLOWED_MODELS = ["gemini-2.5-flash-lite"]
        
        # User Instruction: "Any attempt to use a different model must be treated as a configuration error"
        if model not in ALLOWED_MODELS:
            logger.error(f"BLOCKED: Attempt to use unauthorized model: {model}")
            return None, f"Configuration Error: Only {ALLOWED_MODELS[0]} is allowed. You requested: {model}"

        # Clean model name (just in case 'models/' was passed by habit, though we blocked it above if it wasn't exact)
        # Actually, strict means STRICT. If they passed "models/gemini-2.5-flash-lite", it should fail above.
        # But to be helpful yet compliant with "Do not append... or substitute", we will use the model exactly.
        final_model = model

        try:
            # Deduplication: Check if identical request was made recently
            current_time = time.time()
            with self.lock:
                # Check if same prompt was requested < 2 seconds ago
                if self.last_prompt == prompt:
                    if current_time - self.last_dedupe_time < 2.0:
                        logger.info("Duplicate request detected. Skipping.")
                        return None, "Request ignored (Duplicate)"
                
                self.last_prompt = prompt
                self.last_dedupe_time = current_time
        except Exception as e:
            logger.error(f"Deduplication Error (Non-fatal): {e}")

        # Initialize variable to avoid UnboundLocalError
        current_api_key = os.getenv("GEMINI_API_KEY")

        if not current_api_key:
            # Fallback 1: Try loading .env with override
            try:
                from dotenv import load_dotenv
                # Calculate root: .../ai-learning-system
                root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                env_path = os.path.join(root_dir, 'backend', '.env')
                
                logger.info(f"Fallback 1: Loading .env from {env_path}")
                load_dotenv(env_path, override=True)
                current_api_key = os.getenv("GEMINI_API_KEY")
            except Exception as e:
                logger.error(f"Fallback 1 Failed: {e}")

        if not current_api_key:
            # Fallback 2: BRUTAL MANUAL READ
            try:
                root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                env_path = os.path.join(root_dir, 'backend', '.env')
                logger.info(f"Fallback 2: Manually reading {env_path}")
                if os.path.exists(env_path):
                    with open(env_path, 'r') as f:
                        for line in f:
                            if line.strip().startswith("GEMINI_API_KEY="):
                                current_api_key = line.strip().split("=", 1)[1].strip()
                                os.environ["GEMINI_API_KEY"] = current_api_key # Set it for future
                                logger.info("Fallback 2: SUCCESS - Key extracted manually.")
                                break
            except Exception as e:
                logger.error(f"Fallback 2 Failed: {e}")

        if not current_api_key:
            # Fallback 3: Relative Path (Assuming CWD is root)
            try:
                rel_path = "backend/.env"
                logger.info(f"Fallback 3: Trying relative path '{rel_path}' (CWD: {os.getcwd()})")
                if os.path.exists(rel_path):
                    with open(rel_path, 'r') as f:
                        for line in f:
                            if line.strip().startswith("GEMINI_API_KEY="):
                                current_api_key = line.strip().split("=", 1)[1].strip()
                                os.environ["GEMINI_API_KEY"] = current_api_key
                                logger.info("Fallback 3: SUCCESS - Key extracted from relative path.")
                                break
            except Exception as e:
                logger.error(f"Fallback 3 Failed: {e}")

        if not current_api_key:
            logger.error(f"CRITICAL: API Key is None. Env vars: {list(os.environ.keys())}")
            return None, "Error: Gemini API Key not found."

        logger.info(f"Using API Key: ...{current_api_key[-5:] if current_api_key else 'NONE'}")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{final_model}:generateContent?key={current_api_key}"
        headers = {'Content-Type': 'application/json'}
        data = {
            "contents": [{
                "parts": [{"text": prompt}]
            }]
        }

        retries = 5
        base_delay = 1

        # We lock the entire attempt loop to ensure strict serialization of requests?
        # No, that would block valid parallel requests for too long if we retry (waiting 30s).
        # We should lock ONLY the rate limit check to space out the *start* of requests.
        # But if we don't lock the request, multiple requests can be "in flight" at once.
        # Google's limit is RPM. Parallel requests are allowed but they consume quota faster.
        # To be safe and "smooth", we should serialize the *entry* into the API call.

        for attempt in range(retries):
            # 1. Traffic Smoothing (Thread Safe)
            with self.lock:
                self._wait_for_rate_limit()

                # We release the lock during the actual network call so we don't block the app completely?
                # Actually, if we want to guarantee we don't hit "Too Many Requests" PER SECOND, we should probably serialize.
                # But rate limiter just ensures spacing.
                
                # Let's keep the lock held ONLY for the check and update of last_request_time.
                # Wait... if I release the lock, another thread updates last_request_time.
                # So the spacing is preserved.
                
                # BUT: If A waits, updates time, releases lock.
                # A starts request.
                # B acquires lock immediately? No, B sees A's update, so B waits 4s.
                # So B will sleep while A is requesting.
                # This achieves strict serialization of *start times*.
                pass 

            try:
                print(f"DEBUG: Sending API request (Attempt {attempt + 1}/{retries})")
                response = requests.post(url, headers=headers, json=data, timeout=60)
                print(f"DEBUG: Response Status: {response.status_code}")

                if response.status_code == 429 or response.status_code >= 500:
                    error_msg = response.text.lower()
                    if "quota" in error_msg:
                        logger.error(f"Quota Exceeded: {response.text}")
                        return None, "Daily API Quota Exceeded. Please try again tomorrow."
                    
                    delay = base_delay * (2 ** attempt)
                    logger.warning(f"API Error {response.status_code}. Retrying in {delay}s...")
                    time.sleep(delay)
                    continue

                response.raise_for_status()
                
                result = response.json()
                if 'candidates' in result and result['candidates']:
                    candidate = result['candidates'][0]
                    if 'content' in candidate and 'parts' in candidate['content']:
                        text = candidate['content']['parts'][0]['text']
                        return text, None
                
                return None, "Error: Empty or invalid response from Gemini."

            except requests.exceptions.RequestException as e:
                logger.error(f"Network/Request Error: {e}")
                if attempt < retries - 1:
                    delay = base_delay * (2 ** attempt)
                    time.sleep(delay)
                    continue
                return None, f"Network Error: {str(e)}"
            except Exception as e:
                logger.error(f"Unexpected Error: {e}")
                return None, f"System Error: {str(e)}"

        return None, "Server is busy (Rate Limit). Please try again in a few minutes."

# Global instance
gemini_client = GeminiClient()
