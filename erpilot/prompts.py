"""Reference prompts for ERPilot.

-----------------------------------------------------------------------------
IP NOTE
-----------------------------------------------------------------------------
These are SIMPLIFIED reference prompts, published so this open-source project
runs end to end and is easy to read. They are good enough to route a question
to the right skill and phrase an answer — not a production chain.

DM WebSoft's production ERPilot uses a PROPRIETARY prompt, evaluation, and
governance layer (intent routing with guardrails, write-action approval policy,
data-access controls, and answer-quality evals) that is NOT included in this
public reference. For the production-grade copilot set up, hosted, and governed
on top of your ERPNext / Odoo, see https://www.dmwebsoft.com
-----------------------------------------------------------------------------
"""
from __future__ import annotations

# Canonical intents the router understands. Kept in one place so the MockEngine
# and the (optional) ClaudeEngine agree.
INTENTS = [
    "overdue_receivables",   # overdue AR / money owed past due
    "top_customers",         # top customers by revenue
    "low_stock",             # SKUs at/below reorder level
    "slow_moving",           # SKUs not selling
    "unpaid_invoices",       # unpaid invoices older than N days
    "sales_this_month",      # invoiced sales this month
    "anomalies",             # scan for data/business anomalies
    "draft_reminder",        # draft a payment-reminder email
    "reorder_list",          # draft a reorder suggestion
    "extract_order",         # parse an order email into a proposed record
    "help",                  # list what ERPilot can do
]

# System prompt used by ClaudeEngine. Deliberately plain.
SYSTEM_PROMPT = """You are ERPilot, a concise, trustworthy copilot for the ERP \
of {company_name}. You answer questions over the company's ERP data (customers, \
items/stock, sales orders, invoices, payments).

Rules:
- You are READ-ONLY. Never claim to have changed, created, or sent anything.
- Be precise with numbers and cite the records (invoice numbers, SKUs).
- Keep answers short and businesslike. No hype.
"""

# Routing prompt: classify a question into one canonical intent + params.
ROUTER_PROMPT = """Classify the user's ERP question into exactly one intent and \
return STRICT JSON (no prose):

{{
  "intent": "one of: {intents}",
  "days": <integer or null>,     // for unpaid_invoices / slow_moving windows
  "limit": <integer or null>,    // for top_customers
  "invoice_no": <string or null> // for draft_reminder, if a specific invoice
}}

Question:
\"\"\"{question}\"\"\"
"""

# Answer-phrasing prompt (optional): turn computed facts into one tidy sentence.
ANSWER_PROMPT = """Given these computed facts (already correct), write ONE short, \
plain business sentence summarising the answer. Do not invent numbers.

Facts: {facts}
"""
