# Changelog

This library follows [semantic versioning](https://semver.org). While the major version is 0, a
minor release can change the library's interface. A patch release never does.

## Unreleased

- `repr()` of a client shows only the key's prefix (`nxa_test_****` or `nxa_****`), as the Node.js
  library does. It showed the first 9 characters, which for a live key included 5 secret ones.
- `base_url` refuses an address with a user name or password in it (`https://user:pass@host`). The
  API key is the only credential, and the error does not repeat the address.

## 0.1.0 (2026-12-07)

The first release.

- `NexaVoxa` and `AsyncNexaVoxa` clients, with every operation of the public API (56) except
  `POST /v1/mcp`. The resources are agents (with web-call keys), calls, campaigns, phone
  numbers, knowledge bases (with documents), webhooks and billing.
- Configuration from arguments or the `NEXAVOXA_API_KEY` and `NEXAVOXA_BASE_URL` environment
  variables, with a 60-second timeout (`None` for none), two retries, custom headers and an
  optional own `httpx` client. `base_url` must be `https://` (`http://` only for localhost).
  `is_sandbox` tells a sandbox key (`nxa_test_...`) from a live one.
- Typed Pydantic v2 response models that keep fields this version does not know.
- Lists that page themselves (`for` and `async for`), with page-at-a-time access.
- An automatic `Idempotency-Key` (UUID4) on every operation that accepts one, the same on
  every retry. A blank or non-ASCII key of your own is refused before sending.
- Retries only where they are safe, with exponential backoff, jitter and `Retry-After`. Reads
  and deletes: failed connections, timeouts, 408, 429 and 5xx. Writes: 429, 503,
  `idempotency_in_progress`, requests that never reached the API, and timeouts when the key
  lets the API replay its answer (bodies up to 1 MiB). A 5xx on a write is raised, not
  retried. A `Retry-After` over 60 seconds raises at once.
- One exception class per error status, with the API's `code`, `message`, `errors` and
  `request_id`. `APIResponseValidationError` for a success body this version can't read.
- Knowledge-base uploads from a path, bytes, a file object or a tuple.
- Webhook signature verification: `webhooks.verify`, `verify_webhook` and `compute_signature`.
  Any malformed signature header, or a `tolerance` that is not a finite number of seconds, 0 or
  more, raises `WebhookVerificationError`.
- Ids that are empty, whitespace only, `.` or `..` are refused before a URL is built.
