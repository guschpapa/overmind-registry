# Resolver Reference

## Алгоритм (10 шагов)

1. Parse — UNPACK, PROFILE, MODS, RUNTIME, TASK, CHAOS_SCALE.
2. Normalize — legacy IDs через migration map.
3. Expand profile — PROFILE-* -> M-*.
4. Expand requires — рекурсивно.
5. Validate status — restricted без authorization -> reject.
6. Check conflicts — declared conflict -> reject.
7. Sort by priority.
8. Apply — platform -> M-SEC -> M-QLT -> M-FMT -> Gem -> M-* -> Processor.
9. Execute — с эффективными политиками.
10. Verify — валидаторы; успех -> complete.

## Коды ошибок

| Код | Причина |
|---|---|
| UNKNOWN_ID | ID не найден |
| CIRCULAR_REQUIRES | Цикл в requires |
| DECLARED_CONFLICT | Конфликт |
| RESTRICTED_NO_AUTH | Restricted без authorization |
| LEGACY_NOT_COMPATIBLE | legacy_only без compatibility_mode |
| VALIDATION_FAILED | Валидатор не прошел |
| PROFILE_NOT_FOUND | Профиль не найден в modifier-profiles |
| SCOPE_MISMATCH | Задача попадает в excluded_tasks выбранного Gem |
| STACK_LIMIT_EXCEEDED | Превышен лимит стека (макс. 2 G, 1 P, 1 E, 1 F) |
