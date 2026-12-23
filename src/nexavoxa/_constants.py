from __future__ import annotations

from ._version import __version__

DEFAULT_BASE_URL = "https://api.nexavoxa.com"
DEFAULT_TIMEOUT = 60.0
DEFAULT_MAX_RETRIES = 2

API_KEY_ENV = "NEXAVOXA_API_KEY"
BASE_URL_ENV = "NEXAVOXA_BASE_URL"

SANDBOX_KEY_PREFIX = "nxa_test_"
USER_AGENT = f"nexavoxa-python/{__version__}"

IDEMPOTENCY_HEADER = "Idempotency-Key"
REQUEST_ID_HEADER = "X-Request-Id"
LAST_EVENT_ID_HEADER = "Last-Event-ID"
REPLAYED_HEADER = "Idempotent-Replayed"
SIGNATURE_HEADER = "X-NexaVoxa-Signature"

# Backoff between retries: INITIAL_RETRY_DELAY * 2**attempt, at most MAX_RETRY_DELAY,
# minus up to a quarter of jitter.
INITIAL_RETRY_DELAY = 0.5
MAX_RETRY_DELAY = 8.0
# The longest Retry-After the client waits for. The API's per-minute rate limit asks for
# at most 60 seconds. A longer Retry-After is not waited for: the error is raised at once.
MAX_RETRY_AFTER = 60.0

# The API gives a request body larger than this no idempotency at all (it is not
# fingerprinted or stored), so such a write is not replayed after a timeout.
MAX_IDEMPOTENT_BODY_BYTES = 1024 * 1024

DEFAULT_WEBHOOK_TOLERANCE = 300
