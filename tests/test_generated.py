"""The async resources are generated from the sync ones and must stay in step."""

from __future__ import annotations

import inspect
import subprocess
import sys
from pathlib import Path
from typing import Any

from nexavoxa import AsyncNexaVoxa, NexaVoxa
from nexavoxa._base_client import AsyncAPIResource, SyncAPIResource

ROOT = Path(__file__).resolve().parents[1]


def test_generated_async_code_is_up_to_date() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "gen_async.py"), "--check"],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def _methods(client: object) -> dict[str, Any]:
    found: dict[str, Any] = {}

    def walk(obj: object, prefix: str) -> None:
        for attr, value in vars(obj).items():
            if isinstance(value, (SyncAPIResource, AsyncAPIResource)):
                for name, meth in inspect.getmembers(value, inspect.ismethod):
                    if not name.startswith("_"):
                        found[f"{prefix}{attr}.{name}"] = meth
                walk(value, f"{prefix}{attr}.")

    walk(client, "")
    return found


def test_both_clients_have_the_same_methods_and_arguments() -> None:
    sync = _methods(NexaVoxa(api_key="nxa_test_x"))
    async_ = _methods(AsyncNexaVoxa(api_key="nxa_test_x"))
    assert sync.keys() == async_.keys()
    for name, meth in sync.items():
        a = inspect.signature(meth)
        b = inspect.signature(async_[name])
        assert list(a.parameters) == list(b.parameters), name
        for p in a.parameters:
            assert a.parameters[p].default == b.parameters[p].default, (name, p)
            assert a.parameters[p].kind == b.parameters[p].kind, (name, p)
        # Lists and event streams are not awaited to iterate; verify does no I/O.
        lazy = any(kind in str(a.return_annotation) for kind in ("SyncPage", "SyncStream"))
        local = name.endswith(".verify")
        assert inspect.iscoroutinefunction(async_[name]) == (not lazy and not local), name
