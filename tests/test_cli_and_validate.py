"""Tests for validator and CLI commands."""

from __future__ import annotations

import json

from overmind_registry.cli import main as cli_main
from overmind_registry.validate import validate_registry


def test_validate_strict_tests_passes_zero_warnings() -> None:
    result = validate_registry(strict_tests=True)
    assert result.ok is True
    assert result.errors == []
    assert result.warnings == []
    assert result.checks["error_codes_covered"] == "9/9"


def test_cli_validate_test_and_resolve_json(capsys) -> None:
    rc_val = cli_main(["validate", "--strict-tests", "--json"])
    assert rc_val == 0
    val_payload = json.loads(capsys.readouterr().out)
    assert val_payload["status"] == "ok"

    rc_test = cli_main(["test", "--json"])
    assert rc_test == 0
    test_payload = json.loads(capsys.readouterr().out)
    assert test_payload["error_codes"]["coverage_pct"] == 100.0
    assert test_payload["modifiers"]["covered_count"] == 32

    rc_res = cli_main(
        [
            "resolve",
            "--unpack",
            "G07 + P59",
            "--profile",
            "N8N_PRODUCTION",
            "--task",
            "Sync",
            "--explain",
            "--json",
        ]
    )
    assert rc_res == 0
    res_payload = json.loads(capsys.readouterr().out)
    assert res_payload["effective_gem"] == "G-007"
    assert res_payload["effective_processor"] == "P-059"
    assert len(res_payload["trace"]) >= 6

    rc_rej = cli_main(["resolve", "--unpack", "G-999", "--task", "Bad", "--json"])
    assert rc_rej == 1
    rej_payload = json.loads(capsys.readouterr().out)
    assert rej_payload["error_code"] == "UNKNOWN_ID"


def test_cli_compile_and_gen_docs(capsys, tmp_path) -> None:
    rc_cmp = cli_main(
        [
            "compile",
            "--unpack",
            "G01 + P58 + E106 + F117",
            "--task",
            "Refactor MCP stack",
        ]
    )
    assert rc_cmp == 0
    prompt = capsys.readouterr().out
    assert "<platform_policy>" in prompt
    assert "<l0_grounding" in prompt
    assert "<l1_style_barrier" in prompt
    assert "<l2_core_layers" in prompt
    assert "<!-- CACHE_BOUNDARY -->" in prompt
    assert "AI_STACK_LOCAL" in prompt
    assert "MICRO_CLI" in prompt
    assert "Memory_Speed_Optimization" in prompt

    rc_cmp_json = cli_main(
        [
            "compile",
            "--unpack",
            "G07 + P59 + E103 + F115",
            "--profile",
            "N8N_PRODUCTION",
            "--task",
            "Sync deals",
            "--json",
        ]
    )
    assert rc_cmp_json == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["environments"][0]["id"] == "E-005"
    assert payload["formatters"][0]["id"] == "F-007"
    assert payload["gems"][0]["rules"]

    out_doc = tmp_path / "catalog-reference.md"
    rc_gen = cli_main(["gen-docs", "--output", str(out_doc), "--json"])
    assert rc_gen == 0
    gen_payload = json.loads(capsys.readouterr().out)
    assert gen_payload["status"] == "ok"
    content = out_doc.read_text(encoding="utf-8")
    assert "42 Gems" in content
    assert "12 Environments" in content
    assert "10 Formatters" in content
