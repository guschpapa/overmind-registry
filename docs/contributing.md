# Contributing

## Новая сущность

1. Уникальный ID по паттерну (G-###, P-###, M-DOM-###).
2. Обязательные поля по registry/registry-schema.yaml.
3. status: proposed до positive + negative тестов.
4. Restricted -> authorization блок + boundary-тест.
5. Legacy-алиас -> обновить legacy-migration-map.

## Запреты

- Нет секретов/токенов в файлах.
- Нет exploit-payload, инструкций обхода политик.
- Processor не отменяет M-SEC/M-QLT/M-FMT.
- Нет active без positive + negative тестов.
