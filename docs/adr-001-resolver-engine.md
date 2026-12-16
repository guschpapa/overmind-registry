# ADR-001: Overmind Registry Resolver Engine & P0/P1 Architecture

- **Status:** Accepted
- **Date:** 2026-12-06
- **Scope:** P0 Foundation Recovery + P1 CLI, 10-Step Resolver Engine, Integration Test Runner

## 1. Context & Contradiction Map (Phase 0 Audit)

Audit of `registry/*.yaml`, `docs/*.md`, and `agent.md` identified seven structural gaps and specification conflicts:

| ID | Area | Finding | Resolution |
|---|---|---|---|
| **C1** | Missing P0 Foundation | `registry/manifest.yaml`, `schemas/*.schema.json`, `overmind_registry/`, `scripts/check.sh`, `.github/workflows/registry.yml`, `AGENTS.md`, `docs/p0-report.md` were absent in the repo. | Bootstrap full P0 foundation + `overmind_registry` package in this repo (`scratch/overmind-registry` untouched). |
| **C2** | YAML Syntax Error | `registry/resolver-reference.spec.yaml` line 4 (`signature: resolve(init: OvermindInit) -> ...`) failed `yaml.safe_load` due to unquoted `: `. | Quote `signature` string in `resolver-reference.spec.yaml`. |
| **C3** | Empty Processor Map | `registry/legacy-migration-map.v1.yaml` had `processors: []` (0/60) despite `VC-004` claiming 102 mappings. | Populate all 60 processor mappings (`P43`–`P102`) matching `processor-catalog.v2.part-a/b.yaml`; loader also indexes catalog `legacy_id`s. |
| **C4** | Priority Inversion | `modifier-taxonomy.yaml` sets `M-OPS/M-AGT = 750 > M-FMT = 700`, whereas `registry-schema.yaml` `priority_order` and Step 8 place `M-FMT` before `M-OPS/M-AGT`. | Enforce `registry-schema.yaml` layer order (`M-SEC > M-QLT > M-FMT > GEM > other M-* > PROCESSOR`), breaking ties by `(-priority, id)`. |
| **C5** | Step Ordering & `G-032` | Spec places `UNKNOWN_ID`/`CIRCULAR_REQUIRES` text at Step 6 after Step 4 expansion; `G-032` lacked `excluded_tasks` for `IT-012` (`SCOPE_MISMATCH` expected even without `AUTHORIZATION`). | Validate unknown IDs immediately during Step 2/3/4; add `excluded_tasks` to `G-032` and run scope check before authorization gate. |
| **C6** | Aliases & Cross-Redirects | Tests pass short profile names (`N8N_PRODUCTION`) while rules use `PROFILE-*`; `AUTHORIZATION` uses short or long keys; `P-101 -> M-OPS-003` redirects Processor to Modifier; `gem_profile_bindings` conflicts with `IT-014` if auto-expanded. | Index profiles by both `id` and `name`; accept both auth key schemas; treat `gem_profile_bindings` as advisory metadata; guard redirects with cycle/depth limit (`MAX_REDIRECT_DEPTH=8`). |
| **C7** | Documentation Drift | `README.md` marked Releases 6–7 `planned` (vs `done` in `roadmap.yaml`); `docs/resolver-reference.md` listed 6/8 error codes. | Sync `README.md` roadmap table and document all 8 error codes in `docs/resolver-reference.md`. |

## 2. Selected Algorithms

### 2.1 Normalization & Redirect Safety
1. Inputs (`UNPACK`, `MODS`, `PROFILE`) are trimmed and uppercased.
2. Legacy IDs are normalized via `legacy-migration-map.v1.yaml` + catalog `legacy_id` index (`G07 -> G-007`, `P59 -> P-059`).
3. Profiles in `modifier-profiles.v2.yaml` (fallback `v1`) are indexed by both `id` (`PROFILE-N8N-PRODUCTION`) and `name` (`N8N_PRODUCTION`). Unknown profile raises `PROFILE_NOT_FOUND` (Step 3).
4. Deprecated / `legacy_only` entities without `COMPATIBILITY_MODE=true` fail closed with `LEGACY_NOT_COMPATIBLE` and attach `successor`. Redirect chains (if `follow_redirects` or validation checks traverse `successor_redirects`) track `visited` + `MAX_REDIRECT_DEPTH = 8` to prevent infinite loops (`A -> B -> A` or deep chains). Cross-kind redirect `P-101 -> M-OPS-003` is recorded in trace when `COMPATIBILITY_MODE=true`.

### 2.2 DAG Resolution & Cycle Tracing (`CIRCULAR_REQUIRES`)
- `requires` edges (from `gem_modifier_requirements`, gem `requires`, and modifier `requires`) are traversed deterministically via 3-color DFS (`UNVISITED`, `VISITING`, `VISITED`) maintaining an ordered `path: list[str]`.
- Encountering a `VISITING` node extracts the exact cycle slice `path[path.index(target):] + [target]` (e.g. `M-A -> M-B -> M-C -> M-A` or self-loop `M-A -> M-A`) and returns `Rejection(error_code="CIRCULAR_REQUIRES", step=4, cycle=cycle)`.
- Post-order insertion deduplicates diamond dependencies while preserving deterministic topological order.

### 2.3 Conflict Detection & Deterministic Priority Sorting
- `modifier_conflict_pairs` are checked symmetrically against the effective modifier set; any matching pair fails closed with `DECLARED_CONFLICT` (Step 6).
- Effective modifiers are sorted deterministically by:
  ```text
  key(mod) = (schema_layer_rank(domain), -int(mod.priority), mod.id)
  ```
  where `schema_layer_rank` comes from `registry/registry-schema.yaml:priority_order`. This guarantees bitwise-identical ordering across runs and Python versions.

### 2.4 Explain / Trace Pipeline
Every stage (`parse`, `normalize`, `expand_profile`, `expand_requires`, `check_scope`, `validate_status`, `check_conflicts`, `sort_priority`, `verify`) appends structured `TraceEvent` entries explaining why each entity/modifier was included, redirected, or rejected (`--explain`).

## 3. P1 File & Module Plan

- **P0 Base & Schemas:** `registry/manifest.yaml`, 8 JSON Schemas in `schemas/*.schema.json` (including `schemas/integration-test.schema.json`), `scripts/check.sh`, `.github/workflows/registry.yml`.
- **Package (`overmind_registry/` + `pyproject.toml`):**
  - `overmind_registry/__init__.py`
  - `overmind_registry/loader.py` — YAML loader, legacy/profile indexes, manifest validation
  - `overmind_registry/parser.py` — `[OVERMIND_INIT]` DSL + JSON input parser
  - `overmind_registry/resolver.py` — 10-step fail-closed resolver (`ExecutionPlan`, `Rejection`, `TraceEvent`)
  - `overmind_registry/validate.py` — schema, referential integrity, secret guard, drift checks, `--strict-tests`
  - `overmind_registry/test_runner.py` — contract-compliant runner for `schemas/integration-test.schema.json` + coverage telemetry
  - `overmind_registry/cli.py` — `overmind-registry {validate,resolve,test}` with `--json` and `--explain`
- **Tests & Docs:** `tests/test_{validate,resolver,runner,cli}.py`, `AGENTS.md`, `docs/p1-report.md`.
- **Deferred to P2 Backlog:** Personal environments (`E103..E110`), extra output formatters (`F117`, `F118`, `F120`), and sanitized `rules`/`outputs` enrichment for `G-001..G-042`.
