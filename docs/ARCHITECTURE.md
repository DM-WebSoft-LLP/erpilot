# ERPilot architecture

ERPilot is a small, readable Python package. It has three clean layers between a
natural-language question and an answer, so each layer stays testable and the
data source is fully swappable.

```
erpilot/
  cli.py          # demo / ask / chat / connect entry points
  router.py       # question -> Intent -> skill -> Answer (+ table)
  engine.py       # MockEngine (stdlib routing) + ClaudeEngine (optional) + get_engine()
  prompts.py      # simplified reference prompts (see IP note)
  config.py       # defaults + file + env config; write_enabled=false by default
  store.py        # append query logs / drafted docs to out/ (gitignored)
  erp/
    client.py       # ERPClient interface (read-only)
    mock_client.py  # MockERPClient — bundled deterministic sample dataset
    frappe_client.py# FrappeERPClient — guarded requests-based ERPNext REST client
  skills/
    analytics.py  # overdue AR, top customers, low stock, slow-moving, sales MTD
    anomalies.py  # data-derived flags: overdue / low stock / margin / duplicates
    documents.py  # draft payment reminder + reorder list
    extract.py    # parse an order email -> PROPOSED Sales Order (never writes)
```

## The three layers

- **Engine (routing).** Turns a question into an `Intent` (a canonical skill
  name plus params like `days` or `limit`).
  - `MockEngine` — pure stdlib keyword/regex routing. Deterministic, offline,
    zero dependencies. Used for the demo, the tests, and offline operation.
  - `ClaudeEngine` — uses the Anthropic API when the SDK and `ANTHROPIC_API_KEY`
    are present; always falls back to the mock router so it never regresses.
  - `get_engine()` picks the best available engine and prints which is active.
- **Skills (computation).** Pure functions over an `ERPClient`. Every analytic
  is a real calculation over the data; every anomaly is derived from the data.
- **ERP client (data).** A thin, read-only interface.
  - `MockERPClient` — a bundled, deterministic sample dataset (a wholesale
    distributor on ERPNext). "Today" is pinned so results are reproducible.
  - `FrappeERPClient` — a guarded, `requests`-based ERPNext REST client
    (GET-only). Never imported at module load.

The `Router` ties them together and returns an `Answer` (printable text plus an
optional structured `(headers, rows)` table).

## Flow of a question

```
   "What's overdue?"                       order email text
          │                                      │
          ▼                                      ▼
   engine.route(q) ──► Intent(name, params)      │
          │                                      │
          ▼                                      ▼
   Router.run(intent) ─► skills.analytics / anomalies / documents / extract
          │                         (pure functions over ERPClient data)
          ▼
   Answer(text, table, structured) ─► printed  ─► optionally logged to out/
```

## Read-only by default

ERPilot never writes to your ERP in this reference:

- The `FrappeERPClient` issues **GET requests only**.
- `extract.parse_order_text` returns a **proposed** record and prints what it
  *would* create. `extract.propose_create` reports `performed: false`.
- Writing is gated behind `config.write_enabled` (default `false`) **and** an
  explicit confirmation, and even then v1 ships only a clearly-labeled stub.
  The production write-back-with-approvals path is not part of this public
  reference.

## What is not here

The production ERPilot from DM WebSoft adds a proprietary prompt, evaluation,
and governance layer (guard-railed intent routing, a write-action approval
policy, data-access controls, and answer-quality evals). See `prompts.py` for
the note, and the README for how to have it set up on top of your ERPNext/Odoo.
