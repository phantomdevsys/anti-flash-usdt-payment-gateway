"""
SQLite Audit & State Store for the Bridge Gateway.
Maintains persistent records of incoming deposits, on-chain verification logs, and safe forwardings.
"""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from core.config import DB_PATH


@dataclass
class DepositRecord:
    tx_hash: str
    network: str
    sender: str
    recipient: str
    amount: Decimal
    token_contract: str
    block_number: int
    confirmations: int
    is_verified: bool
    verification_detail: str
    sweep_status: str  # PENDING, SWEPT, BLOCKED, FAILED
    sweep_tx_hash: Optional[str] = None
    sweep_error: Optional[str] = None
    created_at: int = 0
    updated_at: int = 0


class Database:
    def __init__(self, db_path=DB_PATH) -> None:
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS deposits (
                    tx_hash TEXT PRIMARY KEY,
                    network TEXT NOT NULL,
                    sender TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    amount TEXT NOT NULL,
                    token_contract TEXT NOT NULL,
                    block_number INTEGER DEFAULT 0,
                    confirmations INTEGER DEFAULT 0,
                    is_verified INTEGER DEFAULT 0,
                    verification_detail TEXT DEFAULT '',
                    sweep_status TEXT DEFAULT 'PENDING',
                    sweep_tx_hash TEXT DEFAULT NULL,
                    sweep_error TEXT DEFAULT NULL,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                )
                """
            )
            conn.commit()

    def record_deposit(
        self,
        tx_hash: str,
        network: str,
        sender: str,
        recipient: str,
        amount: Decimal,
        token_contract: str,
        block_number: int,
        confirmations: int,
        is_verified: bool,
        verification_detail: str,
        sweep_status: str = "PENDING",
    ) -> bool:
        """Insert or update deposit record. Returns True if inserted new, False if already exists."""
        now = int(time.time())
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT tx_hash FROM deposits WHERE tx_hash = ?", (tx_hash,))
            existing = cur.fetchone()
            if existing:
                cur.execute(
                    """
                    UPDATE deposits
                    SET confirmations = ?,
                        is_verified = ?,
                        verification_detail = ?,
                        sweep_status = ?,
                        updated_at = ?
                    WHERE tx_hash = ?
                    """,
                    (
                        confirmations,
                        1 if is_verified else 0,
                        verification_detail,
                        sweep_status,
                        now,
                        tx_hash,
                    ),
                )
                conn.commit()
                return False

            cur.execute(
                """
                INSERT INTO deposits (
                    tx_hash, network, sender, recipient, amount, token_contract,
                    block_number, confirmations, is_verified, verification_detail,
                    sweep_status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tx_hash,
                    network,
                    sender,
                    recipient,
                    str(amount),
                    token_contract,
                    block_number,
                    confirmations,
                    1 if is_verified else 0,
                    verification_detail,
                    sweep_status,
                    now,
                    now,
                ),
            )
            conn.commit()
            return True

    def mark_swept(self, tx_hash: str, sweep_tx_hash: str) -> None:
        now = int(time.time())
        with self._get_connection() as conn:
            conn.execute(
                """
                UPDATE deposits
                SET sweep_status = 'SWEPT',
                    sweep_tx_hash = ?,
                    sweep_error = NULL,
                    updated_at = ?
                WHERE tx_hash = ?
                """,
                (sweep_tx_hash, now, tx_hash),
            )
            conn.commit()

    def mark_sweep_failed(self, tx_hash: str, error: str) -> None:
        now = int(time.time())
        with self._get_connection() as conn:
            conn.execute(
                """
                UPDATE deposits
                SET sweep_status = 'FAILED',
                    sweep_error = ?,
                    updated_at = ?
                WHERE tx_hash = ?
                """,
                (error, now, tx_hash),
            )
            conn.commit()

    def get_pending_sweeps(self) -> list[DepositRecord]:
        """Fetch all deposits that are strictly verified but have not yet been swept."""
        with self._get_connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM deposits
                WHERE is_verified = 1 AND sweep_status = 'PENDING'
                ORDER BY created_at ASC
                """
            ).fetchall()
            return [
                DepositRecord(
                    tx_hash=row["tx_hash"],
                    network=row["network"],
                    sender=row["sender"],
                    recipient=row["recipient"],
                    amount=Decimal(row["amount"]),
                    token_contract=row["token_contract"],
                    block_number=row["block_number"],
                    confirmations=row["confirmations"],
                    is_verified=bool(row["is_verified"]),
                    verification_detail=row["verification_detail"],
                    sweep_status=row["sweep_status"],
                    sweep_tx_hash=row["sweep_tx_hash"],
                    sweep_error=row["sweep_error"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                )
                for row in rows
            ]

    def has_tx(self, tx_hash: str) -> bool:
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM deposits WHERE tx_hash = ?", (tx_hash,)
            ).fetchone()
            return row is not None
