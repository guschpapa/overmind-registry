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

## Выполнено (P0–P2)

- **Реестр и схемы:** 42 Gems (с `rules`/`outputs`), 60 Processors, 12 Environments (`E-001..E-012`), 10 Formatters (`F-001..F-010`), 24 Modifiers, 3+3 Profiles, `registry/manifest.yaml`, 10 JSON-схем в `schemas/*.schema.json`.
- **Исполняемый движок и CLI (`overmind_registry`):** 10-шаговый fail-closed резолвер (`resolve`), компилятор промптов (`compile`), генератор документации (`gen-docs`), строгий валидатор (`validate --strict-tests`), раннер интеграционных тестов (`test`: 29/29 тестов, 9/9 кодов ошибок, 24/24 модификаторов).
- **CI:** GitHub Actions пайплайн `.github/workflows/registry.yml` и `scripts/check.sh`.

## Дальнейшие направления (P3)

- Добавить домены `M-DAT` (данные/PII/схемы) и `M-INT` (интеграции/контракты API) в каталог модификаторов.
- Расширить профили: `PROFILE-SUPABASE`, `PROFILE-GITHUB-ACTIONS`, а также профили под среды `E-005..E-012`.
- Довести покрытие матриц `gem-test-matrix` (сейчас 11/42) и `processor-test-matrix` (сейчас 13/60).
