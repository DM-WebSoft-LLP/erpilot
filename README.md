# ERPilot

> A free AI Pod by DMAI — the AI studio at DM WebSoft.

**Talk to your ERP. Instant answers, anomaly alerts, and drafted docs — on top of ERPNext.**

ERPilot is a free, self-hostable AI copilot for your ERP. Ask questions about
your business in plain language — *"what's overdue?"*, *"which SKUs are running
low?"*, *"top 5 customers by revenue?"* — and get real answers computed from
your data. It scans for anomalies (overdue receivables, low stock, thin or
negative margins, duplicate invoices), drafts documents (payment-reminder
emails, reorder lists), and turns a plain-text order email into a structured
record ready for review.

It targets open-source **ERPNext / Frappe** and is designed to generalize to
Odoo. It is **read-only by default** — any write action is gated behind explicit
config *and* confirmation. It runs end to end with **zero API keys** in a
deterministic mock mode, and connects to your real ERPNext when you add
credentials.

---

## 10-second quickstart (no keys, no dependencies)

You need Python 3.9+ — nothing else.

```bash
python3 -m erpilot demo
```

That runs a full copilot session against a bundled sample company's ERP data and
prints real analytics, an anomaly scan, a drafted reminder email, and a record
extracted from an order email. No API keys, no `pip install`, no network.

Other commands:

```bash
python3 -m erpilot ask "which SKUs are running low?"   # one-shot question
python3 -m erpilot chat                                 # interactive copilot
python3 -m erpilot connect                              # connection status / how to connect ERPNext
python3 -m erpilot --version
python3 tests/test_erpilot.py                           # run the test suite (stdlib only)
```

---

## Watch it work

This is the real, captured output of `python3 -m erpilot demo` (full transcript
in [`demos/sample-output/demo-transcript.txt`](demos/sample-output/demo-transcript.txt)).
Every number is computed from the bundled sample data.

**Ask — natural-language analytics:**

```
  Q: What are my overdue receivables right now?
     Overdue receivables: $35,680.00 across 6 invoice(s).

       Invoice        Customer                Outstanding  Due         Days overdue
       -------------  ----------------------  -----------  ----------  ------------
       INV-2026-0004  Bluejay Interiors       $15,600.00   2026-09-09  93
       INV-2026-0001  Harbourline Cafe Group  $4,200.00    2026-10-15  57
       INV-2026-0009  Meridian Pharmacy       $1,980.00    2026-10-28  44
       INV-2026-0002  Northwind Traders       $8,800.00    2026-10-31  41
       INV-2026-0007  Harbourline Cafe Group  $2,650.00    2026-11-19  22
       INV-2026-0005  Orchard Grocers         $2,450.00    2026-12-01  10

  Q: Who are my top 5 customers by revenue?
     Top 5 customers by billed revenue:

       #  Customer                Revenue     Invoices
       -  ----------------------  ----------  --------
       1  Bluejay Interiors       $15,600.00  1
       2  Northwind Traders       $12,900.00  2
       3  Harbourline Cafe Group  $9,500.00   2
       4  Vertex Manufacturing    $9,200.00   1
       5  Coastal Logistics       $6,700.00   1

  Q: Which SKUs are running low on stock?
     5 SKU(s) are at or below their reorder level:

       SKU      Item                       On hand  Reorder level  Shortfall
       -------  -------------------------  -------  -------------  ---------
       SKU-103  Reusable Steel Tumbler     5        25             20
       SKU-102  Single-Origin Beans 1kg    15       30             15
       SKU-106  Espresso Tamper 58mm       2        15             13
       SKU-100  Ceramic Pour-Over Dripper  8        20             12
       SKU-109  Knock Box Deluxe           18       20             2
```

**Flag anomalies — derived from the data, with severity:**

```
     Found 14 anomaly flag(s): 4 high, 8 medium, 2 low.

       Severity  Area          Finding
       --------  ------------  ----------------------------------------------------------------------------
       HIGH      margin        SKU-106 (Espresso Tamper 58mm) sells below cost: price $9.50 vs cost $11.00 ...
       HIGH      receivables   INV-2026-0004 (Bluejay Interiors) is 93 days overdue — $15,600.00 outstanding.
       HIGH      stock         SKU-106 (Espresso Tamper 58mm) is low: 2 on hand vs reorder level 15.
       MEDIUM    data_quality  Invoice number INV-2026-0009 appears 2 times — likely a duplicate entry ...
       MEDIUM    margin        SKU-105 (Paper Filters (100pk)) has a thin margin of 12.5% (below 15%).
       ...
```

**Draft docs — a reminder for the oldest unpaid invoice (real amount + customer):**

```
     Drafted a payment reminder for INV-2026-0004 (Bluejay Interiors, $15,600.00, 93 days overdue):

       To      : pay@bluejay.example
       Subject : Payment reminder: invoice INV-2026-0004 ($15,600.00, 93 days overdue)
       ----------------------------------------------------------
       Dear Bluejay Interiors,

       We hope you're well. Our records show invoice INV-2026-0004 for $15,600.00,
       due on 2026-09-09, is now 93 days past due.
       ...
```

**Extract records — a plain-text order email becomes a proposed Sales Order
(nothing is written):**

```
       Proposed Sales Order (NOT created — review first)
       ------------------------------------------------
       Customer : Harbourline Cafe Group
       Items    :
          12 x SKU-101  Cold Brew Concentrate 1L     @    $11.00  =    $132.00
           6 x SKU-102  Single-Origin Beans 1kg      @    $42.00  =    $252.00
           2 x SKU-106  Espresso Tamper 58mm         @     $9.50  =     $19.00
          10 x SKU-105  Paper Filters (100pk)        @     $2.40  =     $24.00
       ------------------------------------------------
       Total    : $427.00

       (Read-only: this is a PROPOSAL. Nothing was written to the ERP.)
```

Structured samples are committed too:
[`proposed-sales-order.json`](demos/sample-output/proposed-sales-order.json) and
[`anomalies.json`](demos/sample-output/anomalies.json).

---

## Connect your ERPNext

By default ERPilot uses the bundled sample dataset so you can try everything
offline. To point it at your own **ERPNext / Frappe** instance (read-only):

1. **Install the optional dependency:**
   ```bash
   pip install requests
   ```
2. **Create an API key/secret** in ERPNext: *User → API Access → Generate Keys*.
3. **Set your environment** (see [`.env.example`](.env.example)):
   ```bash
   export ERPNEXT_URL=https://erp.yourcompany.com
   export ERPNEXT_API_KEY=xxxx
   export ERPNEXT_API_SECRET=xxxx
   ```
4. **Verify the connection:**
   ```bash
   python3 -m erpilot connect
   python3 -m erpilot ask "what's overdue?"
   ```

ERPilot connects with **token auth** and issues **GET requests only** — it reads
Customer, Item/Bin, Sales Order, Sales Invoice, and Payment Entry. It never
modifies your ERP (see the safety box below).

Add `ANTHROPIC_API_KEY` and `pip install anthropic` to route questions with
Claude instead of the stdlib router. ERPilot prints which engine and which data
source are active at startup and always falls back to the mock if a key or SDK
is missing.

---

## Configure it

Defaults ship for a sample "Lumina Supply Co" company. Override them with an
`erpilot.config.json` in your working directory (copy
[`examples/erpilot.config.example.json`](examples/erpilot.config.example.json))
or with environment variables (`ERPILOT_COMPANY_NAME`, `ERPILOT_CURRENCY`,
`ERPNEXT_URL`, `ERPNEXT_API_KEY`, `ERPNEXT_API_SECRET`).

```json
{
  "company_name": "Your Company",
  "currency": "USD",
  "unpaid_threshold_days": 30,
  "slow_moving_days": 90,
  "low_margin_pct": 15.0,
  "write_enabled": false
}
```

---

## Features

| Capability | In this free reference | Roadmap |
| --- | --- | --- |
| **Ask** — natural-language questions over your ERP data | ✅ | Follow-up/context, saved views |
| **Analyze** — overdue AR, top customers, low stock, slow-moving, sales MTD, unpaid aging | ✅ | Trends, forecasts, custom metrics |
| **Flag anomalies** — overdue, low stock, thin/negative margin, duplicate invoices (with severity) | ✅ | Configurable rules, scheduled digests |
| **Draft docs** — payment-reminder emails, reorder lists | ✅ | Statements, PO drafts, dunning sequences |
| **Extract records** — order email → proposed Sales Order | ✅ | Write-back **with approvals** |
| Data source | MockERPClient (stdlib) or ERPNext (read-only) | Odoo connector, multi-company |
| Routing | MockEngine (stdlib) or Claude | Proprietary guard-railed routing + evals |

---

## What it does / does NOT do

**It does:**
- Answer natural-language analytics questions with real numbers from your data.
- Detect anomalies derived from the data (not canned strings), with severity.
- Draft payment reminders and reorder lists you can review and send yourself.
- Propose structured records (e.g. a Sales Order) extracted from free text.
- Run read-only by default, free and self-hosted, with zero keys in mock mode.

**It does NOT:**
- Write to your ERP without an explicit opt-in. Writing requires
  `write_enabled: true` **and** a confirmation, and in v1 is only a clearly
  labeled stub — the production write-back-with-approvals path is not here.
- Replace your accountant or controller, or give audited financial advice.
- Ship the production prompt / evaluation / governance layer. That is
  **proprietary to DM WebSoft** and intentionally not part of this public
  reference. The prompts here (`erpilot/prompts.py`) are simplified on purpose.

---

## Book an ERP consult

DM WebSoft implements and customizes **ERPNext / Odoo** — and adds this AI layer
on top: hosted, governed, connected to your data, and tuned to your workflows.
Book an ERP consult → **[dmwebsoft.com](https://www.dmwebsoft.com)**.

📞 **Talk to us:** ✉️ [bhargav@dmwebsoft.com](mailto:bhargav@dmwebsoft.com)  ·  💬 WhatsApp [+91 97128 00450](https://wa.me/919712800450)

---

Built by DMAI — the AI studio at DM WebSoft.
