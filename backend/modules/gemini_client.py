import requests
import json
import os
import time
import logging
import threading

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
MAX_RETRY_DELAY_S = 30.0


def _parse_retry_delay(error_payload):
    """Returns the server-suggested retry delay (seconds) from a Gemini error
    payload (google.rpc.RetryInfo), or None."""
    try:
        for detail in error_payload.get("error", {}).get("details", []):
            if detail.get("@type", "").endswith("RetryInfo"):
                raw = str(detail.get("retryDelay", "")).strip().rstrip("s")
                return float(raw) if raw else None
    except (AttributeError, ValueError, TypeError):
        pass
    return None


def _quota_ids(error_payload):
    """QuotaFailure ids of a 429 payload (no secrets; used for diagnostics)."""
    ids = []
    try:
        for detail in error_payload.get("error", {}).get("details", []):
            for violation in detail.get("violations", []) or []:
                qid = violation.get("quotaId") or violation.get("quotaMetric")
                if qid:
                    ids.append(str(qid))
    except (AttributeError, TypeError):
        pass
    return ids


def _is_daily_quota(error_payload, raw_text):
    """True only when the 429 refers to a per-day quota.  Per-minute limits
    (RPM/TPM) are transient and must be retried, not surfaced as fatal."""
    try:
        for detail in error_payload.get("error", {}).get("details", []):
            for violation in detail.get("violations", []) or []:
                quota_id = str(violation.get("quotaId", "")) + str(violation.get("quotaMetric", ""))
                if "PerDay" in quota_id or "per_day" in quota_id.lower():
                    return True
    except (AttributeError, TypeError):
        pass
    text = (raw_text or "").lower()
    return "per day" in text or "perday" in text or "daily" in text


class GeminiClient:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(GeminiClient, cls).__new__(cls)
            cls._instance.initialize()
        return cls._instance

    def initialize(self):
        self.api_key = os.getenv("GEMINI_API_KEY")
        self.last_request_time = 0
        # Δ_min of Eq. 8.  4.0 s keeps a single process at <= 15 requests/min.
        self.min_interval = float(os.getenv("GEMINI_MIN_INTERVAL", "4.0"))
        self.lock = threading.Lock() # Thread safety
        # Deduplication state
        self.last_prompt = None
        self.last_dedupe_time = 0
        # Instrumentation used by the research benchmarks (backend/research)
        self.stats = {"requests": 0, "http_429": 0, "http_5xx": 0, "retries": 0,
                      "smoother_wait_s": 0.0}
        self.last_call = {}

    def _wait_for_rate_limit(self):
        """
        Enforces the 15 RPM API rate limit using Equation 6 (time-gap smoother):

            t_wait = max(0, Δ_min − (t_now − t_last))

        where Δ_min = 4.0 seconds (self.min_interval).
        Requests are spaced at least 4 seconds apart to stay within quota.
        Returns the time spent waiting (seconds).

        Note: the guarantee holds per process.  When the backend runs with
        several worker processes (e.g. gunicorn -w N), each worker has its own
        singleton, so the aggregate rate can reach N x 15 RPM.
        """
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        wait_time = 0.0

        if time_since_last < self.min_interval:
            wait_time = self.min_interval - time_since_last
            logger.info(f"Rate Limiter: Sleeping for {wait_time:.2f}s")
            time.sleep(wait_time)

        self.last_request_time = time.time()
        return wait_time

    def _resolve_api_key(self):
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
            # Fallback 2: manual read of backend/.env (absolute, then relative to CWD)
            root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            for env_path in (os.path.join(root_dir, 'backend', '.env'), "backend/.env"):
                try:
                    if os.path.exists(env_path):
                        with open(env_path, 'r') as f:
                            for line in f:
                                if line.strip().startswith("GEMINI_API_KEY="):
                                    current_api_key = line.strip().split("=", 1)[1].strip().strip('"')
                                    os.environ["GEMINI_API_KEY"] = current_api_key  # Set it for future
                                    logger.info("Fallback 2: API key loaded from .env file.")
                                    break
                except Exception as e:
                    logger.error(f"Fallback 2 Failed for {env_path}: {e}")
                if current_api_key:
                    break
        return current_api_key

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

        current_api_key = self._resolve_api_key()
        if not current_api_key:
            logger.error("CRITICAL: GEMINI_API_KEY is not configured.")
            return None, "Error: Gemini API Key not found."

        # The key travels in a header (not in the URL) so it never appears in
        # proxy/server access logs.
        url = f"{API_ROOT}/{final_model}:generateContent"
        headers = {'Content-Type': 'application/json', 'x-goog-api-key': current_api_key}
        data = {
            "contents": [{
                "parts": [{"text": prompt}]
            }]
        }

        retries = 5
        base_delay = 1
        call = {"wait_s": 0.0, "api_s": 0.0, "attempts": 0, "status": None}
        self.last_call = call

        for attempt in range(retries):
            # 1. Traffic Smoothing (Thread Safe): the lock serialises the *start*
            #    times of requests (Eq. 8); the network call runs outside it.
            with self.lock:
                waited = self._wait_for_rate_limit()
            call["wait_s"] += waited
            self.stats["smoother_wait_s"] += waited
            call["attempts"] = attempt + 1
            self.stats["requests"] += 1
            if attempt > 0:
                self.stats["retries"] += 1

            try:
                t0 = time.time()
                response = requests.post(url, headers=headers, json=data, timeout=60)
                call["api_s"] += time.time() - t0
                call["status"] = response.status_code

                if response.status_code == 429 or response.status_code >= 500:
                    try:
                        payload = response.json()
                    except ValueError:
                        payload = {}
                    if response.status_code == 429:
                        self.stats["http_429"] += 1
                        call["quota_ids"] = _quota_ids(payload)
                        if _is_daily_quota(payload, response.text):
                            logger.error("Daily quota exceeded")
                            return None, "Daily API Quota Exceeded. Please try again tomorrow."
                    else:
                        self.stats["http_5xx"] += 1

                    # Per-minute limits and server errors are transient: back off
                    # exponentially, honouring the server's RetryInfo hint.
                    delay = base_delay * (2 ** attempt)
                    hinted = _parse_retry_delay(payload)
                    if hinted:
                        delay = max(delay, hinted)
                    delay = min(delay, MAX_RETRY_DELAY_S)
                    logger.warning(f"API Error {response.status_code}. Retrying in {delay:.1f}s...")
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
                logger.error(f"Network/Request Error: {type(e).__name__}")
                if attempt < retries - 1:
                    delay = base_delay * (2 ** attempt)
                    time.sleep(delay)
                    continue
                return None, f"Network Error: {type(e).__name__}"
            except Exception as e:
                logger.error(f"Unexpected Error: {e}")
                return None, f"System Error: {str(e)}"

        return None, "Server is busy (Rate Limit). Please try again in a few minutes."

# Global instance
gemini_client = GeminiClient()
