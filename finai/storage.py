from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "finai.db"


def connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, kind TEXT NOT NULL,
        input_json TEXT NOT NULL, result_json TEXT NOT NULL, previous_hash TEXT NOT NULL, audit_hash TEXT NOT NULL
    )""")
    return conn


def _compute_block_hash(created_at: str, kind: str, user_input: dict, result: dict, previous_hash: str) -> str:
    canonical = json.dumps(
        {"created_at": created_at, "kind": kind, "input": user_input, "result": result, "previous": previous_hash},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def save(kind: str, user_input: dict, result: dict) -> dict:
    with connection() as conn:
        previous = conn.execute("SELECT audit_hash FROM transactions ORDER BY id DESC LIMIT 1").fetchone()
        previous_hash = previous["audit_hash"] if previous else "GENESIS"
        created_at = datetime.now(timezone.utc).isoformat()
        audit_hash = _compute_block_hash(created_at, kind, user_input, result, previous_hash)
        cursor = conn.execute(
            "INSERT INTO transactions (created_at, kind, input_json, result_json, previous_hash, audit_hash) VALUES (?, ?, ?, ?, ?, ?)",
            (created_at, kind, json.dumps(user_input), json.dumps(result), previous_hash, audit_hash),
        )
        return {"id": cursor.lastrowid, "created_at": created_at, "hash": audit_hash, "previous_hash": previous_hash}


def history(limit: int = 100) -> list[dict]:
    with connection() as conn:
        return [dict(row) for row in conn.execute("SELECT * FROM transactions ORDER BY id DESC LIMIT ?", (limit,))]


def verify_chain() -> dict:
    """Walk the entire audit ledger from Genesis and verify SHA-256 chain integrity."""
    with connection() as conn:
        rows = conn.execute("SELECT * FROM transactions ORDER BY id ASC").fetchall()

    if not rows:
        return {"valid": True, "total_records": 0, "tampered_ids": [], "message": "Ledger is empty (0 records)."}

    expected_prev = "GENESIS"
    tampered = []
    for row in rows:
        if row["previous_hash"] != expected_prev:
            tampered.append({"id": row["id"], "reason": "previous_hash chain break"})
        else:
            recomputed = _compute_block_hash(
                row["created_at"],
                row["kind"],
                json.loads(row["input_json"]),
                json.loads(row["result_json"]),
                row["previous_hash"],
            )
            if recomputed != row["audit_hash"]:
                tampered.append({"id": row["id"], "reason": "SHA-256 payload hash mismatch"})
        expected_prev = row["audit_hash"]

    if tampered:
        return {
            "valid": False,
            "total_records": len(rows),
            "tampered_ids": tampered,
            "message": f"TAMPER ALERT: {len(tampered)} block(s) failed SHA-256 verification.",
        }
    return {
        "valid": True,
        "total_records": len(rows),
        "tampered_ids": [],
        "message": f"VERIFIED: All {len(rows)} block(s) match SHA-256 hash chain from GENESIS.",
    }
