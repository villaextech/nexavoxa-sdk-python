from __future__ import annotations

from collections.abc import AsyncIterator, Iterator

import pytest
import respx

from nexavoxa import AsyncNexaVoxa, NexaVoxa

BASE_URL = "https://api.test"
API_KEY = "nxa_test_unit_key_0000000000000000"


class FakeClock:
    """Records every sleep instead of sleeping; jitter is switched off."""

    def __init__(self) -> None:
        self.sleeps: list[float] = []
        self.now = 1_800_000_000.0

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds

    async def async_sleep(self, seconds: float) -> None:
        self.sleep(seconds)

    def time(self) -> float:
        return self.now


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture(autouse=True)
def _no_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NEXAVOXA_API_KEY", raising=False)
    monkeypatch.delenv("NEXAVOXA_BASE_URL", raising=False)


@pytest.fixture
def mock_api() -> Iterator[respx.MockRouter]:
    with respx.mock(base_url=BASE_URL, assert_all_called=False) as router:
        yield router


def make_client(clock: FakeClock, **kwargs: object) -> NexaVoxa:
    client = NexaVoxa(api_key=API_KEY, base_url=BASE_URL, **kwargs)  # type: ignore[arg-type]
    client._sleep = clock.sleep  # pyright: ignore[reportPrivateUsage]
    client._random = lambda: 0.0  # pyright: ignore[reportPrivateUsage]
    client._now = clock.time  # pyright: ignore[reportPrivateUsage]
    return client


def make_async_client(clock: FakeClock, **kwargs: object) -> AsyncNexaVoxa:
    client = AsyncNexaVoxa(api_key=API_KEY, base_url=BASE_URL, **kwargs)  # type: ignore[arg-type]
    client._async_sleep = clock.async_sleep  # pyright: ignore[reportPrivateUsage]
    client._random = lambda: 0.0  # pyright: ignore[reportPrivateUsage]
    client._now = clock.time  # pyright: ignore[reportPrivateUsage]
    return client


@pytest.fixture
def client(clock: FakeClock) -> Iterator[NexaVoxa]:
    c = make_client(clock)
    yield c
    c.close()


@pytest.fixture
async def async_client(clock: FakeClock) -> AsyncIterator[AsyncNexaVoxa]:
    c = make_async_client(clock)
    yield c
    await c.close()
