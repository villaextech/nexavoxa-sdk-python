"""The library against the API's published OpenAPI document (``spec/openapi.json``).

- Every operation in the document maps to exactly one SDK method, except the ones
  listed in ``EXCLUDED`` (``POST /v1/mcp``). A new endpoint fails this test until it
  has a method.
- Every registry entry is an operation in the document, with the same idempotency rule
  (the document lists an ``Idempotency-Key`` header), paging and authentication.
- Every registry entry is a real method on both clients, and the clients have no
  API-calling method outside the registry.
- Every example answer in the document parses into the model its method returns, and every
  field in it has a name on that model.
"""

from __future__ import annotations

import inspect
import json
import keyword
import os
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from nexavoxa import AsyncNexaVoxa, NexaVoxa
from nexavoxa import models as m
from nexavoxa._base_client import AsyncAPIResource, SyncAPIResource
from nexavoxa._registry import EXCLUDED, OPERATIONS

SPEC_PATH = Path(__file__).resolve().parents[1] / "spec" / "openapi.json"
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}
# Methods on resources that do not call the API.
LOCAL_METHODS = {"webhooks.verify"}


def _spec() -> dict[str, Any]:
    if not SPEC_PATH.exists():
        # The sdist does not ship the spec. In this repository's CI it must be there.
        if os.environ.get("NEXAVOXA_SPEC_REQUIRED") == "1":
            pytest.fail(f"no OpenAPI document at {SPEC_PATH}")
        pytest.skip(f"no OpenAPI document at {SPEC_PATH}")
    return json.loads(SPEC_PATH.read_text(encoding="utf-8"))


def _spec_operations() -> dict[tuple[str, str], dict[str, Any]]:
    ops: dict[tuple[str, str], dict[str, Any]] = {}
    for path, item in _spec()["paths"].items():
        for method, op in item.items():
            if method in HTTP_METHODS:
                ops[(method.upper(), path)] = op
    return ops


def _param_names(op: dict[str, Any], where: str) -> set[str]:
    return {p["name"] for p in op.get("parameters", []) if p.get("in") == where}


def _uncovered(spec_ops: set[tuple[str, str]]) -> set[tuple[str, str]]:
    covered = {(op.method, op.path) for op in OPERATIONS.values()}
    return spec_ops - covered - set(EXCLUDED)


def test_every_spec_operation_has_exactly_one_method() -> None:
    covered = [(op.method, op.path) for op in OPERATIONS.values()]
    assert len(covered) == len(set(covered)), "two methods call the same operation"
    missing = _uncovered(set(_spec_operations()))
    assert not missing, f"operations in the API document with no SDK method: {sorted(missing)}"


def test_a_new_spec_operation_is_caught() -> None:
    spec_ops = set(_spec_operations())
    assert _uncovered(spec_ops | {("POST", "/v1/agents/{agent_id}/clone")}) == {
        ("POST", "/v1/agents/{agent_id}/clone")
    }
    assert _uncovered(spec_ops | {("GET", "/v1/mcp")}) == {("GET", "/v1/mcp")}


def test_every_method_is_a_spec_operation() -> None:
    spec_ops = set(_spec_operations())
    unknown = {(op.method, op.path) for op in OPERATIONS.values()} - spec_ops
    assert not unknown, f"SDK methods for operations not in the API document: {sorted(unknown)}"
    stale = set(EXCLUDED) - spec_ops
    assert not stale, f"excluded operations no longer in the document: {sorted(stale)}"


def test_spec_has_the_expected_shape() -> None:
    # 86 operations at the time of writing: 85 methods plus POST /v1/mcp.
    assert len(_spec_operations()) == len(OPERATIONS) + len(EXCLUDED)


@pytest.mark.parametrize("name", sorted(OPERATIONS))
def test_registry_entry_matches_spec(name: str) -> None:
    entry = OPERATIONS[name]
    op = _spec_operations()[(entry.method, entry.path)]
    headers = _param_names(op, "header")
    query = _param_names(op, "query")
    assert entry.idempotent == ("Idempotency-Key" in headers), "Idempotency-Key rule differs"
    assert entry.paged == ({"limit", "starting_after"} <= query), "paging differs"
    assert entry.auth == bool(op.get("security")), "authentication differs"
    success = next(r for status, r in op["responses"].items() if status.startswith("2"))
    streamed = "text/event-stream" in success.get("content", {})
    assert entry.stream == streamed, "event stream differs"
    # Path parameters in the template are exactly the document's.
    assert _param_names(op, "path") == {
        part[1:-1] for part in entry.path.split("/") if part.startswith("{")
    }


def _resource_methods(client: object) -> dict[str, Any]:
    """``{"agents.web_keys.create": bound method, ...}`` for every public resource method."""
    found: dict[str, Any] = {}

    def walk(obj: object, prefix: str) -> None:
        for attr, value in vars(obj).items():
            if attr.startswith("_"):
                continue
            if isinstance(value, (SyncAPIResource, AsyncAPIResource)):
                name = f"{prefix}{attr}"
                for meth_name, meth in inspect.getmembers(value, inspect.ismethod):
                    if not meth_name.startswith("_"):
                        found[f"{name}.{meth_name}"] = meth
                walk(value, f"{name}.")

    walk(client, "")
    return found


@pytest.mark.parametrize("client_cls", [NexaVoxa, AsyncNexaVoxa])
def test_client_surface_is_the_registry(client_cls: type[Any]) -> None:
    client = client_cls(api_key="nxa_test_x", base_url="https://api.test")
    methods = set(_resource_methods(client))
    assert methods - LOCAL_METHODS == set(OPERATIONS)
    assert methods >= LOCAL_METHODS


@pytest.mark.parametrize("name", sorted(OPERATIONS))
def test_methods_use_their_own_registry_entry(name: str) -> None:
    """Each method's source names its own operation (no copy-paste slips)."""
    client = NexaVoxa(api_key="nxa_test_x", base_url="https://api.test")
    source = inspect.getsource(_resource_methods(client)[name])
    assert f'"{name}"' in source


def test_spec_required_body_fields_are_required_arguments() -> None:
    """A field the API requires is a required (keyword) argument of the method."""
    spec = _spec()
    schemas = spec["components"]["schemas"]
    client = NexaVoxa(api_key="nxa_test_x", base_url="https://api.test")
    methods = _resource_methods(client)
    for entry in OPERATIONS.values():
        op = _spec_operations()[(entry.method, entry.path)]
        content = op.get("requestBody", {}).get("content", {})
        schema = (content.get("application/json") or {}).get("schema")
        if not schema:
            continue
        if "$ref" in schema:
            schema = schemas[schema["$ref"].split("/")[-1]]
        signature = inspect.signature(methods[entry.name])
        for required in schema.get("required", []):
            param = signature.parameters.get(required)
            assert param is not None, f"{entry.name} has no argument {required}"
            assert param.default is inspect.Parameter.empty, f"{entry.name}({required}) optional"
        for prop in schema.get("properties", {}):
            # A field named like a Python keyword is the argument with a "_": from -> from_.
            arg = f"{prop}_" if keyword.iskeyword(prop) else prop
            assert arg in signature.parameters, f"{entry.name} can't send {prop}"


# What every list answer has around its items, also on the short lists that come whole.
LIST_ENVELOPE = {"object", "data", "has_more", "next_starting_after"}


def _unknown_fields(model: BaseModel, where: str = "") -> set[str]:
    found = {f"{where}{name}" for name in model.model_extra or {}}
    for name in type(model).model_fields:
        value = getattr(model, name)
        values = value if isinstance(value, list) else [value]
        for v in values:  # pyright: ignore[reportUnknownVariableType]
            if isinstance(v, BaseModel):
                found |= _unknown_fields(v, f"{where}{name}.")
    return found


def _returned_model(annotation: str) -> tuple[type[BaseModel], bool]:
    """The model a method returns, from its annotation; True when it is a page of them."""
    paged = annotation.startswith("SyncPage[")
    name = annotation.removeprefix("SyncPage[").removesuffix("]")
    model = getattr(m, name)
    assert isinstance(model, type), annotation
    assert issubclass(model, BaseModel), annotation
    return model, paged


def test_spec_examples_parse_into_the_models() -> None:
    """Each example answer parses into its method's model, with no field left unnamed.

    When the API adds a response field, this fails until the model names it.
    """
    client = NexaVoxa(api_key="nxa_test_x", base_url="https://api.test")
    methods = _resource_methods(client)
    checked = 0
    for entry in OPERATIONS.values():
        annotation = inspect.signature(methods[entry.name]).return_annotation
        if annotation == "None" or entry.stream:
            continue
        model, paged = _returned_model(annotation)
        op = _spec_operations()[(entry.method, entry.path)]
        for status, response in op["responses"].items():
            example = response.get("content", {}).get("application/json", {}).get("example")
            if not status.startswith("2") or example is None:
                continue
            checked += 1
            if paged:
                assert set(example) <= LIST_ENVELOPE, (entry.name, status)
                items = [model.model_validate(item) for item in example["data"]]
                unknown = set().union(*(_unknown_fields(item) for item in items))
            else:
                unknown = _unknown_fields(model.model_validate(example))
                if issubclass(model, m.ListObject):
                    unknown -= LIST_ENVELOPE
            assert not unknown, f"{entry.name} {status}: {model.__name__} lacks {sorted(unknown)}"
    # 71 at the time of writing: a few answers in the document have a schema and no example.
    assert checked > 60
