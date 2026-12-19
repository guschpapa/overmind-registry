"""Structural, referential, secret-guard, and drift validator for Overmind Registry."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import jsonschema
import yaml

from overmind_registry.loader import RegistryBundle, find_repo_root, load_registry

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("google_api_key", re.compile(r"AIza[0-9A-Za-z\-_]{20,}")),
    ("openai_like_key", re.compile(r"\bsk-[0-9A-Za-z]{20,}\b")),
    ("telegram_bot_token", re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b")),
    ("private_key_block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
)


@dataclass
class ValidationResult:
    """Aggregated validation outcome with errors, warnings, and summary metrics."""

    ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checks: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": "ok" if self.ok else "failed",
            "errors": self.errors,
            "warnings": self.warnings,
            "checks": self.checks,
        }


def _validate_schemas(bundle: RegistryBundle, errors: list[str]) -> int:
    files = bundle.manifest["files"]
    schema_pairs: list[tuple[str, str]] = []
    for entry in files["gem_catalogs"] + files["processor_catalogs"]:
        schema_pairs.append((entry["path"], entry["schema"]))
    schema_pairs.append((files["modifier_catalog"]["path"], files["modifier_catalog"]["schema"]))
    schema_pairs.append(
        (files["environment_catalog"]["path"], files["environment_catalog"]["schema"])
    )
    schema_pairs.append((files["formatter_catalog"]["path"], files["formatter_catalog"]["schema"]))
    schema_pairs.append(
        (files["modifier_profiles"]["v1"]["path"], files["modifier_profiles"]["v1"]["schema"])
    )
    schema_pairs.append(
        (files["modifier_profiles"]["v2"]["path"], files["modifier_profiles"]["v2"]["schema"])
    )
    schema_pairs.append(
        (files["legacy_migration_map"]["path"], files["legacy_migration_map"]["schema"])
    )
    schema_pairs.append(
        (files["compatibility_rules"]["path"], files["compatibility_rules"]["schema"])
    )
    schema_pairs.append((files["resolver_spec"]["path"], files["resolver_spec"]["schema"]))
    schema_pairs.append((files["integration_tests"]["path"], files["integration_tests"]["schema"]))

    validated = 0
    for yaml_rel, schema_rel in schema_pairs:
        yaml_path = bundle.root / yaml_rel
        schema_path = bundle.root / schema_rel
        data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        try:
            jsonschema.validate(instance=data, schema=schema)
            validated += 1
        except jsonschema.ValidationError as exc:
            errors.append(f"Schema validation failed for {yaml_rel} ({schema_rel}): {exc.message}")
    return validated


def _check_catalog_counts_and_semantics(bundle: RegistryBundle, errors: list[str]) -> None:
    """Verify expected catalog sizes and required semantic annotations."""
    expected_counts = (
        ("gems", bundle.gems, 42),
        ("processors", bundle.processors, 60),
        ("modifiers", bundle.modifiers, 32),
        ("environments", bundle.environments, 12),
        ("formatters", bundle.formatters, 10),
    )
    for label, catalog, expected in expected_counts:
        if len(catalog) != expected:
            errors.append(f"Expected {expected} {label}, found {len(catalog)}")

    for mid, mod in bundle.modifiers.items():
        if not mod.get("directive"):
            errors.append(f"Modifier {mid} missing directive")
    for pid, proc in bundle.processors.items():
        if proc.get("status") in {"active", "restricted"} and not proc.get("reasoning_hint"):
            errors.append(f"Processor {pid} ({proc.get('status')}) missing reasoning_hint")
    for eid, env in bundle.environments.items():
        hint = env.get("profile_hint")
        if hint and hint.upper() not in bundle.profiles:
            errors.append(f"Environment {eid} profile_hint references unknown profile {hint}")
        for req in env.get("requires", []):
            if req not in bundle.modifiers:
                errors.append(f"Environment {eid} requires unknown modifier {req}")
    for fid, fmt in bundle.formatters.items():
        mapped = fmt.get("maps_to_modifier")
        if mapped and mapped not in bundle.modifiers:
            errors.append(f"Formatter {fid} maps_to_modifier references unknown modifier {mapped}")


def _check_legacy_migration_map(bundle: RegistryBundle, errors: list[str]) -> None:
    """Verify legacy migration map covers all gems and processors with matching status."""
    mig_path = bundle.root / bundle.manifest["files"]["legacy_migration_map"]["path"]
    mig_data = yaml.safe_load(mig_path.read_text(encoding="utf-8"))
    for label, catalog, key in (
        ("gem", bundle.gems, "gems"),
        ("processor", bundle.processors, "processors"),
    ):
        mapped = {item["target_id"]: item for item in mig_data.get(key, [])}
        for item_id, ent in catalog.items():
            if item_id not in mapped:
                errors.append(f"Missing legacy_migration_map entry for {label} {item_id}")
            elif mapped[item_id]["target_status"] != ent["status"]:
                errors.append(f"Migration map status mismatch for {item_id}")


def _check_authorization_and_deprecated(bundle: RegistryBundle, errors: list[str]) -> None:
    """Verify restricted authorization parity and acyclic deprecated successor redirects."""
    auth_matrix = bundle.compatibility.get("authorization_matrix", {})
    restricted_gems = {k for k, v in bundle.gems.items() if v["status"] == "restricted"}
    restricted_procs = {k for k, v in bundle.processors.items() if v["status"] == "restricted"}
    if restricted_gems != set(auth_matrix.get("restricted_gems", [])):
        errors.append("Restricted gems mismatch between catalogs and compatibility-rules")
    if restricted_procs != set(auth_matrix.get("restricted_processors", [])):
        errors.append("Restricted processors mismatch between catalogs and compatibility-rules")

    all_ids = set(bundle.gems) | set(bundle.processors) | set(bundle.modifiers)
    redirects = bundle.compatibility.get("successor_redirects", {})
    for ent in (*bundle.gems.values(), *bundle.processors.values()):
        if ent["status"] == "restricted" and not ent.get("authorization", {}).get("required"):
            errors.append(f"Restricted entity {ent['id']} missing authorization.required=true")
        if ent["status"] == "deprecated":
            succ = ent.get("successor")
            if not succ or succ not in all_ids:
                errors.append(f"Deprecated entity {ent['id']} has invalid successor {succ!r}")
            elif redirects.get(ent["id"]) != succ:
                errors.append(f"Successor mismatch for {ent['id']} in compatibility-rules")

    for src in redirects:
        seen: set[str] = set()
        curr: str | None = src
        while curr and curr in redirects:
            if curr in seen:
                errors.append(f"Redirect cycle detected involving {curr}")
                break
            seen.add(curr)
            curr = redirects[curr]


def _check_compatibility_references(bundle: RegistryBundle, errors: list[str]) -> None:
    """Verify compatibility rules reference only existing gems and modifiers."""
    for gid, reqs in bundle.compatibility.get("gem_modifier_requirements", {}).items():
        if gid not in bundle.gems:
            errors.append(f"gem_modifier_requirements references unknown gem {gid}")
        for mid in reqs:
            if mid not in bundle.modifiers:
                errors.append(f"gem_modifier_requirements[{gid}] references unknown modifier {mid}")
    for pair in bundle.compatibility.get("modifier_conflict_pairs", []):
        for mid in pair:
            if mid not in bundle.modifiers:
                errors.append(f"modifier_conflict_pairs references unknown modifier {mid}")


def _validate_referential_integrity(bundle: RegistryBundle, errors: list[str]) -> None:
    _check_catalog_counts_and_semantics(bundle, errors)
    _check_legacy_migration_map(bundle, errors)
    _check_authorization_and_deprecated(bundle, errors)
    _check_compatibility_references(bundle, errors)


def _scan_secrets(root: Path, errors: list[str]) -> int:
    scanned = 0
    for folder in ("registry", "docs", "schemas", "overmind_registry"):
        base = root / folder
        if not base.exists():
            continue
        for file_path in sorted(base.rglob("*")):
            if not file_path.is_file() or file_path.suffix not in {
                ".yaml",
                ".yml",
                ".md",
                ".json",
                ".py",
            }:
                continue
            text = file_path.read_text(encoding="utf-8", errors="ignore")
            scanned += 1
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(text):
                    errors.append(
                        f"Potential secret ({label}) detected in {file_path.relative_to(root)}"
                    )
    return scanned


def _check_drift(bundle: RegistryBundle, errors: list[str]) -> None:
    # 1. Resolver error-code documentation drift
    spec_codes = set(bundle.resolver_spec.get("error_codes", {}).keys())
    ref_doc = (bundle.root / "docs" / "resolver-reference.md").read_text(encoding="utf-8")
    missing_docs = sorted(code for code in spec_codes if code not in ref_doc)
    if missing_docs:
        errors.append(
            f"Resolver error-code drift: missing in docs/resolver-reference.md: {missing_docs}"
        )

    # 2. README roadmap drift
    readme = (bundle.root / "README.md").read_text(encoding="utf-8")
    releases = {str(item["release"]): item["status"] for item in bundle.roadmap.get("releases", [])}
    for rel, status in releases.items():
        expected_marker = "done" if status == "completed" else status
        row_re = re.compile(
            rf"^\|\s*{re.escape(rel)}\s*\|[^|]+\|\s*{re.escape(expected_marker)}\s*\|", re.MULTILINE
        )
        if not row_re.search(readme):
            errors.append(
                f"README roadmap drift: release {rel} expected '{expected_marker}' in README.md"
            )

    # 3. Generated catalog-reference.md freshness (when present)
    cat_doc = bundle.root / "docs" / "catalog-reference.md"
    if cat_doc.is_file():
        from overmind_registry.docs_gen import generate_catalog_reference

        expected_doc = generate_catalog_reference(bundle)
        if cat_doc.read_text(encoding="utf-8") != expected_doc:
            errors.append(
                "Catalog reference drift: docs/catalog-reference.md out of sync with YAML "
                "(run `python -m overmind_registry.cli gen-docs`)"
            )


def validate_registry(root: Path | None = None, strict_tests: bool = False) -> ValidationResult:
    """Run all structural, schema, referential, secret-guard, and drift checks."""
    errors: list[str] = []
    warnings: list[str] = []
    repo_root = find_repo_root(root)
    bundle = load_registry(repo_root)

    schemas_validated = _validate_schemas(bundle, errors)
    _validate_referential_integrity(bundle, errors)
    files_scanned = _scan_secrets(repo_root, errors)
    _check_drift(bundle, errors)

    # Integration test error-code coverage check
    from overmind_registry.test_runner import run_integration_suite

    suite_result = run_integration_suite(bundle)
    spec_codes = set(bundle.resolver_spec.get("error_codes", {}).keys())
    covered_codes = set(suite_result.covered_error_codes)
    uncovered_codes = sorted(spec_codes - covered_codes)

    if not suite_result.ok:
        for failure in suite_result.failures:
            errors.append(f"Integration test failed: {failure}")

    if uncovered_codes:
        cov_ratio = f"{len(covered_codes)}/{len(spec_codes)}"
        msg = f"Uncovered resolver error codes ({cov_ratio}): {uncovered_codes}"
        if strict_tests:
            errors.append(msg)
        else:
            warnings.append(msg)

    checks = {
        "schemas_validated": schemas_validated,
        "files_scanned_for_secrets": files_scanned,
        "gems": len(bundle.gems),
        "processors": len(bundle.processors),
        "modifiers": len(bundle.modifiers),
        "environments": len(bundle.environments),
        "formatters": len(bundle.formatters),
        "integration_tests_passed": suite_result.passed,
        "integration_tests_total": suite_result.total,
        "error_codes_covered": f"{len(covered_codes)}/{len(spec_codes)}",
    }
    return ValidationResult(ok=not errors, errors=errors, warnings=warnings, checks=checks)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Overmind Registry v2 artifacts")
    parser.add_argument(
        "--strict-tests", action="store_true", help="Fail if any error code is uncovered"
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args(argv)

    result = validate_registry(strict_tests=args.strict_tests)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    else:
        status = "OK" if result.ok else "FAILED"
        passed = result.checks["integration_tests_passed"]
        total = result.checks["integration_tests_total"]
        print(
            f"Validation {status}: {len(result.errors)} errors, {len(result.warnings)} warnings "
            f"| tests {passed}/{total} | error_codes {result.checks['error_codes_covered']}"
        )
        for err in result.errors:
            print(f"  ERROR: {err}")
        for warn in result.warnings:
            print(f"  WARN:  {warn}")
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
