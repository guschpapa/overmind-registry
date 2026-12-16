# Архитектура

## Gem — функциональный модуль

```yaml
id: G-007
kind: functional_gem
purpose: Design n8n workflows with safeguards.
requires: [M-AGT-001, M-AGT-002, M-AGT-003, M-QLT-001]
validation: [workflow_has_entry_and_exit, idempotency_on_writes]
```

## Processor — когнитивный модуль

```yaml
reasoning_mode: [independent_hypotheses, consensus_score]
presentation_profile:
  language: technical_neutral
  stylistic_constraints: [no_character_imitation, evidence_first]
```

## Modifier — исполнимая политика

```yaml
id: M-SEC-004
priority: 900
effects:
  required: [Resolve target, Show payload, Await approval]
  prohibited: [Implicit execution]
```

## Приоритеты

| Приоритет | Слой |
|---:|---|
| 900 | M-SEC |
| 800 | M-QLT |
| 750 | M-OPS / M-AGT |
| 700 | F-* / M-FMT |
| 600 | M-DEV |
| 550 | E-* (Environments) |
| 400 | M-RUN |
| 200-340 | PROCESSOR |

## Restricted-гейт

```yaml
authorization:
  required: true
  must_include: [owner_authorization, lawful_purpose]
```

## Successors

- G-016 / G-024 / G-039 -> G-040
- G-041 -> G-003
- P-101 -> M-OPS-003
