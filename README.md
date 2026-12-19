# Overmind Registry

**Overmind Registry** — это детерминированный, fail-closed реестр, резолвер зависимостей и компилятор runtime-промптов для мультиагентной системы **Overmind v2**.

## Зачем это нужно (какую боль закрывает)

При работе с LLM-агентами через разрозненные системные промпты быстро возникают одни и те же проблемы:
1. **Хаос и дрейф промптов:** роли, ограничения безопасности, окружение и формат ответа смешаны в одном текстовом файле, который ломается при первой правке.
2. **Персона ломает факты и безопасность:** «яркая» стилистика ответа начинает выдумывать логи, ослаблять проверки качества или обходить ограничения.
3. **Скрытые конфликты и циклы:** разные модули требуют несовместимые форматы вывода (например, `STRICT_JSON` и `MARKDOWN_RFC`) или зацикливают зависимости.
4. **Нет воспроизводимости:** непонятно, почему агент применил те или иные правила и что именно попало в итоговый контекст.

**Overmind Registry** превращает сборку контекста агента в проверяемый инженерный конвейер:
- **6 разделённых слоёв:** функция (`G-*`), когнитивная подача (`P-*`), реальная среда (`E-*`), формат вывода (`F-*`), исполнимые политики (`M-*`) и композиционные профили (`PROFILE-*`).
- **Жёсткая иерархия приоритетов:** барьеры платформы (`L0/L1/L2`) и политики безопасности/качества (`M-SEC`, `M-QLT`) **никогда** не переопределяются персоной, форматом или параметром `CHAOS_SCALE`.
- **Fail-closed:** неизвестный ID, цикл в `requires`, конфликт модификаторов, превышение лимита стека или вызов `restricted`-модуля без `AUTHORIZATION` приводят к немедленному отказу с точным кодом ошибки и трассировкой (`--explain`).

## Слои

| Слой | Сущности | Назначение |
|---|---|---|
| Gem (`G-*`) | 42 | Функциональная декомпозиция, правила (`rules`) и целевые артефакты (`outputs`) |
| Processor (`P-*`) | 60 | Когнитивный режим и нейтральная подача (`no_character_imitation`) |
| Environment (`E-*`) | 12 | Якоря реальной среды (`LOCAL_DEV`, `N8N`, `K8S`, `HOMELAB_TRIXIE`, `AI_STACK_LOCAL` и др.) |
| Formatter (`F-*`) | 10 | Геометрия и формат вывода (`HODOR_PING`, `STRICT_JSON`, `MICRO_CLI`, `CRITICAL_ALERT` и др.) |
| Modifier (`M-*`) | 32 | Проверяемые политики исполнения (`M-SEC`, `M-QLT`, `M-FMT`, `M-DEV`, `M-OPS`, `M-AGT`, `M-DAT`, `M-INT`) |
| Profile (`PROFILE-*`) | 5 | Готовые композиции политик: `BITRIX24_ONPREM`, `N8N_PRODUCTION`, `K8S_HARDENED`, `SUPABASE`, `GITHUB_ACTIONS` |

## Быстрый старт (CLI)

```bash
# Установка в editable-режиме (или запуск напрямую через python -m)
pip install -e ".[dev]"

# Проверка схем, ссылочной целостности, секретов, drift и 100% покрытия кодов ошибок
overmind-registry validate --strict-tests

# Резолв стека с пошаговой трассировкой решений
overmind-registry resolve --unpack "G07 + P59 + E106 + F115" --profile N8N_PRODUCTION --task "Sync deals" --explain --json

# Компиляция готового runtime-промпта (xml_frontier с prefix-caching или compact_local для локальных моделей)
overmind-registry compile --unpack "G01 + P58 + E106 + F117" --task "Refactor MCP stack" --target xml_frontier
overmind-registry compile --unpack "G01 + P58 + E106 + F117" --task "Refactor MCP stack" --target compact_local

# Прогон интеграционных и unit-тестов
overmind-registry test --json
python -m pytest
```

Без установки пакета в `PATH` те же команды работают из корня репозитория через `python -m overmind_registry.cli ...` и `python -m overmind_registry.validate --strict-tests`.

## Lifecycle

- `active` — штатное использование
- `restricted` — authorized scope; без `AUTHORIZATION` (`owner`, `purpose`, `scope`) fail closed
- `deprecated` — устаревший алиас совместимости (редирект на `successor`)
- `legacy_only` — не выбирается без `COMPATIBILITY_MODE: true`

## Дорожная карта

| Релиз | Область | Статус |
|---:|---|---|
| 0 | M-таксономия, 24 модификатора, 3 профиля | done |
| 1 | Схема + миграция 102 сущностей | done |
| 2 | Gems G01–G21 | done |
| 3 | Gems G22–G42 | done |
| 4 | Processors P43–P72 | done |
| 5 | Processors P73–P102 | done |
| 6 | Compatibility + resolver | done |
| 7 | Profiles v2 + migration guide | done |

Пост-релизные этапы P0–P3 выполнены: пакет `overmind_registry`, 10 JSON-схем, 10-шаговый резолвер, `E-001..E-012`, `F-001..F-010`, домены `M-DAT`/`M-INT` (32 модификатора), профили `SUPABASE`/`GITHUB_ACTIONS` и мульти-таргетный компилятор промптов (`xml_frontier` / `compact_local` с prefix-caching и eval-тестами).

## Синтаксис

```text
[OVERMIND_INIT]:
  UNPACK G-007 + P-059 + E-008 + F-007
  // PROFILE: N8N_PRODUCTION
  // MODS: M-AGT-001, M-QLT-004
  // RUNTIME: language=ru; output=workflow_spec; side_effects=plan_only
  // TASK: Design idempotent Bitrix24-to-PostgreSQL deal import
  // CHAOS_SCALE: 0
  // ACTIVATE
```

## Инварианты

```text
Platform policy (L0 > L1 > L2) > M-SEC > M-QLT > F-* > M-FMT > GEM > E-* > M-* > PROCESSOR > defaults
```

- Processor, Formatter и `CHAOS_SCALE` не переопределяют `M-SEC` / `M-QLT` и барьеры `L0/L1`.
- Лимит стека: максимум `2 G, 1 P, 1 E, 1 F` (`STACK_LIMIT_EXCEEDED`).
- Неизвестный ID, конфликт, цикл, отсутствие авторизации -> fail closed.
- Side effects требуют explicit approval (`M-SEC-004`).

## Документация

- [docs/architecture.md](docs/architecture.md) — модель слоёв, приоритеты и restricted-гейт
- [docs/resolver-reference.md](docs/resolver-reference.md) — 10-шаговый алгоритм и 9 кодов ошибок
- [docs/catalog-reference.md](docs/catalog-reference.md) — автогенерируемый справочник всех 148 сущностей (`gen-docs`)
- [docs/migration-guide.md](docs/migration-guide.md) — миграция legacy-вызовов в формат v2
- [docs/adr-001-resolver-engine.md](docs/adr-001-resolver-engine.md) — ADR по движку резолвера
- [docs/p1-report.md](docs/p1-report.md) и [docs/p2-report.md](docs/p2-report.md) — отчёты о реализации P1 и P2
- [AGENTS.md](AGENTS.md) — инженерный гайд и команды проверки
