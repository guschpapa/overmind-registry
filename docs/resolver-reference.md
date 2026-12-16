# Resolver Reference

## Алгоритм (10 шагов)

1. **Parse** — извлечение `UNPACK` (`G*`, `P*`, `E*`, `F*`), `ENV`, `FORMAT`, `PROFILE`, `MODS`, `RUNTIME`, `TASK`, `CHAOS_SCALE`, `AUTHORIZATION`, `COMPATIBILITY_MODE`.
2. **Normalize & Stack Limits** — нормализация legacy ID и алиасов (`G07 -> G-007`, `P59 -> P-059`, `E103..E110 -> E-005..E-012`, `F111/F115..F118/F120 -> F-001/007/006/008..010`); проверка лимитов стека (`2 G, 1 P, 1 E, 1 F` -> `STACK_LIMIT_EXCEEDED`) и существования ID (`UNKNOWN_ID`).
3. **Expand Profile** — `PROFILE-*` (по `id` или `name`) -> список `M-*` + дедупликация с `MODS` (`PROFILE_NOT_FOUND` при отсутствии).
4. **Expand Requires** — 3-цветный DFS по `requires` для `G-*`, `E-*`, `F-*` (`maps_to_modifier`) и `M-*`, с трассировкой цикла (`CIRCULAR_REQUIRES`).
5. **Scope & Validate Status** — проверка `excluded_tasks` (`SCOPE_MISMATCH`), `restricted` без `AUTHORIZATION` (`RESTRICTED_NO_AUTH`), `legacy_only`/`deprecated` без `COMPATIBILITY_MODE` (`LEGACY_NOT_COMPATIBLE` + `successor`).
6. **Check Conflicts** — симметричная проверка `modifier_conflict_pairs` (`DECLARED_CONFLICT`).
7. **Sort by Priority** — детерминированная сортировка `(schema_layer_rank, -priority, id)`.
8. **Apply** — `platform_policy (L0/L1/L2) > M-SEC > M-QLT > F-* > M-FMT > GEM > E-* > other M-* > PROCESSOR` + сбор `collision_warnings`.
9. **Execute / Compile** — применение `RUNTIME` без отмены `M-SEC-004`/`M-QLT-004` и сборка `ExecutionPlan` / `compile_prompt`.
10. **Verify** — пост-валидаторы; нарушение инвариантов -> `VALIDATION_FAILED`, успех -> `resolved`.

## Коды ошибок

| Код | Причина |
|---|---|
| `UNKNOWN_ID` | ID не найден в реестре |
| `CIRCULAR_REQUIRES` | Цикл в графе `requires` или редиректах |
| `DECLARED_CONFLICT` | Конфликт между модификаторами |
| `RESTRICTED_NO_AUTH` | Restricted-сущность без валидной `AUTHORIZATION` |
| `LEGACY_NOT_COMPATIBLE` | `legacy_only` или `deprecated` без `COMPATIBILITY_MODE` |
| `VALIDATION_FAILED` | Пост-валидатор не прошёл |
| `PROFILE_NOT_FOUND` | Профиль не найден в `modifier-profiles` |
| `SCOPE_MISMATCH` | Задача попадает в `excluded_tasks` выбранного Gem |
| `STACK_LIMIT_EXCEEDED` | Превышен лимит стека (макс. `2 G, 1 P, 1 E, 1 F`) |
