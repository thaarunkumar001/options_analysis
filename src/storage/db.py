"""SQLite persistence layer for storing research snapshots and signal history."""
import sqlite3
import json
from typing import List, Dict, Any

DB_PATH = "research_history.db"


def init_db(db_path: str = DB_PATH):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            symbol TEXT NOT NULL,
            decision TEXT NOT NULL,
            price REAL,
            entry_low REAL,
            entry_high REAL,
            stop_loss REAL,
            target_1 REAL,
            target_2 REAL,
            reward_to_risk REAL,
            data_quality TEXT,
            reasons_json TEXT,
            warnings_json TEXT
        )
    """)
    conn.commit()
    conn.close()


def save_signal(state_dict: Dict[str, Any], db_path: str = DB_PATH):
    init_db(db_path)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    levels = state_dict.get("calculated_levels") or {}
    quote = state_dict.get("quote") or {}

    cur.execute("""
        INSERT INTO signals (
            timestamp, symbol, decision, price, entry_low, entry_high,
            stop_loss, target_1, target_2, reward_to_risk, data_quality,
            reasons_json, warnings_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        state_dict.get("executed_at"),
        state_dict.get("symbol", "NIFTY"),
        state_dict.get("final_decision", "NO_TRADE"),
        quote.get("price"),
        levels.get("entry_low"),
        levels.get("entry_high"),
        levels.get("stop_loss"),
        levels.get("target_1"),
        levels.get("target_2"),
        levels.get("reward_to_risk"),
        quote.get("quality"),
        json.dumps(state_dict.get("summary_reasons", [])),
        json.dumps(state_dict.get("warnings", []))
    ))
    conn.commit()
    conn.close()


def get_recent_signals(limit: int = 20, db_path: str = DB_PATH) -> List[Dict[str, Any]]:
    init_db(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM signals ORDER BY id DESC LIMIT ?", (limit,))
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]
