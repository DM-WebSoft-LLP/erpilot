"""Command-line interface for ERPilot.

Subcommands: demo, ask, chat, connect, plus --version.
Everything runs on bare stdlib Python 3.9+ in mock mode (zero keys, zero deps).
"""
from __future__ import annotations

import argparse
import sys

from erpilot import __version__
from erpilot.config import load_config
from erpilot.engine import MockEngine, get_engine
from erpilot.erp import get_client
from erpilot.erp.mock_client import MockERPClient
from erpilot.engine import Intent
from erpilot.router import Router
from erpilot import store

_RULE = "=" * 70

# A realistic order email for the demo's extraction step.
DEMO_ORDER_EMAIL = (
    "From: Harbourline Cafe Group\n"
    "Hi team, could we please get our usual top-up:\n"
    "  12 x Cold Brew Concentrate 1L\n"
    "  6 Single-Origin Beans 1kg\n"
    "  2 x Espresso Tamper 58mm\n"
    "  10 Paper Filters (100pk)\n"
    "Thanks!"
)

# The scripted question sequence for `demo` (all answered from sample data).
DEMO_QUESTIONS = [
    "What are my overdue receivables right now?",
    "Who are my top 5 customers by revenue?",
    "Which SKUs are running low on stock?",
    "What inventory is slow-moving?",
    "How are sales this month?",
]


def _print_answer(router: Router, question: str) -> None:
    print(f"  Q: {question}")
    answer = router.answer(question)
    for line in answer.render().splitlines():
        print(f"     {line}" if line else "")
    print()


def cmd_demo(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    client = MockERPClient()
    engine = MockEngine(config)
    router = Router(client, engine, config)

    print(_RULE)
    print(f"  ERPilot demo  —  {config['company_name']} (on ERPNext)")
    print(f"  Engine: {engine.name} (deterministic, zero API keys)")
    print(f"  Data  : {client.name} (bundled sample dataset, as of {client.as_of()})")
    print(_RULE)
    print()
    print("  Ask ERPilot anything about your ERP data. Read-only by default.")
    print()

    for question in DEMO_QUESTIONS:
        _print_answer(router, question)

    # Anomalies summary.
    print(_RULE)
    print("  Anomaly scan")
    print(_RULE)
    print()
    anomaly_answer = router.run(Intent("anomalies"))
    for line in anomaly_answer.render().splitlines():
        print(f"     {line}" if line else "")
    print()

    # Drafted payment reminder (oldest unpaid invoice).
    print(_RULE)
    print("  Drafted document — payment reminder (oldest unpaid invoice)")
    print(_RULE)
    print()
    reminder = router.run(Intent("draft_reminder"))
    for line in reminder.render().splitlines():
        print(f"     {line}" if line else "")
    print()

    # Record extraction from a plain-text order email.
    print(_RULE)
    print("  Record extraction — plain-text order email -> proposed Sales Order")
    print(_RULE)
    print()
    print("  Incoming email:")
    for line in DEMO_ORDER_EMAIL.splitlines():
        print(f"     | {line}")
    print()
    extraction = router.run(Intent("extract_order"), payload=DEMO_ORDER_EMAIL)
    for line in extraction.render().splitlines():
        print(f"     {line}" if line else "")
    print()

    print(_RULE)
    print("  ERPilot by DMAI — the AI studio at DM WebSoft.  https://www.dmwebsoft.com")
    print(_RULE)
    return 0


def cmd_ask(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    client = get_client(config)
    engine = get_engine(config)
    router = Router(client, engine, config)

    question = args.question
    answer = router.answer(question, payload=args.text or "")
    print()
    print(answer.render())
    print()
    try:
        store.log_query(question, answer, base_dir=args.out_dir)
    except OSError:  # pragma: no cover - defensive
        pass
    return 0


def cmd_chat(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    client = get_client(config)
    engine = get_engine(config)
    router = Router(client, engine, config)

    print()
    print(f"ERPilot — copilot for {config['company_name']} (read-only).")
    print("Ask about receivables, stock, customers, sales, or anomalies.")
    print("Type 'help' for examples, or an empty line / Ctrl-C to exit.")
    print()
    try:
        while True:
            try:
                question = input("you > ").strip()
            except EOFError:
                break
            if not question:
                break
            answer = router.answer(question)
            print()
            for line in answer.render().splitlines():
                print(f"  {line}" if line else "")
            print()
            try:
                store.log_query(question, answer, base_dir=args.out_dir)
            except OSError:  # pragma: no cover
                pass
    except KeyboardInterrupt:
        print("\n(ended)")
    return 0


def cmd_connect(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    client = get_client(config)
    status = client.status()

    print()
    print("ERPilot connection status")
    print("-------------------------")
    for key, value in status.items():
        print(f"  {key:<14}: {value}")
    print()

    if isinstance(client, MockERPClient):
        print("You are on the bundled sample dataset (no ERPNext configured).")
        print("To connect your own ERPNext / Frappe instance, set:")
        print("    export ERPNEXT_URL=https://erp.yourcompany.com")
        print("    export ERPNEXT_API_KEY=xxxx")
        print("    export ERPNEXT_API_SECRET=xxxx")
        print("    pip install requests")
        print()
        print("ERPilot connects READ-ONLY (GET requests only). Writes stay off")
        print("unless you set write_enabled=true and confirm (stubbed in v1).")
    else:
        print("Connected to a live ERPNext instance (read-only).")
    print()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="erpilot",
        description="ERPilot — a free AI copilot for your ERP (ERPNext / Frappe). "
                    "A free AI Pod by DMAI (DM WebSoft).",
    )
    parser.add_argument("--version", action="version", version=f"ERPilot {__version__}")
    parser.add_argument("--config", default="erpilot.config.json",
                        help="Path to a config JSON file (optional).")
    parser.add_argument("--out-dir", default="out",
                        help="Directory for query logs / drafted docs (default: out/).")

    sub = parser.add_subparsers(dest="command")

    p_demo = sub.add_parser("demo", help="Run a scripted copilot session (no keys needed).")
    p_demo.set_defaults(func=cmd_demo)

    p_ask = sub.add_parser("ask", help="Ask one question against your ERP data.")
    p_ask.add_argument("question", help="Natural-language question, in quotes.")
    p_ask.add_argument("--text", default="",
                       help="Extra payload text (e.g. the order email for extraction).")
    p_ask.set_defaults(func=cmd_ask)

    p_chat = sub.add_parser("chat", help="Interactive copilot session.")
    p_chat.set_defaults(func=cmd_chat)

    p_connect = sub.add_parser("connect", help="Show connection status / how to connect ERPNext.")
    p_connect.set_defaults(func=cmd_connect)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        # Default to the demo so `python3 -m erpilot` does something useful.
        return cmd_demo(args)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
