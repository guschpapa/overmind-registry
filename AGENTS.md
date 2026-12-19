# AGENTS.md — Overmind Registry Engineering Guide

## Overview
`overmind-registry` is a deterministic, fail-closed registry and dependency/modifier resolver for Overmind v2 (`G-001..G-042`, `P-043..P-102`, `E-001..E-012`, `F-001..F-010`, `M-*`, `PROFILE-*`).

## CLI & Verification Commands
Run from repository root (`python -m ...` works without editable install; once installed via `pip install -e .`, `overmind-registry` is available on `PATH`):

```bash
# Lint & formatting check
python -m ruff check overmind_registry tests

# Registry schema, referential integrity, secret-guard, and drift validation
python -m overmind_registry.validate --strict-tests
overmind-registry validate --strict-tests --json

# Integration test runner (schemas/integration-test.schema.json)
overmind-registry test --json

# Resolve a stack with step-by-step decision trace
overmind-registry resolve --unpack "G07 + P59" --profile N8N_PRODUCTION --task "Sync deals" --explain --json

# Compile a layered runtime prompt (xml_frontier with prefix-caching, or compact_local)
overmind-registry compile --unpack "G01 + P58 + E106 + F117" --task "Refactor MCP stack" --target xml_frontier

# Regenerate docs/catalog-reference.md from YAML catalogs
overmind-registry gen-docs

# Full verification suite
./scripts/check.sh
python -m pytest
```

## Resolver Pipeline Architecture (`overmind_registry/resolver.py`)
Resolution follows a deterministic 10-step fail-closed pipeline:
1. **Parse (`parser.py`)**: Extract `UNPACK` (`G*`, `P*`, `E*`, `F*`), `ENV`, `FORMAT`, `PROFILE`, `MODS`, `RUNTIME`, `TASK`, `CHAOS_SCALE`, `AUTHORIZATION`, `COMPATIBILITY_MODE`.
2. **Normalize & Stack Limits (`loader.py` + `resolver.py`)**: Map legacy IDs and aliases (`G07 -> G-007`, `P59 -> P-059`, `E103..E110 -> E-005..E-012`, `F111/F115..F118/F120 -> F-001/007/006/008..010`), enforce stack limits (`2 G, 1 P, 1 E, 1 F` -> `STACK_LIMIT_EXCEEDED`), and fail on unknown tokens/IDs (`UNKNOWN_ID`).
3. **Expand Profile**: Index `modifier-profiles.v2.yaml` by both `id` (`PROFILE-*`) and `name`; fail on missing profile (`PROFILE_NOT_FOUND`); deduplicate explicit `MODS`.
4. **Expand `requires` DAG**: 3-color DFS across gem, environment, formatter (`maps_to_modifier`), and modifier `requires` + `gem_modifier_requirements`, tracing exact cycle paths (`CIRCULAR_REQUIRES`).
5. **Scope & Status Gate**: Enforce `excluded_tasks` (`SCOPE_MISMATCH`), `restricted` authorization (`RESTRICTED_NO_AUTH`), and `legacy_only`/`deprecated` compatibility (`LEGACY_NOT_COMPATIBLE`, redirect cycle guard).
6. **Check Conflicts**: Symmetric check of `modifier_conflict_pairs` (`DECLARED_CONFLICT`, including conflicts pulled in via formatter `maps_to_modifier`).
7. **Deterministic Sort & Warnings**: Sort effective modifiers by `(schema_layer_rank, -priority, id)` per `registry/registry-schema.yaml` (`M-SEC > M-QLT > F-* > M-FMT > GEM > E-* > other M-* > PROCESSOR`) and collect `collision_warnings`.
8. **Apply, Compile & Verify (`resolver.py` + `compiler.py`)**: Merge `RUNTIME` without negating non-overridable `M-SEC-004` / `M-QLT-004` / `M-AGT-001` invariants (`VALIDATION_FAILED`), emit `ExecutionPlan` + `TraceEvent[]`, and compile prefix-cache-split `xml_frontier` or `compact_local` prompts via `compile_prompt`.

## Rules for Adding Tests & Entities
1. **Integration tests (`registry/resolver-integration-tests.yaml`)**: Must conform to `schemas/integration-test.schema.json` (`id: IT-###`; supports `ENV`, `FORMAT`, `effective_environment`, `effective_formatter`, `warnings_include`). Use `synthetic_overlay` for testing hypothetical `requires` cycles or diamonds without mutating production catalogs.
2. **Unit / Adversarial tests (`tests/`)**: Add isolated `pytest` cases for new resolver edge cases, parser rules, compiler output, or CLI flags.
3. **No secrets or drift**: `overmind_registry.validate --strict-tests` enforces secret-guard regex scans, `README.md` roadmap parity, `docs/resolver-reference.md` error-code parity, `docs/catalog-reference.md` freshness (`gen-docs`), and 100% error-code test coverage (`9/9`).
