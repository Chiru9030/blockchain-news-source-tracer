"""Persistent SQLite WAL storage and tamper-evident hash chain ledger for NewsTrace."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


class ProvenanceStorage:
    """Thread-safe SQLite WAL repository storing users, provenance traces, and chained blocks."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        return conn

    def _init_schema(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        role TEXT NOT NULL DEFAULT 'analyst',
                        created_at TEXT NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS traces (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        actor TEXT NOT NULL,
                        query TEXT NOT NULL,
                        primary_source TEXT NOT NULL,
                        primary_title TEXT NOT NULL,
                        primary_url TEXT NOT NULL,
                        published_at TEXT NOT NULL,
                        confidence_score INTEGER NOT NULL,
                        article_count INTEGER NOT NULL,
                        timeline_json TEXT NOT NULL,
                        content_digest TEXT NOT NULL,
                        tx_hash TEXT NOT NULL,
                        network TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS ledger_blocks (
                        block_index INTEGER PRIMARY KEY AUTOINCREMENT,
                        trace_id INTEGER NOT NULL,
                        prev_hash TEXT NOT NULL,
                        payload_hash TEXT NOT NULL,
                        block_hash TEXT UNIQUE NOT NULL,
                        network TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        FOREIGN KEY(trace_id) REFERENCES traces(id)
                    );
                    """
                )
                conn.commit()
            finally:
                conn.close()

    def get_user(self, username: str) -> Optional[Dict[str, Any]]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT id, username, password_hash, role, created_at FROM users WHERE username = ?",
                (username,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def create_user(self, username: str, password_hash: str, role: str = "analyst") -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
                    (username, password_hash, role, now),
                )
                conn.commit()
                return {"username": username, "role": role, "created_at": now}
            finally:
                conn.close()

    def record_trace_and_block(
        self,
        actor: str,
        query: str,
        analysis: Dict[str, Any],
        content_digest: str,
        tx_hash: str,
        network: str,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        orig = analysis["original_article"]
        src_name = str(orig.get("source", {}).get("name", "Unknown"))
        title = str(orig.get("title", "Untitled"))
        url = str(orig.get("url", ""))
        pub = str(orig.get("publishedAt", now))
        conf = int(analysis["confidence_score"])
        timeline = analysis["timeline"]

        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO traces (
                        actor, query, primary_source, primary_title, primary_url,
                        published_at, confidence_score, article_count, timeline_json,
                        content_digest, tx_hash, network, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        actor,
                        query,
                        src_name,
                        title,
                        url,
                        pub,
                        conf,
                        len(timeline),
                        json.dumps(timeline),
                        content_digest,
                        tx_hash,
                        network,
                        now,
                    ),
                )
                trace_id = int(cur.lastrowid)

                prev_row = conn.execute(
                    "SELECT block_hash FROM ledger_blocks ORDER BY block_index DESC LIMIT 1"
                ).fetchone()
                prev_hash = prev_row["block_hash"] if prev_row else ("0" * 64)

                block_input = f"{prev_hash}:{trace_id}:{content_digest}:{tx_hash}:{now}"
                block_hash = hashlib.sha256(block_input.encode("utf-8")).hexdigest()

                b_cur = conn.execute(
                    """
                    INSERT INTO ledger_blocks (
                        trace_id, prev_hash, payload_hash, block_hash, network, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (trace_id, prev_hash, content_digest, block_hash, network, now),
                )
                conn.commit()
                block_index = int(b_cur.lastrowid)
            finally:
                conn.close()

        return {
            "trace_id": trace_id,
            "block_index": block_index,
            "prev_hash": prev_hash,
            "payload_hash": content_digest,
            "block_hash": block_hash,
            "tx_hash": tx_hash,
            "network": network,
            "created_at": now,
        }

    def list_traces(self, limit: int = 25) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT t.*, b.block_index, b.prev_hash, b.block_hash
                FROM traces t
                LEFT JOIN ledger_blocks b ON b.trace_id = t.id
                ORDER BY t.id DESC
                LIMIT ?
                """,
                (max(1, min(limit, 100)),),
            ).fetchall()
            out = []
            for row in rows:
                item = dict(row)
                item["timeline"] = json.loads(item.pop("timeline_json", "[]"))
                out.append(item)
            return out
        finally:
            conn.close()

    def verify_chain_integrity(self) -> Dict[str, Any]:
        """Walk the entire local proof chain and verify cryptographic prev_hash continuity."""
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT b.*, t.tx_hash
                FROM ledger_blocks b
                JOIN traces t ON t.id = b.trace_id
                ORDER BY b.block_index ASC
                """
            ).fetchall()
            expected_prev = "0" * 64
            verified = 0
            for row in rows:
                if row["prev_hash"] != expected_prev:
                    return {
                        "chain_intact": False,
                        "verified_blocks": verified,
                        "broken_at_block": int(row["block_index"]),
                    }
                recomputed = hashlib.sha256(
                    f"{row['prev_hash']}:{row['trace_id']}:{row['payload_hash']}:{row['tx_hash']}:{row['created_at']}".encode(
                        "utf-8"
                    )
                ).hexdigest()
                if recomputed != row["block_hash"]:
                    return {
                        "chain_intact": False,
                        "verified_blocks": verified,
                        "broken_at_block": int(row["block_index"]),
                    }
                expected_prev = row["block_hash"]
                verified += 1
            return {
                "chain_intact": True,
                "verified_blocks": verified,
                "head_hash": expected_prev,
            }
        finally:
            conn.close()

    def get_stats(self) -> Dict[str, Any]:
        conn = self._connect()
        try:
            trace_count = conn.execute("SELECT COUNT(*) FROM traces").fetchone()[0]
            block_count = conn.execute("SELECT COUNT(*) FROM ledger_blocks").fetchone()[0]
            return {"traces": int(trace_count), "blocks": int(block_count)}
        finally:
            conn.close()
