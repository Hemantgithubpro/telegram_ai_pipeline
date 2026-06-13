import sqlite3
import os
import threading

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'pipeline.db')
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), 'schema.sql')

class Database:
    def __init__(self, db_path=DB_PATH):
        self.db_path = db_path
        self.local = threading.local()
        self.init_db()

    def get_connection(self):
        if not hasattr(self.local, 'conn'):
            self.local.conn = sqlite3.connect(self.db_path, timeout=10)
            self.local.conn.row_factory = sqlite3.Row
            self.local.conn.execute("PRAGMA journal_mode=WAL;")
        return self.local.conn

    def init_db(self):
        with open(SCHEMA_PATH, 'r') as f:
            schema = f.read()
        conn = self.get_connection()
        conn.executescript(schema)
        conn.commit()

    def insert_message(self, channel_id, message_id, text, received_at):
        conn = self.get_connection()
        try:
            conn.execute(
                "INSERT INTO messages (telegram_channel_id, telegram_message_id, message_text, received_at) VALUES (?, ?, ?, ?)",
                (channel_id, message_id, text, received_at)
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            # Duplicate message, ignore
            return False

    def get_unprocessed_messages(self, limit):
        conn = self.get_connection()
        cur = conn.execute("SELECT * FROM messages WHERE processed = 0 ORDER BY id LIMIT ?", (limit,))
        return cur.fetchall()

    def update_processed(self, message_id, status):
        conn = self.get_connection()
        conn.execute("UPDATE messages SET processed = ? WHERE id = ?", (status, message_id))
        conn.commit()

    def insert_analysis(self, message_id, ai_output_json):
        conn = self.get_connection()
        conn.execute("INSERT INTO analysis (message_id, ai_output_json) VALUES (?, ?)", (message_id, ai_output_json))
        conn.commit()

    def get_unsent_analysis(self, limit):
        conn = self.get_connection()
        cur = conn.execute("SELECT * FROM analysis WHERE sent_to_telegram = 0 ORDER BY id LIMIT ?", (limit,))
        return cur.fetchall()

    def mark_analysis_sent(self, analysis_id, status):
        conn = self.get_connection()
        conn.execute("UPDATE analysis SET sent_to_telegram = ? WHERE id = ?", (status, analysis_id))
        conn.commit()
