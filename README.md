# Night Orchestrator Architecture

[Русский README](README.ru.md) · [Engineering portfolio](https://portfolio-systems-2026.hermannsaliter.chatgpt.site/en/#work)

A reference design for a background agent runner that saves its progress between iterations. It shows how a FastAPI service can control a separate Python worker without keeping an HTTP request open for the whole job.

| Component | What to look for |
| --- | --- |
| [FastAPI control API](reference/api/night_shift_api.py) | Start and stop write the desired state to a shared store. Separate endpoints read status and reports or accept metrics. |
| [Async worker](reference/runner/night_shift_daemon.py) | Each iteration loads a checkpoint, calls one agent step and saves updated context and counters. The worker records separate states for quota limits, rate limits and unexpected failures. |
| [Architecture diagram](diagrams/night-orchestrator-flow.mmd) | The design uses PostgreSQL to share settings and checkpoint data. The Python examples access storage through interfaces. |

The repository contains implementation sketches. Running the service requires a database adapter and an agent executor. The [runtime contract](docs/runtime-contract.md) describes the full target behavior, including budget enforcement and scheduled wake-up. The [architecture notes](docs/night-orchestrator-architecture.md) are in Russian.
