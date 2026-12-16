```yaml
schema_version: 1.0.0
report_id: OVERMIND_P2_ENV_FMT_INTEGRATION_REPORT
date: "2026-12-06"
status: passed
catalogs_added:
  environments: 12  # E-001..E-004 (monolith baseline) + E-005..E-012 (legacy E103..E110)
  formatters: 10    # F-001..F-007 (monolith baseline) + F-008..F-010 (legacy F117/F118/F120)
coverage:
  error_codes: "9/9 (100.0%)"
  modifiers: "24/24 (100.0%)"
  integration_tests: "29/29 passed"
  pytest_unit_tests: "13/13 passed"
  schemas_validated: 13
  gems_with_rules_outputs: "42/42"
  warnings: 0
  errors: 0
```

# P2 Report: Environment (`E-*`) & Formatter (`F-*`) Integration

## 1. Summary
Added first-class `E-*` (`registry/environment-catalog.v1.yaml`) and `F-*` (`registry/formatter-catalog.v1.yaml`) layers with full JSON Schema validation, legacy alias mapping (`E103..E110 -> E-005..E-012`, `F111/115/116/117/118/120 -> F-001/007/006/008/009/010`), `STACK_LIMIT_EXCEEDED` enforcement (`2 G, 1 P, 1 E, 1 F`), `maps_to_modifier` expansion, and collision warnings.

## 2. Legacy Alias Mapping

| Legacy ID | Target ID | Name | Source |
|---|---|---|---|
| `E01`..`E04` | `E-001`..`E-004` | `LOCAL_DEV`..`K8S_HARDENED` | `overmind-monolith` |
| `E103` (`E05`) | `E-005` | `HOMELAB_TRIXIE` | Overmind v2.0 dump |
| `E104` (`E06`) | `E-006` | `RU_NET_PERIMETER` | Overmind v2.0 dump |
| `E105` (`E07`) | `E-007` | `DEV_LAND_BANK` | Overmind v2.0 dump |
| `E106` (`E08`) | `E-008` | `AI_STACK_LOCAL` | Overmind v2.0 dump |
| `E107` (`E09`) | `E-009` | `SINGLEFILE_FORGE` | Overmind v2.0 dump |
| `E108` (`E10`) | `E-010` | `DESPOTAT_DISPATCH` | Overmind v2.0 dump |
| `E109` (`E11`) | `E-011` | `SML67_UNIVERSE` | Overmind v2.0 dump |
| `E110` (`E12`) | `E-012` | `HARDWARE_FIELD` | Overmind v2.0 dump |
| `F111` (`F01`) | `F-001` | `HODOR_PING` | `overmind-monolith` / v2.0 |
| `F116` (`F06`) | `F-006` | `EXHAUSTIVE_MANUAL` | `overmind-monolith` / v2.0 |
| `F115` (`F07`) | `F-007` | `STRUCTURED_SPEC` | `overmind-monolith` / v2.0 |
| `F117` (`F08`) | `F-008` | `MICRO_CLI` | Overmind v2.0 dump |
| `F118` (`F09`) | `F-009` | `FUZZ_VECTORS` | Overmind v2.0 dump |
| `F120` (`F10`) | `F-010` | `CRITICAL_ALERT` | Overmind v2.0 dump |

## 3. Verification Matrix

| Check | Command | Result |
|---|---|---|
| Lint | `python -m ruff check overmind_registry tests` | `All checks passed!` |
| Strict Validation | `python -m overmind_registry.validate --strict-tests` | `OK: 0 errors, 0 warnings \| tests 29/29 \| error_codes 9/9` |
| Integration Suite | `python -m overmind_registry.cli test` | `OK \| passed=29/29 \| error_codes=9/9 \| modifiers=24/24` |
| Unit & CLI Suite | `python -m pytest` | `13 passed` |
| Docs Generation | `python -m overmind_registry.cli gen-docs` | `docs/catalog-reference.md` fresh |
| Prompt Compile | `python -m overmind_registry.cli compile --unpack "G01 + P58 + E106 + F117"` | Layered `L0/L1/L2` + stack emitted |
