"""Carry scan history from one GitHub Actions run to the next.

A runner is thrown away after every job, so nothing it writes survives on its own. The history
lives as a plain SQL text file on the repo's scan-state branch (ci/state.sh fetches and pushes
it). Text instead of a database file means each scan is a small, readable diff, and git can show
what changed and when.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path

from .store import Store

DUMP_NAME = "franky.sql"
DB_NAME = "franky.sqlite3"
# The working database is rebuilt every run, so only the text version belongs in git.
STATE_GITIGNORE = "*.sqlite3\n*.sqlite3-*\nscan.lock\n"
RESTORE_BUSY_SECONDS = 5.0
# These existed before Wire and catalog migrations. Do not silently initialize
# these core tables after restoring an empty or partial dump.
CORE_TABLES = {
    "runs": {"run_id", "status", "started_at", "run_date"},
    "findings": {"finding_id", "source_url", "run_id"},
    "watchlist": {"watch_id", "source_url", "run_id"},
    "seen_items": {"url", "source_url", "last_seen"},
    "source_state": {"url", "name"},
    "meta": {"key", "value"},
    "foundational_tools": {"tool_id", "tool_name"},
}


def _validate_core_history(conn: sqlite3.Connection) -> None:
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table, required in CORE_TABLES.items():
        if table not in tables or not required.issubset(
            row[1] for row in conn.execute("PRAGMA table_info(%s)" % table)
        ):
            raise sqlite3.DatabaseError("History lacks core table or columns: %s" % table)
    if conn.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
        raise sqlite3.DatabaseError("History did not pass SQLite quick_check.")


def _validate_restored(conn: sqlite3.Connection) -> None:
    if conn.in_transaction:
        raise sqlite3.DatabaseError("Saved SQL ended inside an unfinished transaction.")
    _validate_core_history(conn)


def _restore_database(source: sqlite3.Connection, destination: Path) -> None:
    deadline = time.monotonic() + RESTORE_BUSY_SECONDS

    def progress(status, remaining, total):
        # SQLite primary result codes 5 (BUSY) and 6 (LOCKED); Python 3.9
        # does not expose every sqlite3 result-code constant.
        if (status & 0xFF) in (5, 6) and time.monotonic() >= deadline:
            raise sqlite3.OperationalError("Working history database is busy; restore was not completed.")

    # SQLite's backup API writes the destination in a transaction, rolling it
    # back if the copy is abandoned. Never unlink the existing database or WAL.
    with closing(sqlite3.connect(str(destination), timeout=min(1.0, RESTORE_BUSY_SECONDS))) as target:
        source.backup(target, pages=128, progress=progress, sleep=0.05)


def restore(state_dir: Path) -> bool:
    """Validate an isolated import before replacing working history.

    False means genuinely no saved or working database. A damaged or missing
    dump alongside existing working history fails closed; no wildcard deletion.
    """
    state_dir = Path(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    dump, database = state_dir / DUMP_NAME, state_dir / DB_NAME
    sidecars = [Path(str(database) + suffix) for suffix in ("-wal", "-shm", "-journal")]
    if database.is_symlink() or any(path.is_symlink() for path in sidecars):
        raise sqlite3.DatabaseError("Working history path is a symlink; restore refused.")
    if dump.is_symlink():
        raise sqlite3.DatabaseError("Saved history dump is a symlink; restore refused.")
    if not dump.exists():
        if database.exists() or any(path.exists() for path in sidecars):
            raise FileNotFoundError("Saved SQL is missing but a working history database exists; refusing to start over.")
        return False
    if not database.exists() and any(path.exists() for path in sidecars):
        raise sqlite3.DatabaseError("Working database is missing but SQLite sidecars exist; restore needs manual recovery.")
    # A private, unique staging file lives on the same executor and is covered
    # by the existing SQLite ignore pattern.
    with tempfile.NamedTemporaryFile(prefix=".franky-restore-", suffix=".sqlite3", dir=state_dir, delete=False) as f:
        staged = Path(f.name)
    try:
        with closing(sqlite3.connect(str(staged))) as source:
            source.executescript(dump.read_text(encoding="utf-8"))
            _validate_restored(source)
            _restore_database(source, database)
    finally:
        # Only files of this exact staging database, never a user's other DB copies.
        for suffix in ("", "-wal", "-shm", "-journal"):
            Path(str(staged) + suffix).unlink(missing_ok=True)
    return True


def save(store: Store) -> Path:
    """Stream one consistent SQL snapshot; replace the prior dump only on success."""
    state_dir = Path(store.data_dir)
    dump = state_dir / DUMP_NAME
    partial = None
    if store.db_path.is_symlink() or not store.db_path.is_file():
        raise FileNotFoundError("Working history database is missing or symlinked; refusing to replace saved SQL.")
    try:
        with closing(sqlite3.connect(store.db_path.resolve().as_uri() + "?mode=rw", uri=True)) as conn:
            conn.execute("BEGIN")  # Pin a read snapshot while iterdump enumerates tables.
            _validate_core_history(conn)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                             prefix=".franky-save-", suffix=".sqlite3-dump",
                                             dir=state_dir, delete=False) as f:
                partial = Path(f.name)
                for line in conn.iterdump():
                    f.write(line + "\n")
                f.flush()
                os.fsync(f.fileno())
            conn.rollback()
        partial.replace(dump)
    finally:
        if partial is not None:
            partial.unlink(missing_ok=True)
    (state_dir / ".gitignore").write_text(STATE_GITIGNORE, encoding="utf-8")
    return dump
