# Job Queue Engine

A small, persistent background job processing system built with Python's standard library.

## Features

- Submit jobs from a command line.
- Persist jobs in SQLite (no database server required).
- Run one or more worker threads.
- Priority-based job selection.
- Job states: `queued`, `running`, `completed`, `failed`.
- Retry failed jobs with configurable maximum attempts and exponential backoff.
- Schedule jobs to run in the future.
- Inspect individual jobs and queue statistics.
- Recover jobs left in `running` after a worker process exits unexpectedly.
- Unit tests using `unittest`.

## Requirements

- Python 3.10 or newer.
- No third-party packages.

## Windows setup

Open PowerShell in this folder:

```powershell
py --version
py -m unittest discover -s tests -v
```

## Quick start

Submit a job:

```powershell
py main.py submit --type uppercase --payload "hello from the queue"
```

Start two workers in a second terminal:

```powershell
py main.py worker --workers 2
```

In a third terminal, inspect the queue:

```powershell
py main.py list
py main.py stats
```

The worker terminal keeps running and polls for new jobs. Press `Ctrl+C` to stop it gracefully.

## Available demo handlers

| Handler | Example payload | Result |
|---|---|---|
| `uppercase` | `hello` | `HELLO` |
| `reverse` | `hello` | `olleh` |
| `word_count` | `hello world` | `2` |
| `sleep` | `{"seconds": 2, "text": "done"}` | Waits, then returns the text |
| `fail_once` | any text | Fails once, then succeeds on retry |

The `sleep` handler expects JSON. Example:

```powershell
py main.py submit --type sleep --payload '{"seconds": 3, "text": "finished"}'
```

## More commands

```powershell
# Higher priority numbers run first (default priority is 0)
py main.py submit --type reverse --payload "abcdef" --priority 10

# Retry policy: maximum total attempts, including the first attempt
py main.py submit --type fail_once --payload "retry demo" --max-attempts 3

# Schedule a job in the future (seconds from now)
py main.py submit --type uppercase --payload "later" --delay 15

# View all jobs
py main.py list

# Filter by state
py main.py list --status failed

# Inspect one job
py main.py show JOB_ID

# Manually retry a failed job
py main.py retry JOB_ID

# Queue statistics
py main.py stats
```

## Project structure

```text
job-queue-engine/
├── src/
│   ├── __init__.py
│   ├── database.py
│   ├── engine.py
│   ├── handlers.py
│   ├── models.py
│   └── worker.py
├── tests/
│   ├── __init__.py
│   └── test_engine.py
├── data/
│   └── .gitkeep
├── main.py
├── README.md
└── .gitignore
```

## Design notes

- SQLite is used as an embedded durable store. It is included with Python, so no server or package installation is needed.
- Workers claim jobs inside a short `BEGIN IMMEDIATE` transaction. This prevents two workers from claiming the same queued job.
- A job's `attempts` counter increments when a worker claims it.
- Failed jobs are re-queued with exponential backoff while attempts remain; otherwise they become `failed`.
- The database is stored at `data/jobs.db` relative to the project directory.
- A worker lease timeout recovers old `running` jobs when another worker starts. For production systems, lease renewal/heartbeats and idempotent handlers should be added.

## Important production considerations

This is an educational, portfolio-grade foundation, not a drop-in replacement for Redis Queue, Celery, or a managed message broker. Real production systems also need authentication, metrics, distributed tracing, lease heartbeats, dead-letter handling, payload limits, and idempotent job handlers.
