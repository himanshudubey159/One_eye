"""Thread-safe SQLite persistence for verified safety violations."""

import datetime
import sqlite3
import threading
from pathlib import Path

from one_eye import config


class Database:
    def __init__(self, db_path=None):
        self.db_path = Path(db_path) if db_path else config.DB_PATH
        self.lock = threading.Lock()
        self._init_db()

    def _init_db(self):
        with self.lock:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS violations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    violation_type TEXT,
                    severity TEXT,
                    detected_object TEXT,
                    zone TEXT,
                    reason TEXT,
                    message TEXT
                )
            ''')
            conn.commit()
            conn.close()

    def log_violation(self, v_type, severity, obj, zone, reason, message):
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute('''
                INSERT INTO violations (timestamp, violation_type, severity, detected_object, zone, reason, message)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (timestamp, v_type, severity, obj, zone, reason, message))
            conn.commit()
            conn.close()

    def get_recent_violations(self, limit=50):
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM violations ORDER BY id DESC LIMIT ?", (limit,))
            rows = cursor.fetchall()
            conn.close()
            return rows
