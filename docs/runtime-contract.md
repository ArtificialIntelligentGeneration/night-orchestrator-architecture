# Runtime Contract

Этот контракт описывает минимальную поверхность Night Orchestrator между UI,
API, БД и daemon.

## API

### `POST /night-shift/start`

Request:

```json
{
  "goal": "Ship a validated MVP overnight",
  "model": "fast-default",
  "budget_cap": 10.0,
  "rate_limit": 60
}
```

Effect:

- `night_shift_status = running`
- `night_shift_goal = <goal>`
- `night_shift_model = <model>`
- optional budget/rate settings saved

Response:

```json
{ "status": "running" }
```

### `POST /night-shift/stop`

Effect:

- `night_shift_status = stopped`

Response:

```json
{ "status": "stopped" }
```

### `GET /night-shift/status`

Response:

```json
{
  "status": "running",
  "updated_at": "2026-07-03T10:00:00Z"
}
```

### `POST /night-shift/metrics`

Request:

```json
{
  "status": "running",
  "active_task_id": "task-42",
  "tasks_completed": 12,
  "tokens_burned": 184000,
  "budget_spent": 3.72,
  "last_error": null
}
```

Effect:

- persist latest metrics;
- optionally broadcast to UI via WebSocket/SSE.

### `GET /night-shift/report`

Response:

```json
{
  "report_markdown": "## Morning report...",
  "updated_at": "2026-07-03T06:30:00Z"
}
```

## Database Keys

Minimal key-value settings:

| Key | Meaning |
| --- | --- |
| `night_shift_status` | `stopped`, `running`, `sleeping_quota`, `sleeping_rate_limit`, `error` |
| `night_shift_goal` | current user goal |
| `night_shift_model` | selected model class |
| `night_shift_budget_cap` | max budget for this session |
| `night_shift_rate_limit` | request limit |
| `morning_report` | final markdown report |

Durable state fields:

| Field | Meaning |
| --- | --- |
| `session_id` | singleton or per-user/per-project id |
| `active_goal_id` | current top-level goal |
| `active_task_id` | current task cursor |
| `context_json` | compact resumable context |
| `iterations_completed` | execution counter |
| `tokens_burned` | token counter |
| `budget_spent` | approximate spend |
| `last_error` | latest recoverable error |
| `next_wake_at` | scheduled wake after quota/rate sleep |
| `updated_at` | state freshness |

## Runner Rules

1. Execute one bounded iteration at a time.
2. Persist state after every iteration.
3. Enforce budget/rate limits inside runner.
4. Treat API status as desired state, not as in-memory truth.
5. Generate morning report on stop or scheduled closeout.
6. Never depend on a markdown journal for recovery.

## UI Rules

1. UI may start/stop and display metrics.
2. UI must not be the only place enforcing budget.
3. UI auth token must come from normal auth/session flow, not a hardcoded value.
4. UI should show sleep/error states explicitly.
