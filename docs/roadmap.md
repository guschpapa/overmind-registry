# Дорожная карта

| Релиз | Область | Статус |
|---:|---|---|
| 0 | Modifier foundation | done |
| 1 | Schema + migration (102) | done |
| 2 | Gems G01-G21 | done |
| 3 | Gems G22-G42 | done |
| 4 | Processors P43-P72 | done |
| 5 | Processors P73-P102 | done |
| 6 | Compatibility + resolver | done |
| 7 | Profiles v2 + migration guide | done |

## Выполнено (P0–P3)

- **Реестр и схемы:** 42 Gems (с `rules`/`outputs`), 60 Processors (с `reasoning_hint`), 12 Environments (`E-001..E-012`), 10 Formatters (`F-001..F-010`), 32 Modifiers (`M-FMT/QLT/SEC/DEV/OPS/AGT/DAT/INT` с `directive`/`effects`), 5 Profiles v2 (`BITRIX24_ONPREM`, `N8N_PRODUCTION`, `K8S_HARDENED`, `SUPABASE`, `GITHUB_ACTIONS`), `registry/manifest.yaml`, 10 JSON-схем в `schemas/*.schema.json`.
- **Исполняемый движок и CLI (`overmind_registry`):** 10-шаговый fail-closed резолвер (`resolve`), мульти-таргетный компилятор промптов (`compile --target xml_frontier|compact_local`, prefix-cache split и бюджет токенов), генератор документации (`gen-docs`), строгий валидатор (`validate --strict-tests`), раннер интеграционных тестов (`test`: 31/31 тестов, 9/9 кодов ошибок, 32/32 модификаторов).
- **CI:** GitHub Actions пайплайн `.github/workflows/registry.yml` и `scripts/check.sh`.

## Дальнейшие направления

- Расширить профили под личные среды `E-005..E-012` (например, `HOMELAB_TRIXIE`, `AI_STACK_LOCAL`).
- Довести покрытие матриц `gem-test-matrix` (сейчас 11/42) и `processor-test-matrix` (сейчас 13/60).
