"""Persist answered queries and drafted documents to ``out/`` (gitignored).

Small, stdlib-only logging so a session leaves an auditable trail:
  * ``out/queries.jsonl`` — one line per answered question.
  * ``out/<name>.txt``    — a drafted document (reminder email, reorder list).
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Optional, Tuple

from erpilot.router import Answer

DEFAULT_DIR = "out"


def _ensure_dir(base_dir: str) -> None:
    os.makedirs(base_dir, exist_ok=True)


def log_query(question: str, answer: Answer, base_dir: str = DEFAULT_DIR) -> str:
    """Append an answered query to ``out/queries.jsonl``. Returns the path."""
    _ensure_dir(base_dir)
    path = os.path.join(base_dir, "queries.jsonl")
    record = {
        "at": datetime.now().isoformat(timespec="seconds"),
        "question": question,
        "intent": answer.intent,
        "answer": answer.text,
        "structured": answer.structured,
    }
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, default=str) + "\n")
    return path


def save_document(name: str, text: str, base_dir: str = DEFAULT_DIR) -> str:
    """Write a drafted document to ``out/<name>.txt``. Returns the path."""
    _ensure_dir(base_dir)
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in name)
    path = os.path.join(base_dir, f"{safe}.txt")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text.rstrip() + "\n")
    return path


def timestamped(prefix: str) -> str:
    return f"{prefix}_{datetime.now().strftime('%Y%m%d-%H%M%S')}"
