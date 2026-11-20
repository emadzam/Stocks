"""SQLite conversation history. Images stay in the current request only."""
import json
import time
import uuid
import hashlib


class Conversations:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY, created_ms INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chat_turns (
                id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL,
                sequence INTEGER NOT NULL, question TEXT NOT NULL,
                snapshot TEXT NOT NULL, result TEXT,
                UNIQUE(conversation_id, sequence)
            );
        """)
        # A process restart cannot resume an in-flight provider request.
        with db:
            db.execute("UPDATE chat_turns SET result = ? WHERE result IS NULL",
                       (json.dumps({"ok": False, "error": {"type": "Interrupted",
                         "message": "Backend restarted before the response completed."},
                         "tool_results": []}),))

    def create(self):
        conversation_id = str(uuid.uuid4())
        with self.db:
            self.db.execute("INSERT INTO conversations VALUES (?, ?)",
                            (conversation_id, time.time_ns() // 1000000))
        return conversation_id

    def exists(self, conversation_id):
        return self.db.execute("SELECT 1 FROM conversations WHERE id = ?",
                               (conversation_id,)).fetchone() is not None

    def turns(self, conversation_id):
        return [{"id": row[0], "question": row[1], "snapshot": json.loads(row[2]),
                 "result": json.loads(row[3]) if row[3] else None}
                for row in self.db.execute(
                    "SELECT id, question, snapshot, result FROM chat_turns WHERE conversation_id = ? ORDER BY sequence",
                    (conversation_id,))]

    def reserve(self, conversation_id, request_id, question, snapshot):
        existing = self.db.execute(
            "SELECT conversation_id, question, snapshot, result FROM chat_turns WHERE id = ?",
            (request_id,)).fetchone()
        metadata = snapshot.model_dump(mode="json", exclude={"image"})
        metadata["image_sha256"] = hashlib.sha256(snapshot.image.encode()).hexdigest()
        if existing:
            if existing[:3] != (conversation_id, question, json.dumps(metadata)):
                raise ValueError("Request ID already belongs to a different request.")
            return json.loads(existing[3]) if existing[3] else None
        if self.db.execute("SELECT 1 FROM chat_turns WHERE conversation_id = ? AND result IS NULL",
                           (conversation_id,)).fetchone():
            raise ValueError("This conversation already has a request in progress.")
        with self.db:
            sequence = self.db.execute("SELECT COALESCE(MAX(sequence), 0) + 1 FROM chat_turns WHERE conversation_id = ?",
                                       (conversation_id,)).fetchone()[0]
            self.db.execute("INSERT INTO chat_turns VALUES (?, ?, ?, ?, ?, NULL)",
                            (request_id, conversation_id, sequence, question, json.dumps(metadata)))
        return False

    def finish(self, request_id, result):
        with self.db:
            self.db.execute("UPDATE chat_turns SET result = ? WHERE id = ?",
                            (json.dumps(result), request_id))
