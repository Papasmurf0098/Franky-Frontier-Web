"""Restore/save failures must not discard the working database or last SQL dump."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from franky import state
from franky.store import Store

class StateRecovery(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root=Path(self.folder.name)
        self.store=Store(self.root)
        with self.store.transaction() as conn:
            conn.execute("INSERT INTO meta VALUES ('marker','saved')")
        self.dump=state.save(self.store)
        self.original=self.dump.read_bytes()

    def marker(self):
        with self.store.reader() as conn:
            return conn.execute("SELECT value FROM meta WHERE key='marker'").fetchone()[0]

    def test_bad_and_incomplete_dumps_leave_working_database_and_sibling_untouched(self):
        sibling=self.root/"franky.sqlite3.backup"
        sibling.write_bytes(b"independent backup")
        for payload in ("invalid syntax;", "BEGIN TRANSACTION; CREATE TABLE runs(run_id TEXT);",
                        "SELECT 1;", "CREATE TABLE runs(run_id TEXT);",
                        self.original.decode().removesuffix("COMMIT;\n")):
            with self.subTest(payload=payload):
                self.dump.write_text(payload,encoding="utf-8")
                with self.assertRaises(sqlite3.DatabaseError):
                    state.restore(self.root)
                self.assertEqual(self.marker(),"saved")
                self.assertEqual(self.dump.read_text(),payload)
                self.assertEqual(sibling.read_bytes(),b"independent backup")
                self.assertEqual(list(self.root.glob(".franky-restore-*")),[])

    def test_missing_dump_with_working_database_is_not_a_first_run(self):
        self.dump.unlink()
        with self.assertRaises(FileNotFoundError):
            state.restore(self.root)
        self.assertEqual(self.marker(),"saved")

    def test_valid_restore_replaces_only_working_content_not_backup_sibling(self):
        sibling=self.root/"franky.sqlite3.backup"
        sibling.write_bytes(b"keep")
        with self.store.transaction() as conn:
            conn.execute("UPDATE meta SET value='unsaved' WHERE key='marker'")
        self.assertTrue(state.restore(self.root))
        self.assertEqual(self.marker(),"saved")
        self.assertEqual(sibling.read_bytes(),b"keep")
        self.assertEqual(self.dump.read_bytes(),self.original)
        self.assertEqual(list(self.root.glob(".franky-restore-*")),[])

    def test_older_dump_is_accepted_without_optional_newer_tables(self):
        with self.store.transaction() as conn:
            expected_runs={c[1] for c in conn.execute("PRAGMA table_info(runs)")}
            expected_source={c[1] for c in conn.execute("PRAGMA table_info(source_state)")}
            conn.execute("DROP TABLE headlines")
            conn.execute("DROP TABLE catalog_observations")
        state.save(self.store)
        legacy=self.dump.read_text(encoding="utf-8").replace("  num_headlines INTEGER DEFAULT 0,\n","").replace("  retry_not_before TEXT,\n","").replace(",\n  coverage_partial INTEGER CHECK(coverage_partial IN (0,1))","")
        self.dump.write_text(legacy,encoding="utf-8")
        self.assertTrue(state.restore(self.root))
        migrated=Store(self.root)
        with migrated.reader() as conn:
            self.assertIsNotNone(conn.execute("SELECT name FROM sqlite_master WHERE name='headlines'").fetchone())
            self.assertEqual(expected_runs,{c[1] for c in conn.execute("PRAGMA table_info(runs)")})
            self.assertEqual(expected_source,{c[1] for c in conn.execute("PRAGMA table_info(source_state)")})
        self.assertEqual(self.marker(),"saved")

    def test_save_failure_keeps_last_dump_and_cleans_temp(self):
        with self.store.transaction() as conn:
            conn.execute("UPDATE meta SET value='new' WHERE key='marker'")
        with mock.patch.object(Path,"replace",side_effect=OSError("simulated publication failure")):
            with self.assertRaises(OSError):
                state.save(self.store)
        self.assertEqual(self.dump.read_bytes(),self.original)
        self.assertEqual(list(self.root.glob(".franky-save-*")),[])
        self.assertEqual(list(self.root.glob("franky.sql.partial")),[])
        self.assertEqual(self.marker(),"new")

    def test_locked_destination_fails_without_deleting_or_overwriting(self):
        lock=sqlite3.connect(str(self.store.db_path))
        try:
            lock.execute("BEGIN IMMEDIATE")
            lock.execute("UPDATE meta SET value='locked' WHERE key='marker'")
            with mock.patch.object(state,"RESTORE_BUSY_SECONDS",0.01,create=True):
                with self.assertRaises(sqlite3.OperationalError):
                    state.restore(self.root)
            lock.commit()
        finally:
            lock.close()
        self.assertEqual(self.marker(),"locked")
        self.assertEqual(self.dump.read_bytes(),self.original)

    def test_streamed_dump_keeps_one_read_snapshot_during_a_writer_commit(self):
        original_connect=sqlite3.connect
        store=self.store
        class InterleavedDump:
            def __init__(self,conn): self.conn=conn
            def __getattr__(self,name): return getattr(self.conn,name)
            def iterdump(self):
                changed=False
                for line in self.conn.iterdump():
                    yield line
                    if not changed and line.startswith("CREATE TABLE"):
                        changed=True
                        with original_connect(str(store.db_path)) as writer:
                            writer.execute("UPDATE meta SET value='during-save' WHERE key='marker'")
        with mock.patch.object(state.sqlite3,"connect",side_effect=lambda *a,**k:InterleavedDump(original_connect(*a,**k))):
            state.save(store)
        self.assertEqual(self.marker(),"during-save")
        with tempfile.TemporaryDirectory() as tmp:
            other=Path(tmp)
            (other/state.DUMP_NAME).write_bytes(self.dump.read_bytes())
            self.assertTrue(state.restore(other))
            restored=Store(other)
            with restored.reader() as conn:
                self.assertEqual(conn.execute("SELECT value FROM meta WHERE key='marker'").fetchone()[0],"saved")

    def test_missing_or_partial_working_database_cannot_replace_dump(self):
        self.store.db_path.unlink()
        with self.assertRaises(FileNotFoundError):
            state.save(self.store)
        self.assertFalse(self.store.db_path.exists())
        with sqlite3.connect(str(self.store.db_path)) as conn:
            conn.execute("CREATE TABLE unrelated(x)")
        with self.assertRaises(sqlite3.DatabaseError):
            state.save(self.store)
        self.assertEqual(self.dump.read_bytes(),self.original)

    def test_symlinked_working_path_is_not_overwritten(self):
        other=self.root/"independent.sqlite3"
        self.store.db_path.replace(other)
        self.store.db_path.symlink_to(other)
        old=other.read_bytes()
        with self.assertRaises(sqlite3.DatabaseError):
            state.restore(self.root)
        with self.assertRaises(FileNotFoundError):
            state.save(self.store)
        self.assertEqual(other.read_bytes(),old)
        self.assertEqual(self.dump.read_bytes(),self.original)

    def test_orphan_sidecar_is_not_applied_to_new_database(self):
        self.store.db_path.unlink()
        wal=Path(str(self.store.db_path)+"-wal")
        wal.write_bytes(b"orphaned SQLite sidecar")
        with self.assertRaises(sqlite3.DatabaseError):
            state.restore(self.root)
        self.assertFalse(self.store.db_path.exists())
        self.assertEqual(wal.read_bytes(),b"orphaned SQLite sidecar")
        self.assertEqual(self.dump.read_bytes(),self.original)
