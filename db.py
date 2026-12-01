import sqlite3
from pathlib import Path
from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sender TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    received_at TEXT DEFAULT CURRENT_TIMESTAMP,
    score REAL NOT NULL,
    verdict TEXT NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'quarantined',
    label INTEGER,
    reviewed_verdict TEXT
);

CREATE TABLE IF NOT EXISTS gmail_account (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    email TEXT NOT NULL,
    app_password TEXT NOT NULL,
    connected_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


def get_db():
    if 'db' not in g:
        path = Path(current_app.instance_path)
        path.mkdir(parents=True, exist_ok=True)
        db_file = path / current_app.config['DATABASE']
        g.db = sqlite3.connect(str(db_file))
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        db = get_db()
        db.executescript(SCHEMA)
        db.commit()


def save_gmail_account(email_address, app_password):
    db = get_db()
    db.execute(
        'INSERT OR REPLACE INTO gmail_account (id, email, app_password) VALUES (1, ?, ?)',
        (email_address, app_password)
    )
    db.commit()


def get_saved_gmail_account():
    db = get_db()
    row = db.execute('SELECT email, app_password FROM gmail_account WHERE id = 1').fetchone()
    if row:
        return {'email': row['email'], 'app_password': row['app_password']}
    return None


def clear_gmail_account():
    db = get_db()
    db.execute('DELETE FROM gmail_account WHERE id = 1')
    db.commit()
