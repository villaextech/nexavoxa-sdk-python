"""Shapes of the nested objects you send.

These are ``TypedDict``\\ s: pass plain dicts, and a type checker checks the keys. Every key
is optional unless noted; leave a key out to keep its current value (on an update).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, TypedDict

__all__ = [
    "AgentAnalysisParam",
    "AgentCaptureFieldParam",
    "AgentConversationParam",
    "AgentGreetingParam",
    "AgentLlmParam",
    "AgentPrivacyParam",
    "AgentSttParam",
    "AgentTtsParam",
    "AgentVoicemailParam",
    "CallOverridesParam",
    "CampaignContactParam",
]


class AgentGreetingParam(TypedDict, total=False):
    mode: str | None
    """``enabled`` (the agent speaks first), ``after_caller`` or ``disabled``."""
    interruptible: bool | None


class AgentLlmParam(TypedDict, total=False):
    provider: str | None
    model: str | None
    temperature: float | None


class AgentSttParam(TypedDict, total=False):
    provider: str | None
    model: str | None
    language: str | None
    keyterms: Sequence[str] | None


class AgentTtsParam(TypedDict, total=False):
    provider: str | None
    model: str | None
    voice: str | None
    speed: float | None
    language: str | None
    pronunciation_hints: Mapping[str, str] | None
    emotive: bool | None
    normalize: bool | None


class AgentConversationParam(TypedDict, total=False):
    eagerness: str | None
    """``auto``, ``low``, ``medium`` or ``high``."""
    min_speech_secs: float | None
    idle_hangup_secs: int | None
    ambient_sound: str | None
    thinking_sound: str | None


class AgentVoicemailParam(TypedDict, total=False):
    detection: bool | None
    outbound_only: bool | None
    mode: str | None
    """``fast`` or ``accurate``."""
    action: str | None
    """``leave_message``, ``hang_up`` or ``transfer``."""
    message: str | None
    message_mode: str | None
    """``static`` or ``dynamic``."""
    prompt: str | None
    transfer_number: str | None


class AgentPrivacyParam(TypedDict, total=False):
    recording: bool | None
    redaction: str | None
    """``off``, ``pci`` or ``full``."""
    zero_retention: bool | None


class AgentAnalysisParam(TypedDict, total=False):
    summary: bool | None
    sentiment: bool | None


class _AgentCaptureFieldRequired(TypedDict):
    key: str
    """The value's name in the call's captured data: lowercase letters, digits, ``_``."""
    label: str
    """What to collect, in plain words, e.g. ``Email address``."""


class AgentCaptureFieldParam(_AgentCaptureFieldRequired, total=False):
    type: str
    """``text``, ``phone``, ``email``, ``number``, ``date`` or ``boolean``."""
    source: str
    """``extract`` (from the transcript) or ``system`` (from call data)."""
    enabled: bool
    confirm: bool
    required: bool


class CallOverridesParam(TypedDict, total=False):
    welcome_message: str | None
    voice: str | None
    max_duration_secs: int | None


class _CampaignContactRequired(TypedDict):
    to: str
    """The number to call, in E.164: ``+14155550100``."""


class CampaignContactParam(_CampaignContactRequired, total=False):
    name: str | None
    email: str | None
    variables: Mapping[str, Any] | None
