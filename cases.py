"""Keep the alerts, the decisions and the record of each decision in a SQLite file."""

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

import pandas as pd

import config
from hyper_export import export

STATUSES = ("new", "investigating", "escalated", "dismissed")
NEEDS_NOTE = ("escalated", "dismissed")
PAGE = 50
SCHEMA = """
CREATE TABLE IF NOT EXISTS alerts (
    id TEXT PRIMARY KEY, source TEXT NOT NULL, ref TEXT NOT NULL, happened_at TEXT NOT NULL,
    sender TEXT, receiver TEXT, amount REAL, currency TEXT, amount_usd REAL,
    score REAL NOT NULL, level TEXT NOT NULL, reasons TEXT NOT NULL, related TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS alert_order ON alerts (status, score DESC);
CREATE INDEX IF NOT EXISTS alert_sender ON alerts (sender);
CREATE INDEX IF NOT EXISTS alert_receiver ON alerts (receiver);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY, alert_id TEXT NOT NULL REFERENCES alerts (id), at TEXT NOT NULL,
    user TEXT NOT NULL, old_status TEXT NOT NULL, new_status TEXT NOT NULL, note TEXT NOT NULL);
"""


def connect():
    config.CASES_DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(config.CASES_DB, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def level(score):
    points = score * 100
    if points >= config.RISK_CRITICAL_MIN:
        return "CRITICAL"
    if points >= config.RISK_HIGH_MIN:
        return "HIGH"
    return "MEDIUM" if points >= config.RISK_MEDIUM_MIN else "LOW"


def save(alerts):
    """Add alerts. A second scan updates the score, but it keeps the status and the record."""
    time, rows = now(), []
    for a in alerts:
        key = "|".join(str(a.get(k)) for k in ("source", "ref", "happened_at", "sender", "receiver", "amount"))
        rows.append({"sender": None, "receiver": None, "amount": None, "currency": None, "amount_usd": None, **a,
                     "id": hashlib.sha256(key.encode()).hexdigest()[:16], "level": level(a["score"]), "time": time,
                     "reasons": json.dumps(a["reasons"]), "related": json.dumps(a["related"])})
    with closing(connect()) as db, db:
        before = db.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
        db.executemany("""
            INSERT INTO alerts (id, source, ref, happened_at, sender, receiver, amount, currency, amount_usd,
                                score, level, reasons, related, created_at, updated_at)
            VALUES (:id, :source, :ref, :happened_at, :sender, :receiver, :amount, :currency, :amount_usd,
                    :score, :level, :reasons, :related, :time, :time)
            ON CONFLICT (id) DO UPDATE SET score = excluded.score, level = excluded.level,
                reasons = excluded.reasons, related = excluded.related""", rows)
        return db.execute("SELECT COUNT(*) FROM alerts").fetchone()[0] - before


def find(status=None, source=None, text=None, page=1, risk=None):
    where, values = ["1 = 1"], []
    for column, value in (("status", status), ("source", source)):
        if value:
            where.append(f"{column} = ?")
            values.append(value)
    if text:
        where.append("(instr(upper(sender), upper(?)) OR instr(upper(receiver), upper(?)) OR ref = ?)")
        values += [text] * 3
    with closing(connect()) as db:
        # These numbers do not use the risk filter, so the user can see what the other levels contain.
        levels = dict(db.execute(f"SELECT level, COUNT(*) FROM alerts WHERE {' AND '.join(where)} GROUP BY level",
                                 values).fetchall())
        if risk:
            where.append("level = ?")
            values.append(risk)
        where = " AND ".join(where)
        total = db.execute(f"SELECT COUNT(*) FROM alerts WHERE {where}", values).fetchone()[0]
        rows = db.execute(f"""SELECT id, source, ref, happened_at, sender, receiver, amount, currency, score, level,
                              reasons, status FROM alerts WHERE {where} ORDER BY source = 'bitcoin', score DESC, id LIMIT ? OFFSET ?""",
                          [*values, PAGE, (page - 1) * PAGE]).fetchall()
    return {"total": total, "page": page, "pages": max(1, -(-total // PAGE)), "levels": levels,
            "alerts": [{**dict(r), "reasons": json.loads(r["reasons"])} for r in rows]}


def get(alert_id):
    """Return one alert with its record and the other alerts of the same accounts."""
    with closing(connect()) as db:
        row = db.execute("SELECT * FROM alerts WHERE id = ?", [alert_id]).fetchone()
        if row is None:
            return None
        alert = {**dict(row), "reasons": json.loads(row["reasons"]), "related": json.loads(row["related"])}
        alert["history"] = [dict(r) for r in db.execute(
            "SELECT at, user, old_status, new_status, note FROM history WHERE alert_id = ? ORDER BY id", [alert_id])]
        accounts = [a for a in (row["sender"], row["receiver"]) if a]
        marks = ", ".join("?" * len(accounts))
        alert["same_accounts"] = [dict(r) for r in db.execute(
            f"""SELECT id, happened_at, sender, receiver, amount, currency, level, status FROM alerts
                WHERE source = ? AND id != ? AND (sender IN ({marks}) OR receiver IN ({marks}))
                ORDER BY score DESC LIMIT 20""", [row["source"], alert_id, *accounts, *accounts])]
    return alert


def decide(alert_id, user, status, note=""):
    """Change the status and add a line to the record. The record is never changed or deleted."""
    note = note.strip() if isinstance(note, str) else ""
    if status not in STATUSES:
        raise ValueError(f"The status must be one of: {', '.join(STATUSES)}")
    if status in NEEDS_NOTE and not note:
        raise ValueError("Write a note that gives the reason for this decision")
    if len(note) > 2000:
        raise ValueError("The note must have 2,000 characters or fewer")
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT status FROM alerts WHERE id = ?", [alert_id]).fetchone()
        if row is None:
            return False
        time = now()
        db.execute("UPDATE alerts SET status = ?, updated_at = ? WHERE id = ?", [status, time, alert_id])
        db.execute("INSERT INTO history (alert_id, at, user, old_status, new_status, note) VALUES (?, ?, ?, ?, ?, ?)",
                   [alert_id, time, user, row["status"], status, note])
    return True


def counts():
    with closing(connect()) as db:
        by_status = dict(db.execute("SELECT status, COUNT(*) FROM alerts GROUP BY status").fetchall())
        by_source = dict(db.execute("SELECT source, COUNT(*) FROM alerts GROUP BY source").fetchall())
    return {"status": {s: by_status.get(s, 0) for s in STATUSES}, "source": by_source}


def tables():
    """The alerts and the record as tables, with the same field names as the other Tableau files."""
    with closing(connect()) as db:
        alerts = pd.read_sql_query("""
            SELECT id AS alertId, source AS datasetSource, ref AS messageId, happened_at AS timestamp,
                   sender AS sourceAccount, receiver AS targetAccount, amount, currency, amount_usd,
                   score AS ModelScore, level AS RiskLevel, reasons AS Reasons, status AS Status,
                   created_at, updated_at FROM alerts ORDER BY score DESC""", db)
        history = pd.read_sql_query("""
            SELECT alert_id AS alertId, at AS decided_at, user, old_status, new_status, note
            FROM history ORDER BY id""", db)
    alerts["Reasons"] = [" ".join(json.loads(r)) for r in alerts["Reasons"]]
    alerts["timestamp"] = pd.to_datetime(alerts["timestamp"], errors="coerce", format="ISO8601")  # Bitcoin has none
    for table, names in ((alerts, ("created_at", "updated_at")), (history, ("decided_at",))):
        for name in names:
            table[name] = pd.to_datetime(table[name], utc=True).dt.tz_localize(None)
    # The scores of two sources come from different models, so the queue has a rank for each source.
    alerts["queue_rank"] = alerts.groupby("datasetSource").cumcount() + 1
    for name in ("amount", "amount_usd"):
        alerts[name] = alerts[name].astype("float64")
    return {"alerts": alerts, "alert_history": history}


def export_tables():
    """Write the alerts and the record for Tableau."""
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, table in tables().items():
        table.to_csv(config.OUTPUT_DIR / f"{name}.csv", index=False)
        export(table, config.HYPER_DIR / f"{name}.hyper", name)
