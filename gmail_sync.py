import email
import html
import imaplib
import re
import sqlite3
from email.header import decode_header
from pathlib import Path

try:
    from .detector import analyze
except ImportError:
    from detector import analyze

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "instance" / "phishguard.sqlite3"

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


def get_connection(db_path=None):
    path = Path(db_path or DEFAULT_DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def decode_mime_words(s):
    if not s:
        return ""
    try:
        decoded_fragments = decode_header(s)
        res = []
        for frag, encoding in decoded_fragments:
            if isinstance(frag, bytes):
                try:
                    res.append(frag.decode(encoding or "utf-8", errors="ignore"))
                except Exception:
                    res.append(frag.decode("latin1", errors="ignore"))
            else:
                res.append(str(frag))
        return "".join(res)
    except Exception:
        return str(s)


def get_email_body(msg):
    body = ""
    try:
        if msg.is_multipart():
            for part in msg.walk():
                ctype = part.get_content_type()
                cdisp = str(part.get("Content-Disposition", ""))
                if ctype == "text/plain" and "attachment" not in cdisp:
                    payload = part.get_payload(decode=True)
                    if payload:
                        body += payload.decode("utf-8", errors="ignore")
                elif ctype == "text/html" and not body and "attachment" not in cdisp:
                    payload = part.get_payload(decode=True)
                    if payload:
                        raw_html = payload.decode("utf-8", errors="ignore")
                        no_scripts = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_html, flags=re.DOTALL | re.IGNORECASE)
                        clean_text = re.sub(r"<[^>]+>", " ", no_scripts)
                        clean_text = html.unescape(clean_text)
                        body = re.sub(r"\s+", " ", clean_text)
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                raw = payload.decode("utf-8", errors="ignore")
                if msg.get_content_type() == "text/html":
                    no_scripts = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.DOTALL | re.IGNORECASE)
                    raw = re.sub(r"<[^>]+>", " ", no_scripts)
                    raw = html.unescape(raw)
                body = re.sub(r"\s+", " ", raw)
    except Exception:
        pass
    return body.strip()


def _parse_email_bytes(raw_bytes):
    msg = email.message_from_bytes(raw_bytes)
    sender = decode_mime_words(msg.get("From", "unknown@gmail.com"))
    subject = decode_mime_words(msg.get("Subject", "Incoming Message"))
    body = get_email_body(msg)
    if not body:
        body = subject or "No body content"
    return {
        "sender": sender,
        "subject": subject,
        "body": body,
        "date": msg.get("Date", "")
    }


# Only the first 64 KB of each message is downloaded: enough for the headers and
# the text/HTML body the classifier reads, without pulling attachments (which made
# a 50-message sync slow and could hit the socket timeout).
MAX_BYTES_PER_MESSAGE = 65536


def verify_gmail_credentials(email_address, app_password):
    clean_password = (app_password or "").replace(" ", "")
    mail = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=30)
    mail.login(email_address, clean_password)
    mail.logout()
    return clean_password


def _select_count(mail, folder):
    """SELECT a folder read-only and return its message count (None on failure)."""
    try:
        res_sel, sel_data = mail.select(folder, readonly=True)
        if res_sel == "OK" and sel_data and sel_data[0] is not None:
            return int(sel_data[0])
    except Exception:
        pass
    return None


def fetch_live_gmail(email_address, app_password, max_emails=50):
    clean_password = (app_password or "").replace(" ", "")
    mail = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=35)
    mail.login(email_address, clean_password)

    # SELECT already reports how many messages the folder holds, so the newest
    # N are simply the last N sequence numbers. This replaces SEARCH ALL, which
    # returned every message id in All Mail (often tens of thousands).
    count = None
    for folder in ['"[Gmail]/All Mail"', "[Gmail]/All Mail", "INBOX"]:
        count = _select_count(mail, folder)
        if count is not None:
            if count == 0 and folder != "INBOX":
                count = _select_count(mail, "INBOX")
            break

    if not count:
        mail.logout()
        return []

    first = max(1, count - max_emails + 1)
    recent_ids = [str(i) for i in range(first, count + 1)]
    fetch_spec = f"(BODY.PEEK[]<0.{MAX_BYTES_PER_MESSAGE}>)"
    results = []

    if recent_ids:
        id_list = f"{first}:{count}"
        try:
            res, data = mail.fetch(id_list, fetch_spec)
            if res == "OK" and data:
                for item in data:
                    if isinstance(item, tuple) and len(item) == 2:
                        try:
                            results.append(_parse_email_bytes(item[1]))
                        except Exception:
                            continue
        except Exception:
            results = []

    if not results:
        for eid in recent_ids:
            try:
                res, data = mail.fetch(eid, fetch_spec)
                if res != "OK" or not data:
                    continue
                for response_part in data:
                    if isinstance(response_part, tuple):
                        results.append(_parse_email_bytes(response_part[1]))
                        break
            except Exception:
                continue

    mail.logout()
    return results


def replace_inbox_with_top_50(db, live_messages):
    """Replace synced inbox rows with the latest 50 live messages, preserving manual overrides."""
    existing_reviews = {
        (r["sender"], r["subject"]): (r["reviewed_verdict"], r["status"])
        for r in db.execute(
            "SELECT sender, subject, reviewed_verdict, status FROM messages WHERE label IS NULL AND reviewed_verdict IS NOT NULL"
        ).fetchall()
    }

    db.execute("DELETE FROM messages WHERE label IS NULL")
    threats_found = 0

    for item in live_messages[-50:]:
        s_sender = item["sender"]
        s_subject = item["subject"]
        s_body = item["body"]
        a = analyze(s_sender, s_subject, s_body)

        override = existing_reviews.get((s_sender, s_subject))
        if override:
            reviewed_verdict, status = override
        else:
            reviewed_verdict = None
            status = "quarantined" if a["verdict"] == "phishing" else ("review" if a["score"] >= 0.35 else "delivered")

        if status == "quarantined":
            threats_found += 1

        db.execute(
            "INSERT INTO messages (sender, subject, body, score, verdict, reason, status, reviewed_verdict) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (s_sender, s_subject, s_body, a["score"], a["verdict"], a["reason"], status, reviewed_verdict),
        )

    db.commit()
    return len(live_messages[-50:]), threats_found


def get_inbox_stats_and_rows(db):
    raw_rows = db.execute("SELECT * FROM messages WHERE label IS NULL ORDER BY id DESC LIMIT 50").fetchall()
    rows = [dict(r) for r in raw_rows]
    total = len(rows)
    return {
        "rows": rows,
        "stats": {
            "total": total,
            "quarantined": sum(1 for r in rows if r["status"] == "quarantined"),
            "review": sum(1 for r in rows if r["status"] == "review"),
            "delivered": sum(1 for r in rows if r["status"] == "delivered"),
        },
    }


def save_account_standalone(email_address, app_password, db_path=None):
    with get_connection(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO gmail_account (id, email, app_password) VALUES (1, ?, ?)",
            (email_address, app_password),
        )
        conn.commit()


def get_saved_account_standalone(db_path=None):
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT email, app_password FROM gmail_account WHERE id = 1").fetchone()
        return {"email": row["email"], "app_password": row["app_password"]} if row else None


def clear_account_standalone(db_path=None):
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM gmail_account WHERE id = 1")
        conn.commit()
