# Night Orchestrator Architecture

## 1. Задача

Ночной оркестратор нужен, чтобы агентная система могла работать длинными
автономными циклами: брать цель, раскладывать ее на задачи, выполнять итерации,
писать прогресс, переживать квоты/ошибки/рестарты и утром отдавать понятный
handoff.

Первый прототип часто выглядит как bash-скрипт:

```text
while true:
  run orchestrator prompt
  sleep/restart on failure
```

Такой скрипт полезен для discovery, но плохо подходит для продукта: им трудно
управлять из UI, он плохо хранит state, не дает нормального статуса и легко
теряет контекст при ошибках.

## 2. Целевая форма

Night Orchestrator разделяется на два слоя:

1. **Control plane** - API и UI, где пользователь задает цель, лимит бюджета,
   rate limit, модель и команды `start/stop/status`.
2. **Execution plane** - daemon/runner, который в фоне читает состояние,
   запускает агентные итерации, сохраняет прогресс и генерирует morning report.

Главный принцип: API не выполняет долгую работу синхронно. API только меняет
желаемое состояние. Runner сам подхватывает это состояние и работает независимо.

## 3. Компоненты

### FastAPI API

Минимальный набор endpoint-ов:

- `POST /night-shift/start` - сохранить цель, модель, бюджет/лимиты и перевести
  status в `running`.
- `POST /night-shift/stop` - перевести status в `stopped`.
- `GET /night-shift/status` - вернуть текущий status.
- `POST /night-shift/metrics` - принять/передать текущие метрики.
- `GET /night-shift/report` - вернуть утренний markdown-отчет.

API должен быть stateless. Он не должен держать runtime state в памяти процесса,
потому что процесс может перезапуститься, а runner может жить отдельно.

### Shared Database

На первом этапе достаточно PostgreSQL:

- API уже умеет писать в БД.
- Runner уже умеет читать из БД.
- Состояние переживает рестарты.
- Не появляется новая инфраструктура.

Базовая модель:

- `SystemSetting` для простых ключей: status, goal, model, budget, rate limit,
  morning report.
- `NightShiftState` для долгого state: активный epic/task, cursor, serialized
  context, counters, last error.

### Runner / Daemon

Runner держит бесконечный `asyncio` loop:

1. Прочитать `night_shift_status`.
2. Если status не `running`, спать `poll_interval`.
3. Если status `running`, загрузить persisted state.
4. Выполнить одну bounded итерацию оркестратора.
5. Сохранить state и метрики.
6. При quota/budget/rate-limit проблемах перевести status в `sleeping_*`.
7. При stop/signal корректно завершиться и записать morning report.

Итерация должна быть ограниченной, а не бесконечной внутри себя. Это упрощает
retry, observability и остановку.

## 4. State Machine

Рекомендуемый набор статусов:

- `stopped` - daemon не выполняет агентные итерации.
- `running` - daemon активно выполняет bounded итерации.
- `sleeping_quota` - выполнение поставлено на паузу из-за квоты или баланса.
- `sleeping_rate_limit` - выполнение ждет окна rate limit.
- `error` - системная ошибка, нужна диагностика.

Переходы:

```text
stopped -> running            user start
running -> stopped            user stop
running -> sleeping_quota     quota/budget exhausted
running -> sleeping_rate_limit rate limit window exhausted
sleeping_* -> running         quota/rate window restored
running -> error              unrecoverable infrastructure error
error -> stopped              user/admin acknowledge
```

## 5. Graceful Sleep/Wake

Ключевая фича ночного режима - не "никогда не падать", а корректно засыпать и
просыпаться.

Перед sleep daemon сохраняет:

- id текущей цели/эпика/задачи;
- cursor внутри pipeline;
- compact context;
- счетчики токенов/стоимости;
- последнюю ошибку;
- timestamp следующей попытки.

После wake daemon читает state из БД и продолжает с последней безопасной точки.
Markdown-журнал может остаться человекочитаемым артефактом, но не должен быть
единственным source of truth для восстановления.

## 6. Budget And Safety

Ночной режим обязательно должен иметь экономические предохранители:

- `budget_cap` на сессию;
- `rate_limit` на provider/model;
- счетчики токенов и примерной стоимости;
- stop/sleep при превышении лимитов;
- уведомление пользователю при sleep/error.

Важно: budget enforcement должен жить на стороне runner, а не только в UI. UI
может ошибиться, но daemon обязан сам остановиться.

## 7. Observability

Минимальный набор метрик:

- status;
- active goal/task;
- iterations completed;
- tasks completed;
- tokens burned;
- budget spent;
- last error;
- updated_at.

Для UI можно стримить метрики через WebSocket или Server-Sent Events. Для первого
варианта достаточно периодического polling-а из API, но streaming быстрее дает
ощущение живой системы.

## 8. Morning Report

При остановке или завершении ночного окна daemon генерирует markdown-отчет:

- что было сделано;
- какие задачи завершены;
- где были ошибки;
- сколько потрачено токенов/денег;
- что нужно решить человеку утром;
- ссылки на артефакты/PR/логи.

Отчет хранится в БД и доступен через `GET /night-shift/report`.

## 9. Почему не Redis на первом шаге

Redis или queue broker полезны позже, когда нужны:

- высокая частота событий;
- fan-out на много worker-ов;
- гарантированная доставка задач;
- distributed locks.

Но первый архитектурный шаг проще и надежнее сделать через PostgreSQL, потому
что это уже общий state layer. Чем меньше инфраструктуры, тем меньше ночных
точек отказа.

## 10. Следующий production contour

Когда базовый daemon стабилен, следующий слой:

- per-user/per-project sessions вместо singleton;
- distributed lock на одну активную сессию;
- durable task queue;
- idempotent execution steps;
- structured event log;
- отдельный notification adapter;
- audit trail для budget и tool calls.
