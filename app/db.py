"""SQLite storage: the business's own information, conversations and leads."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS business (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS treks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    region TEXT NOT NULL DEFAULT '',
    days TEXT NOT NULL DEFAULT '',
    max_altitude TEXT NOT NULL DEFAULT '',
    difficulty TEXT NOT NULL DEFAULT '',
    best_season TEXT NOT NULL DEFAULT '',
    price TEXT NOT NULL DEFAULT '',
    includes TEXT NOT NULL DEFAULT '',
    excludes TEXT NOT NULL DEFAULT '',
    itinerary TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS faqs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT NOT NULL,
    answer TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel TEXT NOT NULL,
    contact TEXT NOT NULL,
    contact_name TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'bot',
    handoff_reason TEXT NOT NULL DEFAULT '',
    language TEXT NOT NULL DEFAULT '',
    last_error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    last_guest_at TEXT NOT NULL DEFAULT '',
    UNIQUE (channel, contact)
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id),
    role TEXT NOT NULL,
    text TEXT NOT NULL,
    external_id TEXT,
    created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS messages_external ON messages(external_id) WHERE external_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL UNIQUE REFERENCES conversations(id),
    name TEXT NOT NULL DEFAULT '',
    trek TEXT NOT NULL DEFAULT '',
    start_date TEXT NOT NULL DEFAULT '',
    group_size TEXT NOT NULL DEFAULT '',
    whatsapp TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'new',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

TREK_FIELDS = ["name", "region", "days", "max_altitude", "difficulty", "best_season", "price",
               "includes", "excludes", "itinerary", "notes", "active"]
LEAD_FIELDS = ["name", "trek", "start_date", "group_size", "whatsapp", "email", "notes"]
BUSINESS_FIELDS = ["name", "about", "location", "office_hours", "contact", "booking_process",
                   "payment_policy", "cancellation_policy", "extra_info"]
CONVERSATION_STATUSES = ["bot", "needs_human", "human", "closed"]
LEAD_STATUSES = ["new", "contacted", "won", "lost"]


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DB:
    def __init__(self, path: str):
        self.path = path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as con:
            con.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        con = sqlite3.connect(self.path)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        try:
            yield con
            con.commit()
        finally:
            con.close()

    # ------------------------------------------------------------ business info

    def get_business(self) -> dict:
        with self.connect() as con:
            row = con.execute("SELECT data FROM business WHERE id = 1").fetchone()
        data = json.loads(row["data"]) if row else {}
        return {f: str(data.get(f, "")) for f in BUSINESS_FIELDS}

    def save_business(self, data: dict) -> dict:
        clean = {f: str(data.get(f, "")).strip() for f in BUSINESS_FIELDS}
        with self.connect() as con:
            con.execute("INSERT INTO business (id, data) VALUES (1, ?) "
                        "ON CONFLICT(id) DO UPDATE SET data = excluded.data", (json.dumps(clean),))
        return clean

    def list_treks(self, active_only: bool = False) -> list[dict]:
        sql = "SELECT * FROM treks" + (" WHERE active = 1" if active_only else "") + " ORDER BY name"
        with self.connect() as con:
            return [dict(r) for r in con.execute(sql)]

    def save_trek(self, data: dict, trek_id: int | None = None) -> dict:
        values = {f: str(data.get(f, "")).strip() for f in TREK_FIELDS if f != "active"}
        values["active"] = 1 if data.get("active", True) not in (False, 0, "0", "false") else 0
        if not values["name"]:
            raise ValueError("A trek needs a name")
        values["updated_at"] = now()
        with self.connect() as con:
            if trek_id is None:
                cols = ", ".join(values)
                cur = con.execute(f"INSERT INTO treks ({cols}) VALUES ({', '.join('?' * len(values))})",
                                  list(values.values()))
                trek_id = cur.lastrowid
            else:
                sets = ", ".join(f"{k} = ?" for k in values)
                cur = con.execute(f"UPDATE treks SET {sets} WHERE id = ?", [*values.values(), trek_id])
                if cur.rowcount == 0:
                    raise KeyError(trek_id)
            return dict(con.execute("SELECT * FROM treks WHERE id = ?", (trek_id,)).fetchone())

    def delete_trek(self, trek_id: int) -> bool:
        with self.connect() as con:
            return con.execute("DELETE FROM treks WHERE id = ?", (trek_id,)).rowcount > 0

    def list_faqs(self) -> list[dict]:
        with self.connect() as con:
            return [dict(r) for r in con.execute("SELECT * FROM faqs ORDER BY id")]

    def replace_faqs(self, faqs: list[dict]) -> list[dict]:
        rows = [(str(f.get("question", "")).strip(), str(f.get("answer", "")).strip()) for f in faqs]
        rows = [r for r in rows if r[0] and r[1]]
        with self.connect() as con:
            con.execute("DELETE FROM faqs")
            con.executemany("INSERT INTO faqs (question, answer) VALUES (?, ?)", rows)
        return self.list_faqs()

    def is_empty(self) -> bool:
        with self.connect() as con:
            return con.execute("SELECT COUNT(*) FROM treks").fetchone()[0] == 0 and \
                con.execute("SELECT COUNT(*) FROM business").fetchone()[0] == 0

    # ------------------------------------------------------------ conversations

    def get_or_create_conversation(self, channel: str, contact: str, contact_name: str = "") -> dict:
        ts = now()
        with self.connect() as con:
            con.execute("INSERT OR IGNORE INTO conversations (channel, contact, contact_name, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?)", (channel, contact, contact_name, ts, ts))
            if contact_name:
                con.execute("UPDATE conversations SET contact_name = ? WHERE channel = ? AND contact = ? "
                            "AND contact_name = ''", (contact_name, channel, contact))
            return dict(con.execute("SELECT * FROM conversations WHERE channel = ? AND contact = ?",
                                    (channel, contact)).fetchone())

    def get_conversation(self, conv_id: int) -> dict | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM conversations WHERE id = ?", (conv_id,)).fetchone()
        return dict(row) if row else None

    def update_conversation(self, conv_id: int, **fields) -> None:
        allowed = {"status", "handoff_reason", "language", "last_error", "contact_name", "last_guest_at"}
        fields = {k: v for k, v in fields.items() if k in allowed}
        if "status" in fields and fields["status"] not in CONVERSATION_STATUSES:
            raise ValueError("bad status")
        fields["updated_at"] = now()
        sets = ", ".join(f"{k} = ?" for k in fields)
        with self.connect() as con:
            con.execute(f"UPDATE conversations SET {sets} WHERE id = ?", [*fields.values(), conv_id])

    def list_conversations(self) -> list[dict]:
        order = "CASE status WHEN 'needs_human' THEN 0 WHEN 'human' THEN 1 WHEN 'bot' THEN 2 ELSE 3 END"
        with self.connect() as con:
            rows = con.execute(f"""
                SELECT c.*,
                  (SELECT text FROM messages m WHERE m.conversation_id = c.id ORDER BY m.id DESC LIMIT 1) AS last_text,
                  (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) AS message_count
                FROM conversations c ORDER BY {order}, c.updated_at DESC""")
            return [dict(r) for r in rows]

    def add_message(self, conv_id: int, role: str, text: str, external_id: str | None = None) -> dict | None:
        """Store a message. Returns None if a message with this external id was already stored."""
        ts = now()
        with self.connect() as con:
            try:
                cur = con.execute("INSERT INTO messages (conversation_id, role, text, external_id, created_at) "
                                  "VALUES (?, ?, ?, ?, ?)", (conv_id, role, text, external_id, ts))
            except sqlite3.IntegrityError:
                return None
            con.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (ts, conv_id))
            if role == "guest":
                con.execute("UPDATE conversations SET last_guest_at = ? WHERE id = ?", (ts, conv_id))
            return dict(con.execute("SELECT * FROM messages WHERE id = ?", (cur.lastrowid,)).fetchone())

    def list_messages(self, conv_id: int, after_id: int = 0, limit: int | None = None) -> list[dict]:
        with self.connect() as con:
            if limit:
                rows = con.execute("SELECT * FROM (SELECT * FROM messages WHERE conversation_id = ? AND id > ? "
                                   "ORDER BY id DESC LIMIT ?) ORDER BY id", (conv_id, after_id, limit))
            else:
                rows = con.execute("SELECT * FROM messages WHERE conversation_id = ? AND id > ? ORDER BY id",
                                   (conv_id, after_id))
            return [dict(r) for r in rows]

    # ------------------------------------------------------------ leads

    def get_lead(self, conv_id: int) -> dict | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM leads WHERE conversation_id = ?", (conv_id,)).fetchone()
        return dict(row) if row else None

    def merge_lead(self, conv_id: int, info: dict) -> dict | None:
        """Add newly learned details to a conversation's lead. Known details are never blanked."""
        new = {f: str(info.get(f) or "").strip()[:500] for f in LEAD_FIELDS}
        new = {k: v for k, v in new.items() if v}
        current = self.get_lead(conv_id)
        if not new:
            return current
        ts = now()
        with self.connect() as con:
            if current is None:
                cols = ["conversation_id", *new, "created_at", "updated_at"]
                con.execute(f"INSERT INTO leads ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                            [conv_id, *new.values(), ts, ts])
            else:
                sets = ", ".join(f"{k} = ?" for k in new)
                con.execute(f"UPDATE leads SET {sets}, updated_at = ? WHERE conversation_id = ?",
                            [*new.values(), ts, conv_id])
        return self.get_lead(conv_id)

    def list_leads(self) -> list[dict]:
        with self.connect() as con:
            rows = con.execute("SELECT l.*, c.channel, c.contact, c.contact_name FROM leads l "
                               "JOIN conversations c ON c.id = l.conversation_id ORDER BY l.updated_at DESC")
            return [dict(r) for r in rows]

    def set_lead_status(self, lead_id: int, status: str) -> bool:
        if status not in LEAD_STATUSES:
            raise ValueError("bad status")
        with self.connect() as con:
            return con.execute("UPDATE leads SET status = ?, updated_at = ? WHERE id = ?",
                               (status, now(), lead_id)).rowcount > 0
