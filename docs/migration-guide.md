# Migration Guide: Legacy G/P to Registry v2

## Зачем мигрировать

Legacy-формат G07 + P59 работает, но не машиночитаем: нет scope, зависимостей, конфликтов, валидаторов и lifecycle-статусов. Registry v2 превращает каждый вызов в проверяемый контракт с fail-closed-семантикой.

## Быстрая замена

```text
# Было:
[OVERMIND_INIT]: UNPACK G07 + P59 // TASK: ... // CHAOS_SCALE: 0 // ACTIVATE

# Стало:
[OVERMIND_INIT]:
  UNPACK G-007 + P-059
  // PROFILE: N8N_PRODUCTION
  // TASK: ...
  // CHAOS_SCALE: 0
  // ACTIVATE
```

## Ключевые переименования Gems

| Legacy | v2 | Что изменилось |
|---|---|---|
| G01 CODE_MONOLITH | G-001 | Без изменений |
| G02 SHANNON_COMPRESSOR | G-002 INFORMATION_DENSITY_FILTER | Нейтральное имя |
| G06 STEALTH_TUNNEL | G-006 RESILIENT_TRANSPORT_ARCHITECTURE | Restricted; только lawful/defensive |
| G07 N8N_ORCHESTRATOR | G-007 | Без изменений |
| G10 ADVERSARIAL_SHADOW | G-010 AUTHORIZED_RED_TEAM | Restricted; defensive-only |
| G15 PERIPHERY_EMULATOR | G-015 DEVICE_PROTOCOL_DIAGNOSTICS | Restricted; диагностика, без attack payloads |
| G21 BRUTAL_TRUTH_REASONER | G-021 DECISIVE_RISK_ASSESSMENT | Evidence-first, без persona |
| G32 PATHOGEN_BIO_SCANNER | G-032 HEALTH_INFO_TRIAGE_STRUCTURE | Restricted; non-diagnostic |
| G38 SEMANTIC_BLACK_HOLE | G-038 EXECUTIVE_COMPRESSION | Без потери критических ограничений |
| G40 ISOLATED_BREAKPOINT | G-040 EMERGENCY_RECOVERY_PROTOCOL | Active; successor для G-016/024/039 |
| G42 MONOLITH_HYPER_MERGE | G-042 DIRECT_EXECUTION_BRIEF | Commands как proposals, не как исполнение |

Полная таблица — registry/legacy-migration-map.v1.yaml (102 сущности).

## Ключевые переименования Processors

| Legacy | v2 | Статус |
|---|---|---|
| P44 SHODAN | P-044 RUTHLESS_TECHNICAL_AUDIT | active |
| P48 Jinx | P-048 LATERAL_IDEATION | active |
| P50 Deadpool | P-050 PLAIN_LANGUAGE_EXPLAINER | active |
| P51 Rorschach | P-051 MAX_COMPRESSION | active |
| P54 Hannibal Lecter | P-054 NEGOTIATION_ANALYSIS | active |
| P56 Goblin | P-056 INFRA_COST_CUT | active |
| P58 Mordin Solus | P-058 RAPID_REFACTOR | active |
| P59 Legion | P-059 CONSENSUS_SWARM | active |
| P66 G-Man | P-066 CONTEXT_HINT_REVIEW | active |
| P69 Mr. House | P-069 RBAC_HIERARCHY_BUILD | active |
| P71 Kratos | P-071 DEPENDENCY_CUT | active |
| P79 Bane | P-079 SECURITY_POLICY_AUTHOR | active |
| P81 Tony Stark | P-081 FAST_PROTOTYPE_COMPOSE | active |
| P82 Dr. House | P-082 LOGIC_BUG_ISOLATION | active |
| P83 Sherlock Holmes | P-083 RAPID_FORENSIC_DEDUCTION | active |
| P84 Walter White | P-084 RELEASE_GATEKEEPER | active |
| P90 Rick Sanchez | P-090 INFRA_BREAKTHROUGH_IDEATION | active |
| P95 Uncle Iroh | P-095 CALM_DEBUG_COACH | active |
| P99 Mad Hatter | P-099 FUZZ_DATA_GENERATION | active |
| P100 Dracula | P-100 IAM_ACL_LOCK | active |
| P102 Doctor Livsey | P-102 CRISIS_MANAGEMENT_COACH | active |

## Deprecated -> Successor

```text
G-016 OPERATIONAL_TIMEBOX       -> G-040 EMERGENCY_RECOVERY_PROTOCOL
G-024 CONSTRAINT_EXECUTION_FOCUS -> G-040 EMERGENCY_RECOVERY_PROTOCOL
G-039 TASK_FOCUS_MONITOR        -> G-040 EMERGENCY_RECOVERY_PROTOCOL
G-041 PARADOX_ANTIPATTERN_REVIEW -> G-003 ADVERSARIAL_REVIEW
P-053 FATIGUE_OVERLOAD_INDICATOR -> G-040 EMERGENCY_RECOVERY_PROTOCOL
P-101 MINIMAL_KEEP_ALIVE_PING   -> M-OPS-003 OBSERVABILITY_BASELINE
```

Deprecated-сущности работают через COMPATIBILITY_MODE: true, но новые вызовы должны использовать successor.

## Legacy_only (13 Processors)

P-043, P-045, P-046, P-047, P-052, P-055, P-063, P-067, P-072, P-076, P-091, P-092, P-093 — доступны только через COMPATIBILITY_MODE: true. Полезные эвристики из них перенесены в active-Processors.

## Restricted (14 Gems + 3 Processors)

Требуют поле AUTHORIZATION с owner, purpose, scope:

```text
[OVERMIND_INIT]:
  UNPACK G-010 + P-044
  // AUTHORIZATION: {owner: "mycompany", purpose: "defensive audit", scope: "web-app-v2"}
  // TASK: ...
  // ACTIVATE
```

Без AUTHORIZATION -> RESTRICTED_NO_AUTH, fail closed.

## Пошаговая миграция workflow

1. Инвентаризация: найти все legacy-вызовы в n8n, скриптах, промптах.
2. Заменить ID на v2-формат через migration map.
3. Добавить PROFILE для доменных задач.
4. Добавить AUTHORIZATION для restricted-сущностей.
5. Заменить deprecated-вызовы на successors.
6. Прогнать integration tests из resolver-integration-tests.yaml.
7. Отключить COMPATIBILITY_MODE после полного перехода.

## Что НЕ изменилось

- Синтаксис [OVERMIND_INIT] — обратно совместим.
- CHAOS_SCALE 0-3 — семантика без изменений.
- TASK — свободный текст.
- Fail-closed-поведение — было и осталось.
