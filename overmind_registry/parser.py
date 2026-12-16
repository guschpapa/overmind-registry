"""Parsers for OvermindInit structured dicts/JSON and [OVERMIND_INIT] blocks."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

import yaml


@dataclass
class OvermindInit:
    """Normalized representation of an Overmind invocation request."""

    gems: list[str] = field(default_factory=list)
    processors: list[str] = field(default_factory=list)
    environments: list[str] = field(default_factory=list)
    formatters: list[str] = field(default_factory=list)
    unknown_tokens: list[str] = field(default_factory=list)
    profile: str | None = None
    mods: list[str] = field(default_factory=list)
    runtime: dict[str, Any] = field(default_factory=dict)
    task: str = ""
    chaos_scale: int = 0
    authorization: dict[str, Any] | None = None
    compatibility_mode: bool = False
    raw_unpack: str = ""


_GEM_TOKEN_RE = re.compile(r"^G(?:-?\d+)$", re.IGNORECASE)
_PROC_TOKEN_RE = re.compile(r"^P(?:-?\d+)$", re.IGNORECASE)
_ENV_TOKEN_RE = re.compile(r"^E(?:-?\d+)$", re.IGNORECASE)
_FMT_TOKEN_RE = re.compile(r"^F(?:-?\d+)$", re.IGNORECASE)


def parse_unpack(
    unpack_str: str,
) -> tuple[list[str], list[str], list[str], list[str], list[str]]:
    """Split UNPACK expression into gem, processor, environment, formatter, and unknown tokens."""
    gems: list[str] = []
    processors: list[str] = []
    environments: list[str] = []
    formatters: list[str] = []
    unknown: list[str] = []
    for raw in unpack_str.split("+"):
        token = raw.strip().upper()
        if not token:
            continue
        if _GEM_TOKEN_RE.match(token):
            gems.append(token)
        elif _PROC_TOKEN_RE.match(token):
            processors.append(token)
        elif _ENV_TOKEN_RE.match(token):
            environments.append(token)
        elif _FMT_TOKEN_RE.match(token):
            formatters.append(token)
        else:
            unknown.append(token)
    return gems, processors, environments, formatters, unknown


def _coerce_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _coerce_chaos(value: Any) -> int:
    if value is None or value == "":
        return 0
    chaos = int(value)
    if chaos < 0 or chaos > 3:
        raise ValueError(f"CHAOS_SCALE must be between 0 and 3, got {chaos}")
    return chaos


def _parse_mods(raw_mods: Any) -> list[str]:
    if raw_mods is None:
        return []
    if isinstance(raw_mods, str):
        return [item.strip().upper() for item in raw_mods.split(",") if item.strip()]
    if isinstance(raw_mods, list):
        return [str(item).strip().upper() for item in raw_mods if str(item).strip()]
    raise ValueError(
        f"MODS must be a list or comma-separated string, got {type(raw_mods).__name__}"
    )


def _parse_kv_runtime(raw: str) -> dict[str, Any]:
    runtime: dict[str, Any] = {}
    for chunk in raw.split(";"):
        part = chunk.strip()
        if not part or "=" not in part:
            continue
        key, val = part.split("=", 1)
        runtime[key.strip()] = val.strip()
    return runtime


def parse_init_dict(data: dict[str, Any]) -> OvermindInit:
    """Build OvermindInit from a structured dict matching resolver-reference.spec.yaml."""
    unpack = str(data.get("UNPACK", "")).strip()
    gems, processors, environments, formatters, unknown = parse_unpack(unpack)
    env_raw = data.get("ENV") or data.get("ENVIRONMENT")
    if env_raw:
        environments.append(str(env_raw).strip().upper())
    fmt_raw = data.get("FORMAT") or data.get("FORMATTER")
    if fmt_raw:
        formatters.append(str(fmt_raw).strip().upper())
    profile_raw = data.get("PROFILE")
    profile = str(profile_raw).strip() if profile_raw else None
    runtime_raw = data.get("RUNTIME")
    runtime = dict(runtime_raw) if isinstance(runtime_raw, dict) else {}
    auth_raw = data.get("AUTHORIZATION")
    authorization = dict(auth_raw) if isinstance(auth_raw, dict) else None

    return OvermindInit(
        gems=gems,
        processors=processors,
        environments=environments,
        formatters=formatters,
        unknown_tokens=unknown,
        profile=profile,
        mods=_parse_mods(data.get("MODS")),
        runtime=runtime,
        task=str(data.get("TASK", "")).strip(),
        chaos_scale=_coerce_chaos(data.get("CHAOS_SCALE", 0)),
        authorization=authorization,
        compatibility_mode=_coerce_bool(data.get("COMPATIBILITY_MODE", False)),
        raw_unpack=unpack,
    )


def parse_init_text(text: str) -> OvermindInit:
    """Parse an [OVERMIND_INIT] text block into OvermindInit."""
    payload: dict[str, Any] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("[OVERMIND_INIT]") or line.startswith("#"):
            if "UNPACK" in line and not payload.get("UNPACK"):
                after = line.split("UNPACK", 1)[1].strip()
                payload["UNPACK"] = after.split("//", 1)[0].strip()
            continue
        if line.startswith("//"):
            line = line[2:].strip()
        if line == "ACTIVATE":
            continue
        if line.upper().startswith("UNPACK "):
            payload["UNPACK"] = line[7:].split("//", 1)[0].strip()
            continue
        if ":" in line:
            key, val = line.split(":", 1)
            norm_key = key.strip().upper()
            val = val.strip()
            if norm_key == "RUNTIME":
                payload["RUNTIME"] = (
                    yaml.safe_load(val) if val.startswith("{") else _parse_kv_runtime(val)
                )
            elif norm_key == "AUTHORIZATION":
                parsed_auth = yaml.safe_load(val)
                if isinstance(parsed_auth, dict):
                    payload["AUTHORIZATION"] = parsed_auth
            elif norm_key == "MODS":
                payload["MODS"] = yaml.safe_load(val) if val.startswith("[") else _parse_mods(val)
            elif norm_key in {
                "CHAOS_SCALE",
                "COMPATIBILITY_MODE",
                "ENV",
                "ENVIRONMENT",
                "FORMAT",
                "FORMATTER",
                "PROFILE",
                "TASK",
                "UNPACK",
            }:
                payload[norm_key] = val
    return parse_init_dict(payload)


def parse_init(source: str | dict[str, Any]) -> OvermindInit:
    """Parse OvermindInit from a dict, JSON string, or [OVERMIND_INIT] block."""
    if isinstance(source, dict):
        return parse_init_dict(source)
    stripped = source.strip()
    if stripped.startswith("{"):
        data = json.loads(stripped)
        if not isinstance(data, dict):
            raise ValueError("JSON OvermindInit input must be an object")
        return parse_init_dict(data)
    return parse_init_text(stripped)
