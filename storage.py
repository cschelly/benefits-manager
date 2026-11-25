"""Local SQLite persistence. Card records have only name and issuer plus an ID."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3
import json
from privacy import InputError, card_fields
from records import validate_record, record_flags


class Store:
    def __init__(self, path="data/benefits.sqlite3"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS cards (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                issuer TEXT NOT NULL,
                UNIQUE(name, issuer)
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS records (
                id INTEGER PRIMARY KEY,
                card_id INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
                kind TEXT NOT NULL CHECK(kind IN ('rule','offer')),
                data TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS document_reviews (
                source_key TEXT PRIMARY KEY,
                card_id INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
                data TEXT NOT NULL
            )""")
        self.path.chmod(0o600)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def cards(self):
        with self.connection() as db:
            return [dict(row) for row in db.execute("SELECT id, name, issuer FROM cards ORDER BY id")]

    def save_card(self, payload, card_id=None):
        fields = card_fields(payload)
        if card_id is not None and (type(card_id) is not int or card_id < 1):
            raise InputError("Invalid card identifier")
        try:
            with self.connection() as db:
                if card_id is None:
                    cursor = db.execute("INSERT INTO cards(name,issuer) VALUES (?,?)", (fields["name"], fields["issuer"]))
                    card_id = cursor.lastrowid
                else:
                    cursor = db.execute("UPDATE cards SET name=?, issuer=? WHERE id=?", (fields["name"], fields["issuer"], card_id))
                    if not cursor.rowcount:
                        raise InputError("Card not found")
        except sqlite3.IntegrityError:
            raise InputError("This card is already listed") from None
        return {"id": card_id, **fields}

    def delete_card(self, card_id):
        if type(card_id) is not int or card_id < 1:
            raise InputError("Invalid card identifier")
        with self.connection() as db:
            if not db.execute("DELETE FROM cards WHERE id=?", (card_id,)).rowcount:
                raise InputError("Card not found")

    def seed(self):
        # Never repopulate a user's empty list automatically; seeding is explicit.
        for card in ({"name": "Garden Rewards", "issuer": "Fictional Grove"},
                     {"name": "Everyday Rewards", "issuer": "Fictional Harbor"}):
            with self.connection() as db:
                fields = card_fields(card)
                db.execute("INSERT OR IGNORE INTO cards(name,issuer) VALUES (?,?)", (fields["name"], fields["issuer"]))

    def add_record(self, card_id, kind, payload):
        if type(card_id) is not int or card_id < 1:
            raise InputError("Invalid card identifier")
        data = validate_record(kind, payload)
        with self.connection() as db:
            if not db.execute("SELECT id FROM cards WHERE id=?", (card_id,)).fetchone():
                raise InputError("Card not found")
            cursor = db.execute("INSERT INTO records(card_id,kind,data) VALUES (?,?,?)",
                                (card_id, kind, json.dumps(data)))
            return cursor.lastrowid

    def records(self, *, today):
        with self.connection() as db:
            records = [{**dict(row), "data": json.loads(row["data"])}
                       for row in db.execute("SELECT * FROM records ORDER BY id")]
        return record_flags(records, today)

    def save_document_review(self, source_key, card_id, data):
        """References are review-only: they never enter reward calculations."""
        from privacy import safe_text
        from records import iso_date
        source_key = safe_text(source_key)
        if set(data) != {"title", "text", "summary", "warnings", "checked_on"}:
            raise InputError("Invalid document review")
        clean = {"title": safe_text(data["title"], maximum=200),
                 "text": safe_text(data["text"], maximum=200000),
                 "summary": safe_text(data["summary"], maximum=4000),
                 "warnings": [safe_text(w, maximum=2000) for w in data["warnings"]],
                 "checked_on": iso_date(data["checked_on"])}
        with self.connection() as db:
            db.execute("INSERT INTO document_reviews VALUES (?,?,?) ON CONFLICT(source_key) DO UPDATE SET card_id=excluded.card_id,data=excluded.data",
                       (source_key, card_id, json.dumps(clean)))

    def document_reviews(self):
        with self.connection() as db:
            return [{"source_key": row["source_key"], "card_id": row["card_id"], **json.loads(row["data"])}
                    for row in db.execute("SELECT * FROM document_reviews ORDER BY card_id, source_key")]
