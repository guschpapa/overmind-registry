# Overmind Registry

Версионируемый runtime-реестр мультиагентной системы **Overmind**: функциональные Gems (G-001–G-042), семантические Processors (P-043–P-102), исполнимые политики-модификаторы (M-*) и композиционные профили (PROFILE-*).

## Слои

| Слой | Сущности | Назначение |
|---|---|---|
| Gem | 42 | Функциональная декомпозиция |
| Processor | 60 | Когнитивный режим и подача |
| Modifier | 24 | Проверяемые политики исполнения |
| Profile | 3 | Композиции: Bitrix24, n8n, K8s |

## Lifecycle

- `active` — штатное использование
- `restricted` — authorized scope; без авторизации fail closed
- `deprecated` — алиас совместимости
- `legacy_only` — не выбирается без compatibility_mode

## Дорожная карта

| Релиз | Область | Статус |
|---:|---|---|
| 0 | M-таксономия, 24 модификатора, 3 профиля | done |
| 1 | Схема + миграция 102 сущностей | done |
| 2 | Gems G01–G21 | done |
| 3 | Gems G22–G42 | done |
| 4 | Processors P43–P72 | done |
| 5 | Processors P73–P102 | done |
| 6 | Compatibility + resolver | planned |
| 7 | Profiles v2 + migration guide | planned |

## Синтаксис

```text
[OVERMIND_INIT]:
  UNPACK G-007 + P-059
  // PROFILE: N8N_PRODUCTION
  // MODS: M-AGT-001, M-QLT-004
  // RUNTIME: language=ru; output=workflow_spec; side_effects=plan_only
  // TASK: Design idempotent Bitrix24-to-PostgreSQL deal import
  // CHAOS_SCALE: 0
  // ACTIVATE
```

## Инварианты

```text
Platform policy > M-SEC > M-QLT > M-FMT > GEM > M-* > PROCESSOR > defaults
```

- Processor не переопределяет M-SEC / M-QLT / M-FMT.
- CHAOS_SCALE не отменяет валидацию и авторизацию.
- Неизвестный ID, конфликт, цикл -> fail closed.
- Side effects требуют explicit approval.
