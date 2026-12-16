"""Unit and adversarial tests for the 10-step Overmind Registry resolver."""

from __future__ import annotations

import copy

from overmind_registry.loader import load_registry
from overmind_registry.parser import parse_init
from overmind_registry.resolver import ExecutionPlan, Rejection, resolve


def test_deterministic_priority_regardless_of_input_order() -> None:
    bundle = load_registry()
    init_a = parse_init(
        {
            "UNPACK": "G-001",
            "MODS": ["M-DEV-002", "M-AGT-001", "M-FMT-004", "M-QLT-001", "M-SEC-002"],
            "TASK": "Determinism check",
        }
    )
    init_b = parse_init(
        {
            "UNPACK": "G-001",
            "MODS": ["M-SEC-002", "M-FMT-004", "M-DEV-002", "M-QLT-001", "M-AGT-001"],
            "TASK": "Determinism check",
        }
    )
    plan_a = resolve(init_a, bundle)
    plan_b = resolve(init_b, bundle)
    assert isinstance(plan_a, ExecutionPlan)
    assert isinstance(plan_b, ExecutionPlan)
    assert plan_a.applied_requirements == plan_b.applied_requirements
    # schema layer order: M-SEC > M-QLT > M-FMT > M-DEV > M-AGT
    assert plan_a.applied_requirements == [
        "M-SEC-002",
        "M-QLT-001",
        "M-FMT-004",
        "M-DEV-002",
        "M-AGT-001",
    ]


def test_modifier_conflict_pairs_symmetric() -> None:
    bundle = load_registry()
    for pair in (["M-FMT-001", "M-FMT-003"], ["M-FMT-003", "M-FMT-002"]):
        res = resolve(
            parse_init({"UNPACK": "G-001", "MODS": pair, "TASK": "Conflict test"}), bundle
        )
        assert isinstance(res, Rejection)
        assert res.error_code == "DECLARED_CONFLICT"


def test_authorization_long_schema_keys_and_partial_rejection() -> None:
    bundle = load_registry()
    ok_init = parse_init(
        {
            "UNPACK": "G-010 + P-044",
            "AUTHORIZATION": {
                "owner_or_data_authorization": "sec-team",
                "lawful_purpose": "internal defense audit",
                "scope_definition": "staging cluster",
            },
            "TASK": "Audit staging",
        }
    )
    ok_res = resolve(ok_init, bundle)
    assert isinstance(ok_res, ExecutionPlan)
    assert ok_res.authorization_verified is True

    incomplete_init = parse_init(
        {
            "UNPACK": "G-010",
            "AUTHORIZATION": {"owner": "sec-team", "purpose": "audit"},
            "TASK": "Missing scope",
        }
    )
    bad_res = resolve(incomplete_init, bundle)
    assert isinstance(bad_res, Rejection)
    assert bad_res.error_code == "RESTRICTED_NO_AUTH"


def test_redirect_cycle_guard() -> None:
    bundle = copy.deepcopy(load_registry())
    bundle.compatibility["successor_redirects"]["G-016"] = "G-024"
    bundle.compatibility["successor_redirects"]["G-024"] = "G-016"
    res = resolve(
        parse_init({"UNPACK": "G-016", "COMPATIBILITY_MODE": True, "TASK": "Redirect loop"}),
        bundle,
    )
    assert isinstance(res, Rejection)
    assert res.error_code == "CIRCULAR_REQUIRES"
    assert res.cycle == ["G-016", "G-024", "G-016"]


def test_explain_trace_records_stages() -> None:
    bundle = load_registry()
    res = resolve(
        parse_init(
            {
                "UNPACK": "G07 + P59",
                "PROFILE": "N8N_PRODUCTION",
                "MODS": ["M-AGT-001"],
                "TASK": "Sync workflow",
            }
        ),
        bundle,
    )
    assert isinstance(res, ExecutionPlan)
    stages = {ev.stage for ev in res.trace}
    assert {
        "Parse",
        "Normalize",
        "Expand Profile",
        "Expand Requires",
        "Sort by Priority",
        "Verify",
    } <= stages


def test_personal_environments_and_formatters_aliases() -> None:
    bundle = load_registry()
    env_aliases = {
        "E103": "E-005",
        "E104": "E-006",
        "E105": "E-007",
        "E106": "E-008",
        "E107": "E-009",
        "E108": "E-010",
        "E109": "E-011",
        "E110": "E-012",
    }
    for alias, target in env_aliases.items():
        res = resolve(parse_init({"UNPACK": f"G-001 + {alias}", "TASK": "Alias check"}), bundle)
        assert isinstance(res, ExecutionPlan)
        assert res.effective_environment == target

    fmt_aliases = {
        "F111": "F-001",
        "F115": "F-007",
        "F116": "F-006",
        "F117": "F-008",
        "F118": "F-009",
        "F120": "F-010",
    }
    for alias, target in fmt_aliases.items():
        res = resolve(parse_init({"UNPACK": f"G-001 + {alias}", "TASK": "Fmt check"}), bundle)
        assert isinstance(res, ExecutionPlan)
        assert res.effective_formatter == target


def test_stack_limits_all_layers() -> None:
    bundle = load_registry()
    for unpack in (
        "G-001 + G-002 + G-003",
        "G-001 + P-058 + P-059",
        "G-001 + E-001 + E-002",
        "G-001 + F-001 + F-007",
    ):
        res = resolve(parse_init({"UNPACK": unpack, "TASK": "Limit check"}), bundle)
        assert isinstance(res, Rejection)
        assert res.error_code == "STACK_LIMIT_EXCEEDED"


def test_explicit_env_and_format_fields_in_init_text() -> None:
    bundle = load_registry()
    text = """
    [OVERMIND_INIT]:
      UNPACK G-001 + P-058
      // ENV: E107
      // FORMAT: F118
      // TASK: Generate edge-case UI test vectors
      // ACTIVATE
    """
    res = resolve(parse_init(text), bundle)
    assert isinstance(res, ExecutionPlan)
    assert res.effective_environment == "E-009"
    assert res.effective_formatter == "F-009"
