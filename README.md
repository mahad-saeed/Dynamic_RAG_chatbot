# Dynamic RAG Chatbot — MySQL to ChromaDB Sync

A proof-of-concept RAG chatbot that keeps its vector database automatically
in sync with a MySQL source of truth. Unlike typical RAG systems that index
static files once, this system periodically detects new, updated, and
deleted records in MySQL and propagates those changes into ChromaDB — so
the chatbot always answers using current data.

Built as an audition project. Demonstrates a MySQL → ChromaDB sync pipeline
using an employee database as the sample dataset.

## Architecture

```
MySQL (employee_db)
   │  periodic poll (updated_at > last_sync_time)
   ▼
sync_engine.py ──► ChromaDB (upsert / delete)
   ▲
scheduler.py (runs sync_engine on an interval)

chatbot.py ──► retrieves from ChromaDB ──► Groq LLM ──► grounded answer
```

**Data model**: normalized MySQL schema — `departments`, `roles`,
`employees` (with a self-referencing `manager_id`). One employee row
(joined across all three tables) becomes one chunk in ChromaDB, keyed by
a deterministic ID (`employee_{id}`). This 1:1 mapping is what makes
incremental sync tractable — an update or delete always maps to exactly
one vector DB operation.

**Change detection**: every table has `created_at` / `updated_at`
(auto-updated by MySQL). Each sync cycle runs
`SELECT * FROM employees WHERE updated_at > last_sync_time`, which
captures both new and updated rows in a single query. `last_sync_time`
is tracked in a dedicated `sync_metadata` table, updated to the sync's
*start* time (not its end time) to avoid missing rows changed mid-sync.

**Deletes**: handled via soft-delete (`deleted_at` column) rather than
hard `DELETE`. This means deletes are just another kind of "update,"
caught by the same `updated_at` query — no separate delete-detection
mechanism needed. All read queries filter `WHERE deleted_at IS NULL`.

**Sync strategy**: simple interval-based polling (`while True` loop,
30s interval for demo purposes), not event-driven CDC. This was a
deliberate choice for a proof-of-concept: it's simple, easy to reason
about, and matches "periodically check the database" as scoped. A
production version handling higher write volume or requiring
near-real-time freshness would likely move to binlog-based CDC
(e.g. Debezium) instead of polling.

## Project structure

```
db/schema.sql          — table definitions
src/db.py               — shared MySQL connection
src/chunking.py          — shared chunk-building logic
src/ingest_baseline.py   — one-time full ingest (MySQL → ChromaDB)
src/sync_engine.py       — one sync cycle (detect changes, upsert/delete)
src/scheduler.py          — runs sync_engine on a loop
src/chatbot.py            — retrieval + Groq-based generation, CLI chat
scripts/seed_data.py       — generates fake employee data
scripts/delete_employee.py — simulates a delete (stands in for a real app's "remove employee" action)
scripts/check_chroma.py     — inspect a ChromaDB entry directly, for debugging/verification
```

## Setup

```bash
python -m venv venv
venv\Scripts\activate          # or source venv/bin/activate on Mac/Linux
pip install -r requirements.txt
```

Create `.env` (see `.env.example`) with your MySQL credentials and a
Groq API key.

Create the database and apply the schema:
```sql
CREATE DATABASE employee_db;
USE employee_db;
SOURCE db/schema.sql;
```

Seed sample data:
```bash
python scripts/seed_data.py
```

Run the baseline ingest (populates ChromaDB for the first time):
```bash
python src/ingest_baseline.py
```

## Running it

**Start the periodic sync** (leave running in its own terminal):
```bash
python src/scheduler.py
```

**Chat with the data**:
```bash
python src/chatbot.py
```

## Demo: proving the sync is live

With the scheduler running in one terminal, make a change in MySQL and
watch it propagate automatically — no manual re-ingest needed.

```sql
-- Update: change how an employee is described
UPDATE employees SET bio = 'Now leading the platform reliability team.'
WHERE employee_id = <id>;

-- New hire
INSERT INTO employees (first_name, last_name, email, hire_date, department_id, role_id, manager_id, bio)
VALUES ('Sara', 'Khan', 'sara.khan@company.com', CURDATE(), 1, 2, NULL,
        'Recently hired senior backend engineer.');

-- Delete (soft)
python scripts/delete_employee.py <id>
```

Within one sync interval (~30s), ask the chatbot about the same
employee — the answer reflects the change without any manual
re-ingestion step.

## Known limitations

- **Retrieval is semantic, not exact-match.** Queries that require exact
  structured lookups (e.g. "what does employee #2 do") aren't reliably
  answered — vector search returns semantically similar chunks, not ID
  matches, and the LLM can occasionally produce an ungrounded answer
  when given irrelevant context despite explicit grounding instructions.
  A production system would likely combine this with direct SQL lookups
  for exact-match queries, using RAG only for open-ended/semantic ones.
- **Polling, not CDC.** Sync latency is bounded by the poll interval,
  not instant. Fine at this scale; would need to move to binlog-based
  CDC for high write-volume or near-real-time requirements.
- **Single table.** The sync logic currently reacts to changes in
  `employees` directly; a change to a `department_name` or manager's
  name doesn't currently cascade to re-chunk employees who reference
  them. Worth flagging as a next iteration, not solved here.