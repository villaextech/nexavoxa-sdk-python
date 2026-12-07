"""Use the INSTALLED package once, offline: the packaging check run after ``pip install``.

    python -I scripts/smoke_installed.py [expected-version]

Run it with the interpreter of a fresh environment that has only the built wheel (or sdist)
installed. ``-I`` keeps this checkout off ``sys.path``, so the import is the installed copy.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

import httpx

import nexavoxa
from nexavoxa import AsyncNexaVoxa, NexaVoxa

BALANCE = {"object": "balance", "balance_cents": 1250, "currency": "usd"}


def handler(request: httpx.Request) -> httpx.Response:
    assert request.url == "https://api.example.test/v1/billing/balance", request.url
    assert request.headers["authorization"] == "Bearer nxa_test_smoke"
    assert request.headers["user-agent"] == f"nexavoxa-python/{nexavoxa.__version__}"
    return httpx.Response(200, json=BALANCE, headers={"X-Request-Id": "req_smoke"})


async def async_call() -> None:
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with AsyncNexaVoxa(
        api_key="nxa_test_smoke", base_url="https://api.example.test", http_client=http
    ) as client:
        balance = await client.billing.balance()
        assert balance.balance_cents == 1250
    await http.aclose()


def main() -> None:
    package_dir = Path(nexavoxa.__file__).resolve().parent
    assert "site-packages" in package_dir.parts, f"not the installed copy: {package_dir}"
    assert (package_dir / "py.typed").is_file(), "py.typed is missing"
    if len(sys.argv) > 1:
        assert nexavoxa.__version__ == sys.argv[1], (nexavoxa.__version__, sys.argv[1])

    http = httpx.Client(transport=httpx.MockTransport(handler))
    with NexaVoxa(
        api_key="nxa_test_smoke", base_url="https://api.example.test", http_client=http
    ) as client:
        assert client.is_sandbox
        balance = client.billing.balance()
        assert isinstance(balance, nexavoxa.models.Balance)
        assert balance.balance_cents == 1250
        assert balance.request_id == "req_smoke"
    http.close()

    asyncio.run(async_call())

    body = json.dumps({"id": "whd_1", "event": "call.ended", "data": {}}).encode()
    now = int(time.time())
    header = nexavoxa.compute_signature(body, "whsec_smoke", now)
    assert nexavoxa.verify_webhook(body, header, "whsec_smoke").event == "call.ended"

    print(f"nexavoxa {nexavoxa.__version__} from {package_dir}: ok")


if __name__ == "__main__":
    main()
