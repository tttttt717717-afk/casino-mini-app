import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "casino.db"

STARTING_BALANCE = 1000
DAILY_BONUS = 200

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    tg_id INTEGER PRIMARY KEY,
    username TEXT,
    balance INTEGER NOT NULL DEFAULT 1000,
    last_bonus_claim TEXT,
    table_skin TEXT NOT NULL DEFAULT 'default',
    chip_skin TEXT NOT NULL DEFAULT 'default',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS purchases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    item_id TEXT NOT NULL,
    stars_amount INTEGER NOT NULL,
    telegram_charge_id TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS invoices (
    payload TEXT PRIMARY KEY,
    tg_id INTEGER NOT NULL,
    item_id TEXT NOT NULL,
    stars_amount INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init_db():
    conn = get_conn()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


def get_or_create_user(tg_id: int, username: str | None) -> sqlite3.Row:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM users WHERE tg_id = ?", (tg_id,)).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO users (tg_id, username, balance) VALUES (?, ?, ?)",
                (tg_id, username, STARTING_BALANCE),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE tg_id = ?", (tg_id,)).fetchone()
        elif username and row["username"] != username:
            conn.execute("UPDATE users SET username = ? WHERE tg_id = ?", (username, tg_id))
            conn.commit()
        return row
    finally:
        conn.close()


def get_balance(tg_id: int) -> int:
    conn = get_conn()
    try:
        row = conn.execute("SELECT balance FROM users WHERE tg_id = ?", (tg_id,)).fetchone()
        return row["balance"] if row else 0
    finally:
        conn.close()


def adjust_balance(tg_id: int, delta: int) -> int:
    """Atomically adjust balance and return new balance. Refuses to go negative."""
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT balance FROM users WHERE tg_id = ?", (tg_id,)).fetchone()
        if row is None:
            raise ValueError("user not found")
        new_balance = row["balance"] + delta
        if new_balance < 0:
            conn.rollback()
            raise ValueError("insufficient balance")
        conn.execute("UPDATE users SET balance = ? WHERE tg_id = ?", (new_balance, tg_id))
        conn.commit()
        return new_balance
    finally:
        conn.close()


def get_last_bonus_claim(tg_id: int) -> str | None:
    conn = get_conn()
    try:
        row = conn.execute("SELECT last_bonus_claim FROM users WHERE tg_id = ?", (tg_id,)).fetchone()
        return row["last_bonus_claim"] if row else None
    finally:
        conn.close()


def set_last_bonus_claim(tg_id: int, iso_ts: str):
    conn = get_conn()
    try:
        conn.execute("UPDATE users SET last_bonus_claim = ? WHERE tg_id = ?", (iso_ts, tg_id))
        conn.commit()
    finally:
        conn.close()


def get_cosmetics(tg_id: int) -> dict:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT table_skin, chip_skin FROM users WHERE tg_id = ?", (tg_id,)
        ).fetchone()
        return {"table_skin": row["table_skin"], "chip_skin": row["chip_skin"]} if row else {}
    finally:
        conn.close()


def get_owned_items(tg_id: int) -> list[str]:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT DISTINCT item_id FROM purchases WHERE tg_id = ?", (tg_id,)).fetchall()
        return [r["item_id"] for r in rows]
    finally:
        conn.close()


def record_invoice(payload: str, tg_id: int, item_id: str, stars_amount: int):
    conn = get_conn()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO invoices (payload, tg_id, item_id, stars_amount) VALUES (?, ?, ?, ?)",
            (payload, tg_id, item_id, stars_amount),
        )
        conn.commit()
    finally:
        conn.close()


def pop_invoice(payload: str) -> sqlite3.Row | None:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM invoices WHERE payload = ?", (payload,)).fetchone()
        if row:
            conn.execute("DELETE FROM invoices WHERE payload = ?", (payload,))
            conn.commit()
        return row
    finally:
        conn.close()


def apply_purchase(tg_id: int, item_id: str, stars_amount: int, charge_id: str, skin_field: str | None, skin_value: str | None):
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO purchases (tg_id, item_id, stars_amount, telegram_charge_id) VALUES (?, ?, ?, ?)",
            (tg_id, item_id, stars_amount, charge_id),
        )
        if skin_field in ("table_skin", "chip_skin") and skin_value:
            conn.execute(f"UPDATE users SET {skin_field} = ? WHERE tg_id = ?", (skin_value, tg_id))
        conn.commit()
    finally:
        conn.close()
