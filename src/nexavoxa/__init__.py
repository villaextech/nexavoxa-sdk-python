"""The official Python library for the NexaVoxa API.

from nexavoxa import NexaVoxa

client = NexaVoxa()  # reads NEXAVOXA_API_KEY
for agent in client.agents.list():
    print(agent.id, agent.name)
"""

from . import models, params
from ._client import AsyncNexaVoxa, NexaVoxa
from ._constants import DEFAULT_BASE_URL, DEFAULT_MAX_RETRIES, DEFAULT_TIMEOUT
from ._types import NOT_GIVEN, FileInput, NotGiven, RequestOptions
from ._version import __version__
from ._webhook_signature import compute_signature, verify_webhook
from .errors import (
    APIConnectionError,
    APIError,
    APIResponseValidationError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    InsufficientBalanceError,
    InternalServerError,
    NexaVoxaError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
    UnprocessableEntityError,
    WebhookVerificationError,
)
from .pagination import AsyncPage, AsyncPaginator, SyncPage
from .streaming import AsyncStream, SyncStream

__all__ = [
    "DEFAULT_BASE_URL",
    "DEFAULT_MAX_RETRIES",
    "DEFAULT_TIMEOUT",
    "NOT_GIVEN",
    "APIConnectionError",
    "APIError",
    "APIResponseValidationError",
    "APITimeoutError",
    "AsyncNexaVoxa",
    "AsyncPage",
    "AsyncPaginator",
    "AsyncStream",
    "AuthenticationError",
    "BadRequestError",
    "ConflictError",
    "FileInput",
    "InsufficientBalanceError",
    "InternalServerError",
    "NexaVoxa",
    "NexaVoxaError",
    "NotFoundError",
    "NotGiven",
    "PermissionDeniedError",
    "RateLimitError",
    "RequestOptions",
    "SyncPage",
    "SyncStream",
    "UnprocessableEntityError",
    "WebhookVerificationError",
    "__version__",
    "compute_signature",
    "models",
    "params",
    "verify_webhook",
]
