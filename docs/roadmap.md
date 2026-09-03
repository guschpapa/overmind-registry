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

## Все релизы завершены

Реестр v2 полностью материализован: 42 Gems, 60 Processors, 24 Modifiers, 3+3 Profiles, resolver spec, compatibility rules, 15 integration tests, validation report.

## Дальнейшие направления

- Реализация resolver (Python/TypeScript) по resolver-reference.spec.yaml
- Расширение профилей: SUPABASE, GITHUB-ACTIONS
- M-DAT и M-INT домены в каталоге v2
- CI-пайплайн для валидации YAML при коммите
