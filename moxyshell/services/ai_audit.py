"""Opt-in local action metadata; not a tamper-proof security log."""
import os
import re
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from moxyshell.services import ai_gateway, ai_actions

AUDIT_ACTIONS = frozenset(ai_actions.ACTIONS) | {"create-text-file", "revise-text-copy"}
MAX_RECORDS = 500
MAX_VIEW = 100
_STATES = {"approved", "completed", "failed", "interrupted"}
_ID = re.compile(r"[0-9a-f]{32}", re.ASCII)
_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\+00:00", re.ASCII)


class AuditError(ai_gateway.AIError):
    pass


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class AuditStore:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else Path.home() / ".moxyshell" / "ai-actions.sqlite3"

    def _connect(self, *, write, create=False):
        if self.path.is_symlink() or (self.path.exists() and not self.path.is_file()):
            raise AuditError("Audit path is not a regular file")
        if create:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            try:
                fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                pass
            else:
                os.close(fd)
        uri = self.path.absolute().as_uri() + ("?mode=rw" if write else "?mode=ro")
        connection = sqlite3.connect(uri, uri=True, timeout=2)
        try:
            connection.execute("PRAGMA trusted_schema=OFF")
        except BaseException:
            connection.close()
            raise
        return connection

    def start(self, action):
        if not isinstance(action, str) or action not in AUDIT_ACTIONS:
            raise AuditError("Unsupported audit action")
        record_id = uuid.uuid4().hex
        try:
            with closing(self._connect(write=True, create=True)) as db, db:
                db.execute("""CREATE TABLE IF NOT EXISTS action_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    record_id TEXT NOT NULL UNIQUE,
                    approved_at TEXT NOT NULL,
                    action TEXT NOT NULL,
                    status TEXT NOT NULL,
                    finished_at TEXT
                )""")
                db.execute("INSERT INTO action_events(record_id, approved_at, action, status) VALUES (?, ?, ?, ?)",
                           (record_id, _now(), action, "approved"))
                db.execute("""DELETE FROM action_events WHERE sequence IN (
                    SELECT sequence FROM action_events ORDER BY sequence DESC LIMIT -1 OFFSET ?
                )""", (MAX_RECORDS,))
        except (OSError, sqlite3.Error, ValueError):
            raise AuditError("Could not record approval; no action executed") from None
        return record_id

    def finish(self, record_id, status):
        if not isinstance(record_id, str) or not _ID.fullmatch(record_id) or not isinstance(status, str) or status not in _STATES - {"approved"}:
            raise AuditError("Invalid audit completion")
        try:
            with closing(self._connect(write=True)) as db, db:
                result = db.execute("""UPDATE action_events SET status=?, finished_at=?
                    WHERE record_id=? AND status='approved'""", (status, _now(), record_id))
                if result.rowcount != 1:
                    raise AuditError("Audit approval record unavailable")
        except (OSError, sqlite3.Error, ValueError):
            raise AuditError("Could not update audit completion") from None

    def recent(self, limit=20):
        if type(limit) is not int or not 1 <= limit <= MAX_VIEW:
            raise AuditError("Audit limit must be 1–100")
        if not self.path.exists() and not self.path.is_symlink():
            return []
        try:
            with closing(self._connect(write=False)) as db:
                rows = db.execute("""SELECT record_id, approved_at, action, status, finished_at
                    FROM action_events ORDER BY sequence DESC LIMIT ?""", (limit,)).fetchall()
        except (OSError, sqlite3.Error, ValueError):
            raise AuditError("Could not read local audit records") from None
        for record_id, approved, action, status, finished in rows:
            if (not isinstance(record_id, str) or not _ID.fullmatch(record_id)
                    or not isinstance(approved, str) or not _TIME.fullmatch(approved)
                    or not isinstance(action, str) or action not in AUDIT_ACTIONS
                    or not isinstance(status, str) or status not in _STATES
                    or (status == "approved" and finished is not None)
                    or (status != "approved" and
                        (not isinstance(finished, str) or not _TIME.fullmatch(finished)))):
                raise AuditError("Invalid local audit record")
        return rows


def render(rows):
    if not rows:
        return "No local AI action audit records."
    lines = ["MOXYSHELL LOCAL AI ACTION AUDIT", "UTC timestamps; approved without completion means outcome unknown.", ""]
    for record_id, approved, action, status, finished in rows:
        lines.append(f"{approved}  {action}  {status}  {record_id}")
        if finished:
            lines.append(f"  Finished: {finished}")
    return "\n".join(lines)
