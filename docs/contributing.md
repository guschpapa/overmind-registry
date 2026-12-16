# Contributing

## Новая сущность

1. Уникальный ID по паттерну (`G-###`, `P-###`, `E-###`, `F-###`, `M-DOM-###`).
2. Обязательные поля по `registry/registry-schema.yaml` и соответствующей схеме в `schemas/*.schema.json`.
3. `status: proposed` до добавления positive + negative тестов.
4. `restricted` -> блок `authorization: {required: true}` + boundary-тест.
5. Legacy-алиас -> обновить `registry/legacy-migration-map.v1.yaml` (или `legacy_id`/`aliases` для `E-*`/`F-*`).
6. После правок каталогов перегенерировать справочник: `python -m overmind_registry.cli gen-docs`.

## Проверка перед коммитом

```bash
python -m ruff check overmind_registry tests
python -m overmind_registry.validate --strict-tests
python -m overmind_registry.cli test
python -m pytest
```

## Запреты

- Нет секретов/токенов в файлах (проверяется secret-guard в `validate`).
- Нет exploit-payload, инструкций обхода политик.
- Processor и Formatter не отменяют `M-SEC`/`M-QLT`/`M-FMT`.
- Нет `active` без positive + negative тестов и 100% покрытия кодов ошибок.
