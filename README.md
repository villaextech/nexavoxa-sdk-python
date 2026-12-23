# NexaVoxa Python library

The official Python library for the [NexaVoxa](https://nexavoxa.com) API: voice agents that make
and answer phone calls, browser calls, live call control, call campaigns, phone numbers and SIP
trunks, contacts, text messages, conversations, knowledge bases, webhooks and billing. It covers
every operation of the public REST API, with a sync and an async client (`NexaVoxa`,
`AsyncNexaVoxa`) that have the same methods:

- typed requests and responses (Pydantic v2 models; the package ships `py.typed`);
- lists that page themselves;
- a live call's events as a stream that picks up where it left off after a dropped connection;
- automatic retries with backoff, honouring `Retry-After`;
- an `Idempotency-Key` on every write, reused on each retry. A write is retried only when the
  API refused it or never received it, or when a timed-out request can be replayed safely by its
  key; a server error on a write is raised, not retried. Bodies over 1 MiB (very large campaigns
  or uploads) are not covered by the key: see [Limits](#limits);
- typed errors carrying the HTTP status, error code and request id;
- webhook signature verification;
- sandbox keys (`nxa_test_...`): calls are simulated, so nobody is phoned and no call is charged.

The MCP endpoint (`POST /v1/mcp`) is for AI assistants and is not wrapped here; see the
[MCP guide](https://nexavoxa.com/help/integrations/platforms/mcp).

Documentation: the [API reference](https://nexavoxa.com/help/api-reference) and the
[API quickstart](https://nexavoxa.com/help/integrations/platforms/api-quickstart). For Node.js,
TypeScript, Bun, Deno and edge runtimes there is
[`nexavoxa` on npm](https://www.npmjs.com/package/nexavoxa), with the same behaviour.

## Contents

- [Install](#install)
- [Quick start](#quick-start)
- [Sandbox keys](#sandbox-keys)
- [Configuration](#configuration)
- [Async client](#async-client)
- [Resources](#resources): [agents](#agents), [calls](#calls), [live calls](#live-calls),
  [campaigns](#campaigns), [phone numbers](#phone-numbers), [SIP trunks](#sip-trunks),
  [contacts](#contacts), [messages](#messages), [conversations](#conversations),
  [knowledge bases](#knowledge-bases), [webhooks](#webhooks), [billing](#billing)
- [Paging](#paging)
- [Errors](#errors)
- [Retries](#retries)
- [Idempotency](#idempotency)
- [Limits](#limits)
- [Uploads](#uploads)
- [Verifying webhooks](#verifying-webhooks)
- [Timeouts and per-request options](#timeouts-and-per-request-options)
- [Responses](#responses)
- [Operations and methods](#operations-and-methods)
- [Versioning](#versioning)

## Install

```sh
pip install nexavoxa
```

Python 3.10 or later. The library needs only `httpx` and `pydantic` (v2).

## Quick start

Make an API key in the dashboard under **Developers**. Start with a sandbox key
(`nxa_test_...`): sandbox calls are simulated, so nobody is telephoned and nothing is charged.

```sh
export NEXAVOXA_API_KEY="nxa_test_..."
```

```python
from nexavoxa import NexaVoxa

client = NexaVoxa()  # reads NEXAVOXA_API_KEY

agent = client.agents.list(limit=1).data[0]
call = client.calls.create(
    agent_id=agent.id,
    to="+14155550100",
    variables={"first_name": "Maria"},
    metadata={"crm_id": "lead_123"},
)
print(call.id, call.status)

call = client.calls.get(call.id)
for line in call.transcript or []:
    print(f"{line.role}: {line.content}")
```

## Sandbox keys

A key that starts with `nxa_test_` is a sandbox key, and `client.is_sandbox` is `True`:

- Calls and campaign runs are simulated: nobody is telephoned and nothing is charged. A sandbox
  call finishes at once with a canned transcript.
- A sandbox web call (`calls.create_web`) returns no `url` or `token`, because there is no room
  to join.
- Top-up links are placeholders.
- Knowledge-base documents are recorded but not read or indexed.

A sandbox key still reads your real data. Anything else it does, such as creating an agent or
buying a number, is real.

```python
client = NexaVoxa(api_key="nxa_test_...")
assert client.is_sandbox
```

## Configuration

```python
from nexavoxa import NexaVoxa

client = NexaVoxa(
    api_key="nxa_test_...",  # default: the NEXAVOXA_API_KEY environment variable
    base_url="https://api.nexavoxa.com",  # default: NEXAVOXA_BASE_URL, else this
    timeout=60.0,  # seconds per attempt (default 60); None for no timeout
    max_retries=2,  # retries after the first attempt (default 2)
    default_headers={"X-Partner": "acme"},  # sent with every request
)
```

| Setting | Argument | Environment variable | Default |
|---|---|---|---|
| API key | `api_key` | `NEXAVOXA_API_KEY` | none: a missing key raises `NexaVoxaError` |
| Base URL | `base_url` | `NEXAVOXA_BASE_URL` | `https://api.nexavoxa.com` |
| Timeout | `timeout` (seconds, an `httpx.Timeout`, or `None` for none) | | 60 seconds |
| Retries | `max_retries` | | 2 |
| Extra headers | `default_headers` | | none |
| HTTP client | `http_client` (`httpx.Client` / `httpx.AsyncClient`) | | one the client creates |

Every request sends `Authorization: Bearer <key>` and `User-Agent: nexavoxa-python/<version>`.

The API answers with your API key's version: the one that was current when the key was made. To
choose the version yourself, send the `X-NexaVoxa-Version` header, for example
`default_headers={"X-NexaVoxa-Version": "2026-09-01"}` (see the API's
[versions](https://nexavoxa.com/help/integrations/platforms/versions)).

The base URL must start with `https://`. Plain `http://` is accepted only for `localhost`,
`127.0.0.1` and `[::1]`, for an API running on your own machine: anywhere else it would send your
key unencrypted.

The client holds a connection pool. When you are done, call `client.close()`, or use the client
as a context manager:

```python
with NexaVoxa() as client:
    print(client.billing.balance().balance_cents)
```

You can pass your own `httpx.Client`, for example to set connection limits, a proxy, a custom
transport or client certificates. The library does not close a client you pass in.

```python
import httpx

from nexavoxa import NexaVoxa

http = httpx.Client(limits=httpx.Limits(max_connections=50, max_keepalive_connections=10))
client = NexaVoxa(http_client=http)
```

## Async client

`AsyncNexaVoxa` has the same resources and methods. Await the methods. You can await a list to
get one page, or loop over it with `async for` to get every item.

```python
import asyncio

from nexavoxa import AsyncNexaVoxa


async def main() -> None:
    async with AsyncNexaVoxa() as client:
        agent = await client.agents.get(42)
        print(agent.name)

        page = await client.calls.list(limit=50)  # one page
        print(len(page.data), page.has_more)

        async for call in client.calls.list(agent_id=agent.id):  # every call, page by page
            print(call.id, call.status)


asyncio.run(main())
```

## Resources

Each group of operations in the API reference is one attribute of the client:
`agents`, `calls`, `campaigns`, `phone_numbers`, `sip_trunks`, `contacts`, `messages`,
`conversations`, `knowledge_bases`, `webhooks` and `billing`.

Arguments you leave out are not sent. Passing `None` sends JSON `null`, which on an update
clears the field. For example, `knowledge_base_id=None` detaches the knowledge base.

### Agents

```python
# Templates, and the choices the API accepts (languages, voices, models).
templates = client.agents.templates()
options = client.agents.options()

# Create from a template, or describe the agent in words with description=.
agent = client.agents.create(
    template_id=templates.data[0].id,
    name="Front desk",
    welcome_message="Thanks for calling Riverside Dental, how can I help?",
    max_duration_secs=600,
)

agent = client.agents.get(agent.id)
agent = client.agents.update(
    agent.id,
    instructions="Book cleanings. Offer the earliest slot first.",
    conversation={"idle_hangup_secs": 30},
    knowledge_base_id=None,  # null: detach the knowledge base
)

for a in client.agents.list():  # every agent, page by page
    print(a.id, a.name)
```

Web-call keys (`pk_...`) let a web page start a call with one agent without your API key:

```python
key = client.agents.web_keys.create(
    agent.id,
    allowed_origins=["https://www.example.com"],
    name="Website",
    daily_call_limit=200,
)
print(key.public_key)  # pk_...

client.agents.web_keys.update(agent.id, key.id, enabled=False)
print([k.name for k in client.agents.web_keys.list(agent.id)])
client.agents.web_keys.delete(agent.id, key.id)

client.agents.delete(agent.id)  # last: its web-call keys go with it
```

### Calls

```python
call = client.calls.create(
    agent_id=42,
    to="+14155550100",  # E.164
    contact_name="Maria",
    variables={"appointment": "Tuesday 10:00"},
    metadata={"crm_id": "lead_123"},
)

call = client.calls.get(call.id)  # status, transcript, summary, outcome, cost...
if call.outcome:
    print(call.outcome.value)

# Filters: agent_id, direction, status, outcome, created_after, created_before, to.
for c in client.calls.list(agent_id=42, status="completed", created_after="2026-12-01T00:00:00Z"):
    print(c.id, c.duration_secs)

# Correct what a call achieved. This works once the call has ended: right after
# calls.create it is still queued or in progress.
client.calls.set_outcome(call.id, outcome="booked", detail="Cleaning, Tuesday 10:00")

# A link to the recording, good for five minutes (NotFoundError when there is none).
recording = client.calls.recording(call.id)
print(recording.url, recording.expires_at)

# Erase what was said: recording, transcript, summary. The record and its cost stay.
client.calls.erase(call.id)
```

Web calls run in a browser. Your server asks for one with your API key and gives the page the
`url` and `token`:

```python
web = client.calls.create_web(agent_id=42, contact_name="Maria")
print(web.url, web.token, web.expires_at)
```

A page that has only a web-call key (`pk_...`) uses `create_browser`. That request sends no API
key, and the API checks the page's `Origin` against the key's `allowed_origins`. You will
usually make it from JavaScript in the browser. From Python, pass the Origin yourself:

```python
web = client.calls.create_browser(
    public_key="pk_...",
    origin="https://www.example.com",
    turnstile_token="...",  # only when the key has captcha_enabled
)
```

### Live calls

While a call is on, `calls.events` follows it and five commands steer it: `say`, `mute`,
`unmute`, `transfer` and `end`. Each command returns a `CallAction`; its result also comes as a
`command.result` event.

```python
call = client.calls.create(agent_id=42, to="+14155550100")

with client.calls.events(call.id) as events:  # everything since the call began, then live
    for event in events:
        data = event.data or {}
        if event.event == "transcript" and data.get("final"):
            print(f"{data['role']}: {data['text']}")
            if data["role"] == "user" and "human" in (data["text"] or "").lower():
                client.calls.say(call.id, text="Of course, one moment.", interrupt=True)
                client.calls.transfer(call.id, to="+14155550199")
        elif event.event == "call.transfer" and data.get("status") == "failed":
            client.calls.say(call.id, text="Sorry, nobody is free. Goodbye.", end_after=True)
# The stream ends after call.ended. The transcript, cost and outcome are then on calls.get.

client.calls.mute(call.id, target="caller")  # or "agent", the default
client.calls.unmute(call.id, target="caller")
client.calls.end(call.id)  # hang up at once
```

The other events are `call.status`, `agent.state`, `tool.started`, `tool.finished`,
`mute.changed` and `call.ended`, always the last. The API can add new kinds: skip the ones you
don't know.

If the connection closes or drops before `call.ended` (the API closes a stream after an hour),
the stream connects again with `Last-Event-ID` and carries on after the last event it gave you,
so nothing is skipped or repeated. It tries up to `max_retries` times in a row without a new
event, then raises `APIConnectionError`. To carry on later, call `calls.events` again with
`last_event_id=events.last_event_id`. The client's timeout applies between events (the API sends
a keep-alive every 15 seconds).

With the sync client, `calls.events` connects at once, so a call that is not yours raises
`NotFoundError` right there, and one that is over with nothing left to send raises `ConflictError`
with the code `call_not_live`. The async client's stream connects when you start
`async for` (or `async with`) over it.

A command to a call that has ended, or whose agent is not on the line yet, raises `ConflictError`
with the code `call_not_live`. A `504` with the code `agent_timeout` means the agent did not
confirm within five seconds and may still do it: send the same command again with the same
`idempotency_key` (pass your own), and the agent does it once.

### Campaigns

A campaign calls a list of contacts with one agent.

```python
campaign = client.campaigns.create(
    name="December reminders",
    agent_id=42,
    contacts=[
        {"to": "+14155550100", "name": "Maria", "variables": {"slot": "Tue 10:00"}},
        {"to": "+14155550101", "name": "Sam"},
    ],
    max_concurrent_calls=2,
)  # a draft; pass start=True, or scheduled_at=..., to start it

client.campaigns.start(campaign.id)
client.campaigns.pause(campaign.id)
client.campaigns.resume(campaign.id)
client.campaigns.cancel(campaign.id)

campaign = client.campaigns.get(campaign.id)
print(campaign.status, campaign.progress)

for row in client.campaigns.results(campaign.id):  # one row per contact
    print(row.to, row.status, row.outcome, row.call_id)

for c in client.campaigns.list():
    print(c.id, c.name, c.status)

client.campaigns.delete(campaign.id)  # a draft, completed or cancelled campaign
```

### Phone numbers

```python
for n in client.phone_numbers.list():
    print(n.id, n.numbers, n.agent_id)

# Buy a number through your connected Twilio account and route it to an agent.
found = client.phone_numbers.search_available(country="US", area_code="415", limit=5)
bought = client.phone_numbers.purchase(phone_number=found.data[0].phone_number, agent_id=42)

# Or register a number you already have on a SIP trunk.
number = client.phone_numbers.register(phone_number="+14155550100", name="Main line")

# Route inbound calls to another agent. Pass the trunk id or the E.164 number.
client.phone_numbers.assign("+14155550100", agent_id=43)
number = client.phone_numbers.get("+14155550100")
client.phone_numbers.update("+14155550100", name="Front desk")

# Text replies: check whether texts to these numbers reach your inbox, and turn that on.
status = client.phone_numbers.reply_status(["+14155550100", "+14155550101"])
client.phone_numbers.enable_replies("+14155550100")

client.phone_numbers.unassign("+14155550100")  # stop answering it, keep the number here
client.phone_numbers.delete("+14155550100")  # remove it from NexaVoxa (not from your carrier)
```

An inbound config webhook lets your server choose, for each inbound call, which agent answers
and with what variables. Your server has 3 seconds; if it fails, the number's own agent answers.

```python
number = client.phone_numbers.update(
    "+14155550100", inbound_config_url="https://www.example.com/nexavoxa/inbound"
)
secret = number.inbound_config_secret  # shown only the first time: store it

test = client.phone_numbers.test_inbound_config("+14155550100", from_="+14155550123")
print(test.ok, test.agent_id, test.error, test.duration_ms)

number = client.phone_numbers.rotate_inbound_config_secret("+14155550100")  # a new secret
client.phone_numbers.update("+14155550100", inbound_config_url=None)  # webhook off
```

The requests to your server are signed like webhook deliveries, so `verify_webhook` checks them
(see [Verifying webhooks](#verifying-webhooks)).

### SIP trunks

Outbound trunks are the lines your agents call out on. Pass a trunk's `id` as `from_trunk_id` to
`calls.create` or `campaigns.create`; without one, calls go out on the first trunk listed.

```python
trunk = client.sip_trunks.create(
    name="Main line",
    address="example.pstn.twilio.com",  # your provider's SIP host, no sip: in front
    phone_number="+14155550100",  # the number calls come from
    auth_username="nexavoxa",
    auth_password="...",  # never returned
)

for t in client.sip_trunks.list():
    print(t.id, t.name, t.numbers, t.has_password)

client.calls.create(agent_id=42, to="+14155550123", from_trunk_id=trunk.id)
client.sip_trunks.delete(trunk.id)  # 409 conflict while a campaign calls from it
```

Nothing is dialled to check a trunk: a wrong address or password shows up as a failed call.

### Contacts

Everyone who called, texted or wrote to you, and everyone you added.

```python
contact = client.contacts.create(phone="+14155550123", name="Maria Lopez", tags=["vip"])
print(contact.id, contact.created)  # created is False when you already had them

for c in client.contacts.list(search="maria", status="active"):  # new, active, customer, lost
    print(c.id, c.display_name, c.phone, c.last_seen_at)

contact = client.contacts.get(contact.id)  # with their notes
client.contacts.update(contact.id, notes="Prefers afternoons.", email=None)  # None clears it
client.contacts.delete(contact.id)  # with their messages and notes; calls stay
```

`contacts.create` matches on the phone number first, then the email address: when you already
have the contact, nothing is written and you get it back as it is. A contact's phone number
can't be changed.

### Messages

Text messages (SMS), sent from the Twilio number you connected.

```python
import nexavoxa

try:
    message = client.messages.send(to="+14155550123", body="See you Tuesday at 3pm.")
except nexavoxa.ConflictError as e:
    if e.code != "recipient_opted_out":  # they replied STOP
        raise
else:
    print(message.id, message.status)  # queued, then sent and delivered (or failed)
    message = client.messages.get(message.id)
    if message.error:
        print(message.error.code, message.error.message)

print(client.messages.opt_out_status("+14155550123").opted_out)

for m in client.messages.list(number="+14155550123", direction="inbound"):
    print(m.created_at, m.from_, m.body)
```

Twilio charges you for each text. A retry can't text someone twice: the key makes the API answer
it from its record. If you get a 5xx or a `409 idempotency_result_unknown`, look for the text
(`messages.list(number=...)`) before you send it again (see [Retries](#retries)). `from` is a
Python keyword, so a message's sender is `message.from_`. Texts you receive are listed once
replies are on for the number (`phone_numbers.enable_replies`).

### Conversations

One thread per contact with everything between you: calls, missed calls, texts, website chat,
Facebook and Instagram messages, and your team's notes. A conversation's `id` is its contact's id.

```python
for conv in client.conversations.list():  # newest activity first
    print(conv.id, conv.contact.display_name if conv.contact else None, conv.unread_count)

conv = client.conversations.get(318, limit=20)  # the newest 20 items
items = conv.items
if items is not None:
    for item in items:
        if item.type == "message" and item.message:
            print(item.message.direction, item.message.body)
        elif item.type == "call" and item.call:
            print("call", item.call.id, item.call.duration_secs)
    if items.next_starting_after:  # the 20 before those
        older = client.conversations.get(318, limit=20, starting_after=items.next_starting_after)

client.conversations.reply(318, body="Great, see you then.")  # on their last channel
client.conversations.reply(318, body="Thanks!", channel="sms")  # sms, widget, facebook, instagram
client.conversations.mark_read(318)
```

`reply_channels` on a conversation says where you can answer, and why not. Reading a
conversation does not mark it read; `mark_read(up_to=...)` takes a time, such as the
conversation's `read_up_to`, so that what arrived since stays unread.

### Knowledge bases

```python
kb = client.knowledge_bases.create(
    name="Clinic FAQ",
    text="We open at 9 and close at 5.",
    urls=["https://www.example.com/faq"],
)

client.knowledge_bases.documents.add(
    kb.id, text="Cleanings cost $90.", title="Prices", doc_id="prices"
)
client.knowledge_bases.documents.add(kb.id, url="https://www.example.com/parking")
client.knowledge_bases.documents.upload(kb.id, "handbook.pdf")  # see Uploads

for doc in client.knowledge_bases.documents.list(kb.id):
    print(doc.id, doc.title, doc.status)

doc = client.knowledge_bases.documents.get(kb.id, "prices")
client.knowledge_bases.documents.delete(kb.id, doc.id)

client.agents.update(42, knowledge_base_id=kb.id)  # the agent answers from it

# A knowledge base an agent uses can't be deleted (ConflictError, code in_use):
# detach it first.
client.agents.update(42, knowledge_base_id=None)
client.knowledge_bases.delete(kb.id)
```

### Webhooks

```python
print([t.event for t in client.webhooks.list_event_types()])  # call.ended, call.failed, ...

endpoint = client.webhooks.create(
    url="https://www.example.com/nexavoxa/webhook",
    events=["call.ended", "call.failed"],
    description="CRM sync",
)
secret = endpoint.secret  # whsec_...: shown only now, so store it

client.webhooks.update(endpoint.id, events=["call.ended"])
test = client.webhooks.test(endpoint.id, event="call.ended")  # sends a signed sample

for d in client.webhooks.list_deliveries(endpoint.id, status="failed"):
    client.webhooks.retry_delivery(endpoint.id, d.id)

rotated = client.webhooks.rotate_secret(endpoint.id)  # the old secret stops working at once
client.webhooks.delete(endpoint.id)
```

To check a delivery's signature, see [Verifying webhooks](#verifying-webhooks).

### Billing

```python
balance = client.billing.balance()
print(balance.balance_cents, balance.currency)

usage = client.billing.usage(from_="2026-12-01", to="2026-12-07", group_by="agent")
print(usage.total_cents)
for item in usage.items or []:
    print(item.agent_name, item.calls, item.minutes, item.cents)

link = client.billing.create_top_up_link(amount_cents=5000)
print(link.url)  # send the account owner here to pay
```

`from` is a Python keyword, so the argument is called `from_`. It is sent to the API as `from`.

## Paging

List methods return a page. Looping over the page goes through every item, and the next page is
fetched only when the loop reaches it:

```python
for call in client.calls.list(agent_id=42):  # all calls, fetched as needed
    print(call.id)
```

To work a page at a time:

```python
page = client.calls.list(limit=100)
print(len(page.data), page.has_more)

while page.has_next_page():
    page = page.get_next_page()

for page in client.calls.list(limit=100).iter_pages():
    print(len(page.data))
```

The page size is `limit` (1 to 100). Pass `starting_after` to start after a known item. The
library takes the next page's cursor from the list's `next_starting_after`, which `page.next_cursor`
shows. When the API leaves that out, it takes the last item's id (for campaign results, the row's
`to`).

The conversations list is ordered by activity, so its cursor is a place in the list, not a
conversation's id: a `starting_after` of your own must be a `next_starting_after` the API gave
you. The items inside one conversation page with `conversations.get(id, starting_after=...)`:
see [Conversations](#conversations).

Don't delete items while you loop over the list they come from: the next page starts after the
last item of the page before, and once that item is gone the API refuses the cursor. Collect the
ids first, then delete:

```python
ids = [c.id for c in client.campaigns.list()]
for campaign_id in ids:
    client.campaigns.delete(campaign_id)
```

With the async client, `await` a list for its first page, or use `async for` to go through every
item. The page methods are async too: `await page.get_next_page()` and
`async for p in page.iter_pages()`.

Some lists are short and come back whole, without paging:

- `agents.templates()`
- `agents.web_keys.list()`
- `phone_numbers.list()`
- `phone_numbers.search_available()`
- `sip_trunks.list()`
- `webhooks.list()`
- `webhooks.list_event_types()`

You can loop over each of them directly.

## Errors

Every error the library raises is a `nexavoxa.NexaVoxaError`. When the API answers with an
error, the library raises an `APIError` subclass chosen by the HTTP status:

| Status | Exception |
|---|---|
| 400 | `BadRequestError` |
| 401 | `AuthenticationError` |
| 402 | `InsufficientBalanceError` |
| 403 | `PermissionDeniedError` |
| 404 | `NotFoundError` |
| 409 | `ConflictError` |
| 422 | `UnprocessableEntityError` |
| 429 | `RateLimitError` (has `retry_after`, in seconds) |
| 500 and above | `InternalServerError` |
| any other | `APIError` |

Other errors the library raises:

- `APIConnectionError`: the API could not be reached, or the connection broke before an answer.
  `APITimeoutError` is a subclass, for a request that timed out.
- `APIResponseValidationError`: the API answered with success, but the body is not what this
  version expects (not JSON, or a field of an unexpected type). It carries `status_code`,
  `request_id` and `body`. The request itself went through.
- `WebhookVerificationError`: a webhook signature that does not check out.

Every class is in `nexavoxa.errors` and can also be imported from `nexavoxa` itself.

Invalid arguments raise the standard `ValueError` or `TypeError` before anything is sent (for
example an empty id, or a blank `idempotency_key`). A file that can't be read for an upload
raises the `OSError` (such as `FileNotFoundError`) from opening it.

```python
import nexavoxa
from nexavoxa import NexaVoxa

client = NexaVoxa()
try:
    client.calls.create(agent_id=42, to="+14155550100")
except nexavoxa.InsufficientBalanceError:
    print("Top up first.")
except nexavoxa.UnprocessableEntityError as e:
    for problem in e.errors:  # one dict per field at fault, when the API names one
        print(problem.get("field"), problem.get("message"))
except nexavoxa.APIError as e:
    print(e.status_code, e.code, e.message, e.request_id)
except nexavoxa.APIConnectionError:
    print("Could not reach NexaVoxa.")
```

An `APIError` carries these fields:

- `status_code`: the HTTP status.
- `code`: the API's stable, machine-readable code, such as `not_found`, `insufficient_scope` or
  `validation_error`. Branch on `code`, not on `message`, which is meant for people and can
  change.
- `message`: what went wrong, in plain words.
- `errors`: the fields at fault, when the API names them.
- `request_id`: quote it to support.
- `body`, `response` and `headers`: the raw answer.

A `ConflictError` says what clashed in its `code`: for example `call_not_live` (a live-call
command or event stream for a call that is over), `recipient_opted_out` (a text to someone who
replied STOP), `in_use`, or `idempotency_result_unknown` (see [Retries](#retries)).

When the error answer is not the API's JSON (an HTML page from a proxy, for example), `message`
is `HTTP <status>` followed by at most 200 characters of the page's text, and `body` holds the
whole page.

## Retries

The library retries a request only when sending it again is safe.

**Reads (GET) and deletes (DELETE)** are retried after a failed connection or a timeout, and on
the answers 408, 429, 500, 502, 503 and 504. If a DELETE worked but its answer was lost on the
way back, the retry finds nothing left and raises `NotFoundError`.

**Writes (POST and PATCH)** carry an `Idempotency-Key` (see [Idempotency](#idempotency)). They
are retried only:

- when the API refused them before acting: 429, 503, or 409 with the code
  `idempotency_in_progress` (the first try with the same key is still running);
- when they never reached the API (the connection could not be made);
- after a timeout or a dropped connection, when the API can answer the repeat from its record
  under the key. That needs a body of at most 1 MiB (see [Limits](#limits)).

A 500, 502 or 504 on a write is raised, not retried: the write may have been carried out before
it failed.

A 409 with the code `idempotency_result_unknown` is never retried either. The API answers it when
the first try under the same key failed after it may have taken effect (a 500 or 502, or no
answer at all), and it gives the same answer for that key for 24 hours. You can get it from the
library's own replay after a timeout. It is a `ConflictError`, so you can tell it apart:

```python
try:
    client.messages.send(to="+14155550123", body="Your table is ready.")
except nexavoxa.ConflictError as e:
    if e.code != "idempotency_result_unknown":
        raise
    ...  # it may have been sent: look before you send it again
```

**After a 500, a 502 or a 409 `idempotency_result_unknown`, check whether the action happened**:
`calls.list(to=...)` for a call, `messages.list(number=...)` for a text, `phone_numbers.list()`
for a number, and so on. **If it did not happen, send it again with a new idempotency key**: the
old key only gets the same 409.

The commands to a live call are the exception: after a `504 agent_timeout`, send the command
again with the **same** key (see [Live calls](#live-calls)).

`calls.create_browser` cannot carry a key. It is retried only on 429 or when the request never
reached the API.

The client makes up to `max_retries` retries after the first attempt (default 2). The waits
double from 0.5 seconds up to 8 seconds, and each wait is shortened by up to a quarter at random
so that clients do not retry in step. When the API sends `Retry-After` (in seconds or as an HTTP
date), the library waits that long instead. If `Retry-After` asks for more than 60 seconds, the
library does not wait: it raises the error at once (a `RateLimitError` has `retry_after`).

```python
client = NexaVoxa(max_retries=5)  # for every request
client.calls.get("call_...", request_options={"max_retries": 0})  # for one request
```

## Idempotency

Every POST and PATCH that changes something sends an `Idempotency-Key` header. The library makes
a new UUID4 for each method call and sends that same key, and the same body bytes, on every retry
of it. When the API has already carried out a request with that key and body, it answers with
the stored result instead of doing it again.

The API stores the result of a write that succeeded or failed with a 4xx, and answers a repeat
with it (with `Idempotent-Replayed: true`). It keeps no result after a 401, 402, 403 or 429, or a
503 sent before anything was done: the same key then runs the write again, which is why the
library retries a 429 and a 503 with the same key. After a 500, a 502 or no answer, the API
cannot tell whether the write took effect, so the same key gets a 409 `idempotency_result_unknown`
for 24 hours and nothing runs (see [Retries](#retries)). The API gives a body over 1 MiB no
idempotency at all.

To make a request safe to repeat across processes or restarts (in a job queue, for example),
pass your own key. The API keeps keys for 24 hours per API key. A key must be printable ASCII
(letters, digits, `-` and `_` are safest); a blank or non-ASCII key raises `ValueError` before
anything is sent.

```python
call = client.calls.create(
    agent_id=42,
    to="+14155550100",
    idempotency_key=f"reminder-{appointment_id}",
)
```

Reusing a key with a different body (or a different `X-NexaVoxa-Version`) raises
`UnprocessableEntityError` with the code `idempotency_key_reused`. Use a new key for each new
action, and for a write you send again after checking that it did not happen.

## Limits

- **Bodies over 1 MiB are not protected by the idempotency key.** The API does not record them,
  so the library does not resend them after a timeout or a dropped connection (only when the
  connection could not be made, or on 429 or 503). This affects very large campaigns and large
  uploads.
- **Very large campaigns.** The API has no call to add contacts to an existing campaign. If a
  `campaigns.create` with a contact list over 1 MiB fails without an answer, list your campaigns
  (`campaigns.list()`) and check whether it was created before you send it again. Or split the
  contacts over several campaigns of under 1 MiB each.

## Uploads

`knowledge_bases.documents.upload` takes the file in any of these forms:

```python
from pathlib import Path

docs = client.knowledge_bases.documents

docs.upload(kb_id, "handbook.pdf")  # a path, as a str or a Path
docs.upload(kb_id, Path("faq.md"), title="FAQ", doc_id="faq")
docs.upload(kb_id, b"We open at 9.", filename="hours.txt")  # bytes need a filename

with open("prices.txt", "rb") as f:  # a file opened in binary mode
    docs.upload(kb_id, f)

docs.upload(kb_id, ("notes.md", b"# Notes", "text/markdown"))  # (filename, content[, type])
```

The API accepts PDF, plain-text and Markdown files of up to 10 MB. The library guesses the
content type from the file name; pass `content_type=` to set it yourself. It reads the file once
and sends the same bytes on every retry. When you pass your own `idempotency_key`, the multipart
boundary is derived from it, so the same upload sent again from another process is byte for
byte the same request. An upload over 1 MiB is not protected by the key (see [Limits](#limits)).

## Verifying webhooks

Each webhook delivery is a POST with an `X-NexaVoxa-Signature: t=<unix time>,v1=<hex>` header.
`v1` is the HMAC-SHA256 of `"<t>." + raw body`, keyed with the endpoint's signing secret
(`whsec_...`). Verify the **raw** request body, before you parse it:

```python
import os

import nexavoxa
from nexavoxa import NexaVoxa

client = NexaVoxa()
secret = os.environ["NEXAVOXA_WEBHOOK_SECRET"]


def handle(raw_body: bytes, headers: dict[str, str]) -> int:
    try:
        event = client.webhooks.verify(raw_body, headers, secret)
    except nexavoxa.WebhookVerificationError:
        return 400
    if event.event == "call.ended":
        print(event.data)
    return 200
```

`verify` returns the parsed event, with `id`, `event`, `api_version`, `created_at` and `data`.
It raises `WebhookVerificationError` in any of these cases:

- the header is missing or malformed: `t` must be ASCII digits, each `v1` must be 64 lowercase
  hex characters (others are ignored), and the header must be ASCII
- no `v1` signature matches (signatures are compared in constant time)
- the timestamp is more than `tolerance` seconds away from your clock (default 300)
- the body is not JSON, or not a NexaVoxa event

It also raises `WebhookVerificationError` ("tolerance must be a finite number of seconds, 0 or
more.") when `tolerance` is negative, NaN, infinite or not a number.

You can pass the header's value, or all the request headers in any letter case.

`verify` makes no request. To use it without an API key, call
`nexavoxa.verify_webhook(payload, signature_header, secret, tolerance=300)`. To test your own
handler, `nexavoxa.compute_signature(payload, secret, timestamp)` signs a sample body the way the
API does.

With FastAPI, for example:

```python
import os

from fastapi import FastAPI, HTTPException, Request

import nexavoxa

app = FastAPI()


@app.post("/nexavoxa/webhook")
async def webhook(request: Request) -> dict[str, bool]:
    try:
        event = nexavoxa.verify_webhook(
            await request.body(), dict(request.headers), os.environ["NEXAVOXA_WEBHOOK_SECRET"]
        )
    except nexavoxa.WebhookVerificationError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    print(event.event, event.id)
    return {"received": True}
```

The same delivery can arrive more than once, for example after a retry. Use `event.id` to skip
deliveries you have already handled.

## Timeouts and per-request options

The timeout covers each attempt, not the total with retries. Set it on the client, as a number
of seconds, an `httpx.Timeout`, or `None` for no timeout, or for one request with
`request_options`:

```python
import httpx

client = NexaVoxa(timeout=httpx.Timeout(30.0, connect=5.0))

client.agents.create(
    description="A receptionist for a dental clinic that books cleanings.",
    request_options={
        "timeout": 120.0,  # this request only
        "max_retries": 0,
        "extra_headers": {"X-Trace-Id": "abc"},
        "extra_query": {"debug": "1"},
        "extra_body": {"new_field": True},  # a field this version does not know yet
    },
)
```

A timeout raises `APITimeoutError` once the retries allowed for that request are used up. A
write over 1 MiB is not retried after a timeout at all.

## Responses

Responses are Pydantic models. A field that the API adds after this release is kept, so you can
read it before the library has a name for it:

```python
call = client.calls.get("call_...")
call.status  # typed fields
call.model_extra  # fields this version does not know yet
call.to_dict()  # the response as a dict, under the API's own field names
call.request_id  # the X-Request-Id of the response, for support
```

Times are ISO 8601 strings, exactly as the API sends them.

## Operations and methods

Every operation in the API reference has one method, on both clients. The exception is
`POST /v1/mcp`, for AI assistants (see the
[MCP guide](https://nexavoxa.com/help/integrations/platforms/mcp)).

| Operation | Method |
|---|---|
| `POST /v1/agents` | `agents.create` |
| `GET /v1/agents` | `agents.list` |
| `GET /v1/agents/templates` | `agents.templates` |
| `GET /v1/agents/options` | `agents.options` |
| `GET /v1/agents/{agent_id}` | `agents.get` |
| `PATCH /v1/agents/{agent_id}` | `agents.update` |
| `DELETE /v1/agents/{agent_id}` | `agents.delete` |
| `POST /v1/agents/{agent_id}/web-keys` | `agents.web_keys.create` |
| `GET /v1/agents/{agent_id}/web-keys` | `agents.web_keys.list` |
| `PATCH /v1/agents/{agent_id}/web-keys/{key_id}` | `agents.web_keys.update` |
| `DELETE /v1/agents/{agent_id}/web-keys/{key_id}` | `agents.web_keys.delete` |
| `POST /v1/calls` | `calls.create` |
| `GET /v1/calls` | `calls.list` |
| `GET /v1/calls/{call_id}` | `calls.get` |
| `DELETE /v1/calls/{call_id}` | `calls.erase` |
| `GET /v1/calls/{call_id}/recording` | `calls.recording` |
| `PATCH /v1/calls/{call_id}/outcome` | `calls.set_outcome` |
| `POST /v1/calls/web` | `calls.create_web` |
| `POST /v1/calls/web/browser` | `calls.create_browser` |
| `GET /v1/calls/{call_id}/events` | `calls.events` |
| `POST /v1/calls/{call_id}/end` | `calls.end` |
| `POST /v1/calls/{call_id}/mute` | `calls.mute` |
| `POST /v1/calls/{call_id}/unmute` | `calls.unmute` |
| `POST /v1/calls/{call_id}/say` | `calls.say` |
| `POST /v1/calls/{call_id}/transfer` | `calls.transfer` |
| `POST /v1/campaigns` | `campaigns.create` |
| `GET /v1/campaigns` | `campaigns.list` |
| `GET /v1/campaigns/{campaign_id}` | `campaigns.get` |
| `DELETE /v1/campaigns/{campaign_id}` | `campaigns.delete` |
| `POST /v1/campaigns/{campaign_id}/start` | `campaigns.start` |
| `POST /v1/campaigns/{campaign_id}/pause` | `campaigns.pause` |
| `POST /v1/campaigns/{campaign_id}/resume` | `campaigns.resume` |
| `POST /v1/campaigns/{campaign_id}/cancel` | `campaigns.cancel` |
| `GET /v1/campaigns/{campaign_id}/results` | `campaigns.results` |
| `GET /v1/phone-numbers` | `phone_numbers.list` |
| `POST /v1/phone-numbers` | `phone_numbers.register` |
| `GET /v1/phone-numbers/available` | `phone_numbers.search_available` |
| `POST /v1/phone-numbers/purchase` | `phone_numbers.purchase` |
| `POST /v1/phone-numbers/{number_id}/assign` | `phone_numbers.assign` |
| `GET /v1/phone-numbers/replies` | `phone_numbers.reply_status` |
| `POST /v1/phone-numbers/{number_id}/enable-replies` | `phone_numbers.enable_replies` |
| `GET /v1/phone-numbers/{number_id}` | `phone_numbers.get` |
| `PATCH /v1/phone-numbers/{number_id}` | `phone_numbers.update` |
| `DELETE /v1/phone-numbers/{number_id}` | `phone_numbers.delete` |
| `POST /v1/phone-numbers/{number_id}/unassign` | `phone_numbers.unassign` |
| `POST /v1/phone-numbers/{number_id}/inbound-config/rotate-secret` | `phone_numbers.rotate_inbound_config_secret` |
| `POST /v1/phone-numbers/{number_id}/inbound-config/test` | `phone_numbers.test_inbound_config` |
| `GET /v1/sip-trunks` | `sip_trunks.list` |
| `POST /v1/sip-trunks` | `sip_trunks.create` |
| `GET /v1/sip-trunks/{trunk_id}` | `sip_trunks.get` |
| `DELETE /v1/sip-trunks/{trunk_id}` | `sip_trunks.delete` |
| `GET /v1/contacts` | `contacts.list` |
| `POST /v1/contacts` | `contacts.create` |
| `GET /v1/contacts/{contact_id}` | `contacts.get` |
| `PATCH /v1/contacts/{contact_id}` | `contacts.update` |
| `DELETE /v1/contacts/{contact_id}` | `contacts.delete` |
| `GET /v1/messages` | `messages.list` |
| `POST /v1/messages` | `messages.send` |
| `GET /v1/messages/opt-out-status` | `messages.opt_out_status` |
| `GET /v1/messages/{message_id}` | `messages.get` |
| `GET /v1/conversations` | `conversations.list` |
| `GET /v1/conversations/{conversation_id}` | `conversations.get` |
| `POST /v1/conversations/{conversation_id}/read` | `conversations.mark_read` |
| `POST /v1/conversations/{conversation_id}/reply` | `conversations.reply` |
| `POST /v1/knowledge-bases` | `knowledge_bases.create` |
| `GET /v1/knowledge-bases` | `knowledge_bases.list` |
| `GET /v1/knowledge-bases/{kb_id}` | `knowledge_bases.get` |
| `DELETE /v1/knowledge-bases/{kb_id}` | `knowledge_bases.delete` |
| `GET /v1/knowledge-bases/{kb_id}/documents` | `knowledge_bases.documents.list` |
| `POST /v1/knowledge-bases/{kb_id}/documents` | `knowledge_bases.documents.add` |
| `POST /v1/knowledge-bases/{kb_id}/documents/upload` | `knowledge_bases.documents.upload` |
| `GET /v1/knowledge-bases/{kb_id}/documents/{doc_id}` | `knowledge_bases.documents.get` |
| `DELETE /v1/knowledge-bases/{kb_id}/documents/{doc_id}` | `knowledge_bases.documents.delete` |
| `POST /v1/webhook-endpoints` | `webhooks.create` |
| `GET /v1/webhook-endpoints` | `webhooks.list` |
| `GET /v1/webhook-endpoints/events` | `webhooks.list_event_types` |
| `PATCH /v1/webhook-endpoints/{endpoint_id}` | `webhooks.update` |
| `DELETE /v1/webhook-endpoints/{endpoint_id}` | `webhooks.delete` |
| `GET /v1/webhook-endpoints/{endpoint_id}/deliveries` | `webhooks.list_deliveries` |
| `POST /v1/webhook-endpoints/{endpoint_id}/deliveries/{delivery_id}/retry` | `webhooks.retry_delivery` |
| `POST /v1/webhook-endpoints/{endpoint_id}/rotate-secret` | `webhooks.rotate_secret` |
| `POST /v1/webhook-endpoints/{endpoint_id}/test` | `webhooks.test` |
| `GET /v1/billing/balance` | `billing.balance` |
| `GET /v1/billing/usage` | `billing.usage` |
| `POST /v1/billing/top-up-links` | `billing.create_top_up_link` |

`webhooks.verify` makes no request: it checks a delivery's signature on your machine.

## Versioning

This is version 0.2.0. The library follows
[semantic versioning](https://semver.org). While the major version is 0, a minor release (such
as 0.3.0) can change the library's interface, and a patch release (such as 0.2.1) never does.
Each release is listed in the changelog, `CHANGELOG.md`, next to this README.

New fields and endpoints in the API reach you without an upgrade. Unknown response fields are
kept on the models, and `request_options={"extra_body": ...}` sends fields the library does not
name yet.

## License

MIT. See the `LICENSE` file that comes with the package.
