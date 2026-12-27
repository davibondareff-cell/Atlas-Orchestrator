# Task board

Actual tasks and states are maintained in queue.json. Run:
```
python -m atlas_orchestrator status
```

The board separates the orchestration foundation, desktop validation, product
architecture, application implementation, audiovisual-tool evaluation,
integration, end-to-end pipeline and release audit. Work is gated by explicit
dependencies; no task is considered done solely because it has been planned.
