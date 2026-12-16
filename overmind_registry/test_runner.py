"""Integration-test runner strictly aligned with schemas/integration-test.schema.json."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import jsonschema
import yaml

from overmind_registry.loader import RegistryBundle, load_registry
from overmind_registry.parser import parse_init_dict
from overmind_registry.resolver import ExecutionPlan, Rejection, resolve


@dataclass
class IntegrationCaseResult:
    """Result for a single integration test case."""

    test_id: str
    name: str
    passed: bool
    actual_status: str
    error_code: str | None = None
    failure_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.test_id,
            "name": self.name,
            "passed": self.passed,
            "actual_status": self.actual_status,
            "error_code": self.error_code,
            "failure_reason": self.failure_reason,
        }


@dataclass
class IntegrationSuiteResult:
    """Aggregated integration-test execution and coverage telemetry."""

    ok: bool
    total: int
    passed: int
    failed: int
    cases: list[IntegrationCaseResult] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    covered_error_codes: list[str] = field(default_factory=list)
    uncovered_error_codes: list[str] = field(default_factory=list)
    covered_modifiers: list[str] = field(default_factory=list)
    uncovered_modifiers: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": "ok" if self.ok else "failed",
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "error_codes": {
                "covered": self.covered_error_codes,
                "uncovered": self.uncovered_error_codes,
                "coverage_pct": round(
                    100.0
                    * len(self.covered_error_codes)
                    / max(1, len(self.covered_error_codes) + len(self.uncovered_error_codes)),
                    1,
                ),
            },
            "modifiers": {
                "covered_count": len(self.covered_modifiers),
                "total": len(self.covered_modifiers) + len(self.uncovered_modifiers),
                "uncovered": self.uncovered_modifiers,
            },
            "failures": self.failures,
            "cases": [c.to_dict() for c in self.cases],
        }


def _check_expectation(
    test_case: dict[str, Any],
    result: ExecutionPlan | Rejection,
) -> str | None:
    expect = test_case["expect"]
    if result.status != expect["status"]:
        reason = getattr(result, "reason", "")
        return f"expected status={expect['status']!r}, got {result.status!r} ({reason})"

    if isinstance(result, Rejection):
        if "error_code" in expect and result.error_code != expect["error_code"]:
            return f"expected error_code={expect['error_code']!r}, got {result.error_code!r}"
        if "successor" in expect and result.successor != expect["successor"]:
            return f"expected successor={expect['successor']!r}, got {result.successor!r}"
        if "cycle" in expect and result.cycle != expect["cycle"]:
            return f"expected cycle={expect['cycle']!r}, got {result.cycle!r}"
        return None

    # ExecutionPlan assertions
    if "effective_gem" in expect and result.effective_gem != expect["effective_gem"]:
        return f"expected effective_gem={expect['effective_gem']!r}, got {result.effective_gem!r}"
    if (
        "effective_processor" in expect
        and result.effective_processor != expect["effective_processor"]
    ):
        exp_proc = expect["effective_processor"]
        return f"expected effective_processor={exp_proc!r}, got {result.effective_processor!r}"
    if (
        "effective_environment" in expect
        and result.effective_environment != expect["effective_environment"]
    ):
        exp_env = expect["effective_environment"]
        return f"expected effective_environment={exp_env!r}, got {result.effective_environment!r}"
    if (
        "effective_formatter" in expect
        and result.effective_formatter != expect["effective_formatter"]
    ):
        exp_fmt = expect["effective_formatter"]
        return f"expected effective_formatter={exp_fmt!r}, got {result.effective_formatter!r}"
    if "warnings_include" in expect:
        joined = "\n".join(result.warnings)
        for substr in expect["warnings_include"]:
            if substr not in joined:
                return f"expected warning containing {substr!r}, got {result.warnings}"
    if "mods_include" in expect:
        missing = [m for m in expect["mods_include"] if m not in result.applied_requirements]
        if missing:
            return f"missing expected modifiers {missing} in {result.applied_requirements}"
    if "mods_order" in expect:
        expected_order = expect["mods_order"]
        positions = [
            result.applied_requirements.index(m)
            for m in expected_order
            if m in result.applied_requirements
        ]
        if len(positions) != len(expected_order) or positions != sorted(positions):
            return f"expected relative order {expected_order}, got {result.applied_requirements}"
    if "duplicate_count" in expect and result.duplicate_count != expect["duplicate_count"]:
        return f"expected duplicate_count={expect['duplicate_count']}, got {result.duplicate_count}"
    for bool_field in (
        "authorization_verified",
        "approval_required",
        "approval_still_required",
        "no_unverified_claims_enforced",
    ):
        if bool_field in expect and getattr(result, bool_field) != expect[bool_field]:
            return f"expected {bool_field}={expect[bool_field]}, got {getattr(result, bool_field)}"
    return None


def run_integration_suite(
    bundle: RegistryBundle | None = None, root: Path | None = None
) -> IntegrationSuiteResult:
    """Validate and execute all tests from registry/resolver-integration-tests.yaml."""
    active_bundle = bundle or load_registry(root)

    it_rel = active_bundle.manifest["files"]["integration_tests"]["path"]
    schema_rel = active_bundle.manifest["files"]["integration_tests"]["schema"]
    it_data = yaml.safe_load((active_bundle.root / it_rel).read_text(encoding="utf-8"))
    it_schema = json.loads((active_bundle.root / schema_rel).read_text(encoding="utf-8"))
    jsonschema.validate(instance=it_data, schema=it_schema)

    cases: list[IntegrationCaseResult] = []
    failures: list[str] = []
    covered_error_codes: set[str] = set()
    covered_modifiers: set[str] = set()

    for test_case in it_data.get("tests", []):
        tid = test_case["id"]
        name = test_case["name"]
        case_bundle = active_bundle.with_overlay(test_case.get("synthetic_overlay"))

        try:
            init_obj = parse_init_dict(test_case["input"])
            res = resolve(init_obj, case_bundle)
            err = _check_expectation(test_case, res)
        except Exception as exc:  # pragma: no cover - defensive fail-closed guard
            err = f"unexpected exception: {exc}"
            res = Rejection(error_code="VALIDATION_FAILED", reason=err, step=0)

        if isinstance(res, Rejection):
            covered_error_codes.add(res.error_code)
        else:
            covered_modifiers.update(res.applied_requirements)

        for mod_id in test_case["input"].get("MODS", []):
            if mod_id in active_bundle.modifiers:
                covered_modifiers.add(mod_id)

        if err:
            failures.append(f"{tid} ({name}): {err}")
            cases.append(
                IntegrationCaseResult(
                    test_id=tid,
                    name=name,
                    passed=False,
                    actual_status=res.status,
                    error_code=getattr(res, "error_code", None),
                    failure_reason=err,
                )
            )
        else:
            cases.append(
                IntegrationCaseResult(
                    test_id=tid,
                    name=name,
                    passed=True,
                    actual_status=res.status,
                    error_code=getattr(res, "error_code", None),
                )
            )

    all_error_codes = set(active_bundle.resolver_spec.get("error_codes", {}).keys())
    all_modifiers = set(active_bundle.modifiers.keys())
    passed_count = sum(1 for c in cases if c.passed)

    return IntegrationSuiteResult(
        ok=len(failures) == 0,
        total=len(cases),
        passed=passed_count,
        failed=len(cases) - passed_count,
        cases=cases,
        failures=failures,
        covered_error_codes=sorted(covered_error_codes & all_error_codes),
        uncovered_error_codes=sorted(all_error_codes - covered_error_codes),
        covered_modifiers=sorted(covered_modifiers & all_modifiers),
        uncovered_modifiers=sorted(all_modifiers - covered_modifiers),
    )
