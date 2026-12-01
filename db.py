from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional


INITIAL_BALANCE = 50000.0


class Database:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.connection: Optional[sqlite3.Connection] = None

    def initialize(self) -> None:
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row
        cursor = self.connection.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT,
                reference_path TEXT NOT NULL
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                is_genuine INTEGER NOT NULL,
                confidence REAL NOT NULL,
                attempt_path TEXT NOT NULL,
                reason TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            );
            """
        )

        # Banking tables
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS accounts (
                user_id TEXT PRIMARY KEY,
                balance REAL NOT NULL DEFAULT 0,
                currency TEXT NOT NULL DEFAULT 'INR',
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                type TEXT NOT NULL,
                amount REAL NOT NULL,
                status TEXT NOT NULL,
                note TEXT,
                attempt_path TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            );
            """
        )

        # Notifications
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                type TEXT NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                ref_path TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            );
            """
        )

        self.connection.commit()

    def add_user(self, user_id: str, name: str, email: str, reference_path: str) -> None:
        assert self.connection is not None
        cursor = self.connection.cursor()
        cursor.execute(
            "INSERT INTO users (user_id, name, email, reference_path) VALUES (?, ?, ?, ?);",
            (user_id, name, email, reference_path),
        )
        # Create an initial funded account
        cursor.execute(
            "INSERT OR REPLACE INTO accounts (user_id, balance, currency) VALUES (?, ?, 'INR');",
            (user_id, float(INITIAL_BALANCE)),
        )
        self.connection.commit()

    def update_user(self, user_id: str, *, name: Optional[str] = None, email: Optional[str] = None, reference_path: Optional[str] = None) -> None:
        assert self.connection is not None
        cursor = self.connection.cursor()
        sets = []
        vals: List[Any] = []
        if name is not None:
            sets.append("name = ?")
            vals.append(name)
        if email is not None:
            sets.append("email = ?")
            vals.append(email)
        if reference_path is not None:
            sets.append("reference_path = ?")
            vals.append(reference_path)
        if not sets:
            return
        vals.append(user_id)
        cursor.execute(f"UPDATE users SET {', '.join(sets)} WHERE user_id = ?;", tuple(vals))
        self.connection.commit()

    def delete_user(self, user_id: str) -> None:
        assert self.connection is not None
        cursor = self.connection.cursor()
        # Delete related rows first
        cursor.execute("DELETE FROM transactions WHERE user_id = ?;", (user_id,))
        cursor.execute("DELETE FROM logs WHERE user_id = ?;", (user_id,))
        cursor.execute("DELETE FROM notifications WHERE user_id = ?;", (user_id,))
        cursor.execute("DELETE FROM accounts WHERE user_id = ?;", (user_id,))
        cursor.execute("DELETE FROM users WHERE user_id = ?;", (user_id,))
        self.connection.commit()

    def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        assert self.connection is not None
        cursor = self.connection.cursor()
        cursor.execute("SELECT * FROM users WHERE user_id = ?;", (user_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

    def list_users(self) -> List[Dict[str, Any]]:
        assert self.connection is not None
        cursor = self.connection.cursor()
        cursor.execute("SELECT * FROM users ORDER BY user_id;")
        return [dict(r) for r in cursor.fetchall()]

    def log_attempt(
        self,
        user_id: str,
        is_genuine: bool,
        confidence: float,
        attempt_path: str,
        reason: str = "",
    ) -> None:
        assert self.connection is not None
        cursor = self.connection.cursor()
        from datetime import datetime

        cursor.execute(
            """
            INSERT INTO logs (user_id, timestamp, is_genuine, confidence, attempt_path, reason)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (
                user_id,
                datetime.utcnow().isoformat(timespec="seconds") + "Z",
                1 if is_genuine else 0,
                float(confidence),
                attempt_path,
                reason,
            ),
        )
        self.connection.commit()

    def list_logs(self) -> List[Dict[str, Any]]:
        assert self.connection is not None
        cursor = self.connection.cursor()
        cursor.execute(
            """
            SELECT id, user_id, timestamp, is_genuine, confidence, attempt_path, reason
            FROM logs
            ORDER BY id DESC;
            """
        )
        return [dict(r) for r in cursor.fetchall()]

    # Banking helpers
    def ensure_account(self, user_id: str, currency: str = "INR") -> None:
        assert self.connection is not None
        cursor = self.connection.cursor()
        cursor.execute(
            "INSERT OR IGNORE INTO accounts (user_id, balance, currency) VALUES (?, ?, ?);",
            (user_id, float(INITIAL_BALANCE), currency),
        )
        self.connection.commit()

    def get_account(self, user_id: str) -> Optional[Dict[str, Any]]:
        assert self.connection is not None
        cursor = self.connection.cursor()
        cursor.execute("SELECT * FROM accounts WHERE user_id = ?;", (user_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

    def update_balance(self, user_id: str, delta: float) -> None:
        assert self.connection is not None
        cursor = self.connection.cursor()
        cursor.execute("UPDATE accounts SET balance = balance + ? WHERE user_id = ?;", (float(delta), user_id))
        self.connection.commit()

    def add_transaction(
        self,
        user_id: str,
        tx_type: str,
        amount: float,
        status: str,
        note: str = "",
        attempt_path: Optional[str] = None,
    ) -> None:
        assert self.connection is not None
        cursor = self.connection.cursor()
        from datetime import datetime

        cursor.execute(
            """
            INSERT INTO transactions (user_id, timestamp, type, amount, status, note, attempt_path)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (
                user_id,
                datetime.utcnow().isoformat(timespec="seconds") + "Z",
                tx_type,
                float(amount),
                status,
                note,
                attempt_path,
            ),
        )
        self.connection.commit()

    def list_transactions(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        assert self.connection is not None
        cursor = self.connection.cursor()
        if user_id is None:
            cursor.execute("SELECT * FROM transactions ORDER BY id DESC;")
        else:
            cursor.execute("SELECT * FROM transactions WHERE user_id = ? ORDER BY id DESC;", (user_id,))
        return [dict(r) for r in cursor.fetchall()]

    # Notifications
    def add_notification(self, user_id: str, message: str, ntype: str = "alert", ref_path: Optional[str] = None) -> None:
        assert self.connection is not None
        cursor = self.connection.cursor()
        from datetime import datetime
        cursor.execute(
            """
            INSERT INTO notifications (user_id, timestamp, type, message, is_read, ref_path)
            VALUES (?, ?, ?, ?, 0, ?);
            """,
            (user_id, datetime.utcnow().isoformat(timespec="seconds") + "Z", ntype, message, ref_path),
        )
        self.connection.commit()

    def list_notifications(self, user_id: str, unread_only: bool = False) -> List[Dict[str, Any]]:
        assert self.connection is not None
        cursor = self.connection.cursor()
        if unread_only:
            cursor.execute(
                "SELECT * FROM notifications WHERE user_id = ? AND is_read = 0 ORDER BY id DESC;",
                (user_id,),
            )
        else:
            cursor.execute("SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC;", (user_id,))
        return [dict(r) for r in cursor.fetchall()]

    def mark_notification_read(self, notification_id: int) -> None:
        assert self.connection is not None
        cursor = self.connection.cursor()
        cursor.execute("UPDATE notifications SET is_read = 1 WHERE id = ?;", (notification_id,))
        self.connection.commit()
