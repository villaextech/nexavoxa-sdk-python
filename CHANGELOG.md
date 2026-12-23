# Changelog

This library follows [semantic versioning](https://semver.org). While the major version is 0, a
minor release can change the library's interface. A patch release never does.

## 0.2.0 (2026-12-23)

Every operation of the live API: 85, up from 56. Nothing that worked in 0.1.0 changes.

Added:

- Live calls: `calls.events` follows a call as it happens (status, transcript, agent state,
  tools, mutes, transfers, command results) as a `SyncStream` / `AsyncStream` of `CallEvent`s
  that ends after `call.ended`. A stream that closes or drops before then connects again with
  `Last-Event-ID` (up to `max_retries` times in a row without a new event), so nothing is
  skipped or repeated; `last_event_id=` carries on from an event you already have. Commands:
  `calls.end`, `calls.mute`, `calls.unmute`, `calls.say` and `calls.transfer`, each returning a
  `CallAction`.
- Phone numbers: `phone_numbers.get`, `update` (rename, or set the inbound config webhook with
  `inbound_config_url`), `delete`, `unassign`, `rotate_inbound_config_secret` and
  `test_inbound_config`. `PhoneNumber` has the new `inbound_config_url`,
  `inbound_config_secret`, `inbound_config_last_error` and `inbound_config_last_error_at`.
- `sip_trunks`: `list`, `create`, `get` and `delete` for outbound SIP trunks.
- `contacts`: `list` (paged, with `search`, `status` and `include_visitors`), `create`, `get`,
  `update` and `delete`.
- `messages`: `send` a text, `get` one, `list` them (paged, with filters) and
  `opt_out_status` for a number. `messages.get` takes only a numeric id, so it can never
  reach `/v1/messages/opt-out-status`.
- `conversations`: `list` (paged), `get` (the conversation and a page of its `items`, with
  `starting_after` for older ones), `mark_read` and `reply`.
- The models for all of these, and `SyncStream` / `AsyncStream` exported from `nexavoxa`.

Changed:

- Lists take the next page's cursor from the API's `next_starting_after` when it sends one, and
  from the last item's id only when it does not. The conversations list pages only by
  `next_starting_after`.
- The API now answers a repeat of a keyed write whose first try failed after it may have taken
  effect (a 500 or 502, or no answer) with 409 `idempotency_result_unknown`, for 24 hours. The
  library never retries it, and it is a `ConflictError` with that `code`. The README says what to
  do: check whether the action happened, and if not, send it again with a new key.
- `repr()` of a client shows only the key's prefix (`nxa_test_****` or `nxa_****`), as the Node.js
  library does. It showed the first 9 characters, which for a live key included 5 secret ones.
- `base_url` refuses an address with a user name or password in it (`https://user:pass@host`). The
  API key is the only credential, and the error does not repeat the address.
- `spec/openapi.json` is the live API's document again.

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
