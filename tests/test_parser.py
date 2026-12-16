"""Tests for OvermindInit text and JSON parsers."""

from __future__ import annotations

import pytest

from overmind_registry.parser import parse_init


def test_parse_overmind_init_text_block() -> None:
    block = """
    [OVERMIND_INIT]:
      UNPACK G-007 + P-059
      // PROFILE: N8N_PRODUCTION
      // MODS: M-AGT-001, M-QLT-004
      // RUNTIME: language=ru; side_effects=plan_only
      // TASK: Design idempotent import
      // CHAOS_SCALE: 1
      // ACTIVATE
    """
    init = parse_init(block)
    assert init.gems == ["G-007"]
    assert init.processors == ["P-059"]
    assert init.profile == "N8N_PRODUCTION"
    assert init.mods == ["M-AGT-001", "M-QLT-004"]
    assert init.runtime == {"language": "ru", "side_effects": "plan_only"}
    assert init.task == "Design idempotent import"
    assert init.chaos_scale == 1


def test_parse_invalid_chaos_scale_raises() -> None:
    with pytest.raises(ValueError, match="CHAOS_SCALE"):
        parse_init({"UNPACK": "G-001", "TASK": "test", "CHAOS_SCALE": 5})
