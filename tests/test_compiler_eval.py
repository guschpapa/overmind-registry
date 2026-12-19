"""Deterministic prompt-engineering eval tests for Compiler v2."""

from __future__ import annotations

from overmind_registry.compiler import (
    COMPACT_LOCAL_TOKEN_BUDGET,
    compile_payload,
    compile_prompt,
)
from overmind_registry.loader import load_registry
from overmind_registry.parser import parse_init
from overmind_registry.resolver import ExecutionPlan, resolve


def test_prefix_cache_invariance_across_task_and_runtime_changes() -> None:
    bundle = load_registry()
    init_a = parse_init(
        {
            "UNPACK": "G-007 + P-059 + E-008 + F-007",
            "PROFILE": "SUPABASE",
            "RUNTIME": {"language": "ru", "side_effects": "plan_only"},
            "TASK": "Design RLS policy for orders table",
        }
    )
    init_b = parse_init(
        {
            "UNPACK": "G-007 + P-059 + E-008 + F-007",
            "PROFILE": "SUPABASE",
            "RUNTIME": {"language": "en", "side_effects": "execute_now"},
            "TASK": "Audit webhook signature verification",
        }
    )
    plan_a = resolve(init_a, bundle)
    plan_b = resolve(init_b, bundle)
    assert isinstance(plan_a, ExecutionPlan)
    assert isinstance(plan_b, ExecutionPlan)

    for target in ("xml_frontier", "compact_local"):
        out_a = compile_payload(plan_a, init_a, bundle, target=target)
        out_b = compile_payload(plan_b, init_b, bundle, target=target)
        assert out_a["system_prefix"] == out_b["system_prefix"]
        assert out_a["user_message"] != out_b["user_message"]


def test_xml_frontier_section_order_and_no_raw_json_dumps() -> None:
    bundle = load_registry()
    init = parse_init(
        {
            "UNPACK": "G-001 + P-058 + E-008 + F-008",
            "PROFILE": "GITHUB_ACTIONS",
            "RUNTIME": {"language": "ru"},
            "TASK": "Refactor CI pipeline",
        }
    )
    plan = resolve(init, bundle)
    assert isinstance(plan, ExecutionPlan)
    rendered = compile_prompt(plan, init, bundle, target="xml_frontier")

    markers = [
        "<platform_policy>",
        "<policies ",
        "<output_contract>",
        "<capabilities>",
        "<environment>",
        "<reasoning_profile ",
        "<validations>",
        "<!-- CACHE_BOUNDARY -->",
        "<runtime_context>",
        "<task>",
    ]
    indices = [rendered.index(marker) for marker in markers]
    assert indices == sorted(indices)
    assert '{"id":' not in rendered
    assert '[{"id":' not in rendered


def test_compact_local_token_budget_and_compression() -> None:
    bundle = load_registry()
    init = parse_init(
        {
            "UNPACK": "G-007 + P-059 + E-008 + F-008",
            "PROFILE": "N8N_PRODUCTION",
            "TASK": "Build idempotent webhook handler",
        }
    )
    plan = resolve(init, bundle)
    assert isinstance(plan, ExecutionPlan)

    xml_out = compile_payload(plan, init, bundle, target="xml_frontier")
    local_out = compile_payload(plan, init, bundle, target="compact_local")

    assert local_out["token_estimate"]["within_budget"] is True
    assert local_out["token_estimate"]["total_tokens"] <= COMPACT_LOCAL_TOKEN_BUDGET
    assert local_out["token_estimate"]["prefix_tokens"] < xml_out["token_estimate"]["prefix_tokens"]


def test_no_character_imitation_in_reasoning_hints() -> None:
    bundle = load_registry()
    banned_personas = (
        "SHODAN",
        "Deadpool",
        "Hannibal",
        "Hodor",
        "Joker",
        "Rick Sanchez",
        "Dracula",
    )
    for pid, proc in bundle.processors.items():
        hint = proc.get("reasoning_hint", "")
        for name in banned_personas:
            assert name.lower() not in hint.lower(), f"{pid} leaks persona {name}"
