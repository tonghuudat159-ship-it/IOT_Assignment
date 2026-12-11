"""Store detected events locally so the demo history survives a restart."""

from contextlib import closing
import sqlite3


class EventStore:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(self.path)) as database, database:
            database.execute("""
                CREATE TABLE IF NOT EXISTS motion_events (
                    id INTEGER PRIMARY KEY,
                    ts INTEGER NOT NULL,
                    device TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    rms REAL NOT NULL,
                    threshold REAL NOT NULL
                )
            """)

    def record(self, timestamp, device, kind, rms, threshold):
        with closing(sqlite3.connect(self.path)) as database, database:
            database.execute(
                "INSERT INTO motion_events (ts, device, kind, rms, threshold) VALUES (?, ?, ?, ?, ?)",
                (timestamp, device, kind, rms, threshold),
            )
            database.execute("""
                DELETE FROM motion_events WHERE id <= (
                    SELECT id FROM motion_events ORDER BY id DESC LIMIT 1 OFFSET 5000
                )
            """)

    def recent(self):
        with closing(sqlite3.connect(self.path)) as database:
            database.row_factory = sqlite3.Row
            rows = database.execute("SELECT * FROM motion_events ORDER BY id DESC LIMIT 30")
            return [dict(row) for row in rows]
