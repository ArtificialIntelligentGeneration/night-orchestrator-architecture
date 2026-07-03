# Night Orchestrator Architecture

Санитизированный архитектурный пакет по Night Orchestrator / Night Shift Mode.

Репозиторий сфокусирован на одном вопросе: как превратить одноразовый ночной
скрипт в управляемый, наблюдаемый и восстанавливаемый фоновый оркестратор.

## Что внутри

- `docs/night-orchestrator-architecture.md` - основной архитектурный документ.
- `docs/runtime-contract.md` - контракт API, состояния, метрик и отчетов.
- `diagrams/night-orchestrator-flow.mmd` - Mermaid-диаграмма потока.
- `reference/api/night_shift_api.py` - безопасный reference-код FastAPI слоя.
- `reference/runner/night_shift_daemon.py` - безопасный reference-код daemon слоя.
- `docs/sanitization-notes.md` - что было удалено перед публикацией.

## Главная идея

Night Orchestrator состоит из двух процессов:

1. API/control plane принимает команды `start`, `stop`, `status`, настройки цели,
   бюджета и лимитов.
2. Runner/data plane держит автономный цикл, читает желаемое состояние из БД,
   выполняет итерации агентов и сохраняет state так, чтобы ночью можно было
   засыпать, просыпаться и продолжать без потери контекста.

Межпроцессная связь намеренно простая: общая PostgreSQL-таблица настроек и
состояния. Redis, очереди и event bus можно добавить позже, когда появится
реальная нагрузка, но для первого production-ready контура БД достаточно.

## Что здесь не публикуется

- секреты, токены, `.env`;
- логи и SQLite/тестовые базы;
- персональные пути локальной машины;
- исходный продукт целиком;
- приватные сообщения или handoff-заметки.

## Быстрое чтение

Начать лучше с:

1. `docs/night-orchestrator-architecture.md`
2. `docs/runtime-contract.md`
3. `reference/runner/night_shift_daemon.py`
