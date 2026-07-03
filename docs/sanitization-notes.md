# Sanitization Notes

This repository is a cleaned architecture package, not a dump of the source
workspace.

Removed before publishing:

- local absolute machine paths;
- `.env` files and secret material;
- SQLite/test databases;
- logs and handoff notes;
- private chat references;
- product-specific backlog unrelated to Night Orchestrator;
- UI code containing demo hardcoded auth values;
- personal names and local infrastructure identifiers.

What remains:

- architectural explanation;
- runtime/API contract;
- state machine;
- safe reference implementation sketches;
- Mermaid flow diagram.

Before every push, run a local scan for:

- secrets and token-like values;
- local absolute paths;
- personal names, handles, ids, and private chat references;
- hardcoded auth values.

Expected result: no sensitive matches.
