"""Local-only Git and snapshot boundary regressions; never contact the production repo."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import sqlite3

from franky.site import build_site
from franky import state
from .helpers import FIXED_NOW, temp_store
from . import test_web_only as web

REPO = Path(__file__).resolve().parent.parent


@unittest.skipUnless(shutil.which("git"), "needs git")
class HistoryBranchGuards(unittest.TestCase):
    # Reuse the isolated bare-remote fixture, not its actual test methods.
    setUp = web.StateBranch.setUp
    git = web.StateBranch.git
    fresh_checkout = web.StateBranch.fresh_checkout
    state = web.StateBranch.state

    def seed_history(self):
        result = self.state("restore")
        self.assertEqual(result.returncode, 0, result.stderr)
        state = self.work / ".state"
        (state / "franky.sql").write_text("saved history", encoding="utf-8")
        result = self.state("save")
        self.assertEqual(result.returncode, 0, result.stderr)
        return state

    def replace_remote_dump(self, kind):
        state = self.seed_history()
        dump = state / "franky.sql"
        dump.unlink()
        if kind == "empty":
            dump.touch()
        elif kind == "directory":
            dump.mkdir()
            (dump / "unexpected").write_text("not a dump")
        elif kind == "symlink":
            (state / "other.sql").write_text("not the canonical dump")
            dump.symlink_to("other.sql")
        # Intentionally create the damaged fixture in a disposable remote.
        self.git("add", "-A", cwd=state)
        self.git("-c", "user.name=t", "-c", "user.email=t@t.test",
                 "commit", "-qm", "damaged test fixture", cwd=state)
        self.git("push", "--quiet", "origin", "HEAD:refs/heads/scan-state", cwd=state)

    def assert_bad_remote_refused(self, kind):
        self.replace_remote_dump(kind)
        before = self.git("rev-parse", "scan-state", cwd=self.remote)
        runner = self.fresh_checkout("next")
        result = self.state("restore", cwd=runner)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("Saved history dump", result.stderr)
        self.assertNotIn("Starting a new history", result.stdout)
        self.assertEqual(self.git("rev-parse", "scan-state", cwd=self.remote), before)

    def test_existing_branch_without_dump_never_becomes_first_scan(self):
        self.assert_bad_remote_refused("missing")

    def test_existing_branch_with_empty_dump_is_refused(self):
        self.assert_bad_remote_refused("empty")

    def test_existing_branch_with_directory_dump_is_refused(self):
        self.assert_bad_remote_refused("directory")

    def test_existing_branch_with_symlink_dump_is_refused(self):
        self.assert_bad_remote_refused("symlink")

    def test_existing_branch_cannot_save_missing_empty_or_symlink_dump(self):
        state = self.seed_history()
        before = self.git("rev-parse", "scan-state", cwd=self.remote)
        dump = state / "franky.sql"
        for kind in ("missing", "empty", "symlink"):
            with self.subTest(kind=kind):
                dump.unlink(missing_ok=True)
                if kind == "empty":
                    dump.touch()
                elif kind == "symlink":
                    (state / "other.sql").write_text("other")
                    dump.symlink_to("other.sql")
                result = self.state("save")
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn("Saved history dump", result.stderr)
                self.assertEqual(self.git("rev-parse", "scan-state", cwd=self.remote), before)

    def test_fresh_branch_cannot_commit_ignored_dump(self):
        self.assertEqual(self.state("restore").returncode, 0)
        state = self.work / ".state"
        (state / "franky.sql").write_text("saved history")
        (state / ".gitignore").write_text("franky.sql\n")
        result = self.state("save")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("Saved history dump", result.stderr)
        self.assertNotIn("scan-state", self.git("ls-remote", "origin"))



class DirectHistoryGuards(unittest.TestCase):
    def test_direct_restore_rejects_existing_and_dangling_dump_symlinks(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "other.sql"
            # A valid SQL dump is a stronger test than an unparsable file.
            original = temp_store(self)
            target.write_bytes(state.save(original).read_bytes())
            dump = root / state.DUMP_NAME
            dump.symlink_to(target)
            with self.assertRaisesRegex(sqlite3.DatabaseError, "symlink"):
                state.restore(root)
            self.assertFalse((root / state.DB_NAME).exists())
            target.unlink()
            with self.assertRaisesRegex(sqlite3.DatabaseError, "symlink"):
                state.restore(root)
            self.assertFalse((root / state.DB_NAME).exists())

class SnapshotGuards(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = temp_store(self)
        self.out = Path(temp.name) / "dist"
        with self.store.transaction() as conn:
            for index in range(151):
                conn.execute("""INSERT INTO headlines
                    (url, run_id, date, captured_at, headline, desk, source_name)
                    VALUES (?, 'r', '2026-11-03', '2026-11-03T12:00:00Z', 'Synthetic', 'Industry', 'Example')""",
                    ("https://example.test/%03d" % index,))
        self.rebuild()

    def rebuild(self):
        build_site(self.store, REPO / "site", self.out, repository="owner/repo", now=FIXED_NOW)

    def run_gate(self, state_dir=None):
        args = [sys.executable, "-m", "franky.verify_site", str(self.out)]
        if state_dir is not None:
            args.extend(["--state-dir", str(state_dir)])
        return subprocess.run(args,
                              cwd=REPO, capture_output=True, text=True)

    def edit(self, filename, change):
        path = self.out / filename
        data = json.loads(path.read_text())
        change(data)
        path.write_text(json.dumps(data))

    def assert_rejected(self):
        result = self.run_gate()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("Snapshot verification failed:", result.stderr)
        self.assertNotIn("Synthetic", result.stderr)
        return result.stderr

    def test_valid_built_snapshot_passes_with_exact_counts(self):
        result = self.run_gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("151 Wire headlines", result.stdout)

    def test_missing_required_files_and_invalid_json_fail(self):
        for name in ("index.html", ".nojekyll", "wire-more.json", "data.json"):
            with self.subTest(name=name):
                self.rebuild()
                (self.out / name).unlink()
                self.assert_rejected()
        self.rebuild()
        (self.out / "data.json").write_text("{")
        self.assert_rejected()

    def test_mismatched_archive_identity_schema_counts_and_duplicate_urls_fail(self):
        for key, value in (
            ("generated_at", "2026-11-04T00:00:00Z"),
            ("latest_run_id", "FF-2026-11-04-000000"),
            ("repository", "other/repo"),
            ("schema_version", 99),
            ("base_count", 149),
            ("total_count", 152),
        ):
            with self.subTest(key=key):
                self.rebuild()
                self.edit("wire-more.json", lambda data: data.update({key: value}))
                self.assert_rejected()
        self.rebuild()
        base_url = json.loads((self.out / "data.json").read_text())["headlines"][0]["url"]
        self.edit("wire-more.json", lambda data: data["headlines"][0].update(url=base_url))
        self.assert_rejected()
        self.rebuild()
        self.edit("data.json", lambda data: data.update(schema_version=99))
        self.assert_rejected()

    def test_snapshot_rejects_nonstandard_json_and_different_html(self):
        path = self.out / "data.json"
        data = json.loads(path.read_text())
        data["headlines"][0]["unknown"] = float("nan")
        path.write_text(json.dumps(data))
        self.assert_rejected()
        self.rebuild()
        (self.out / "index.html").write_text("<p>Not this dashboard</p>")
        self.assert_rejected()

    def test_missing_linked_report_is_rejected_but_blank_link_is_allowed(self):
        self.edit("data.json", lambda data: data["summaries"].append({"link_to_report": ""}))
        self.assertEqual(self.run_gate().returncode, 0)
        self.edit("data.json", lambda data: data["summaries"].append(
            {"link_to_report": "reports/FF-2026-11-03-120000.md"}))
        self.assert_rejected()
        report = self.out / "reports/FF-2026-11-03-120000.md"
        report.write_text("Synthetic report")
        self.assertEqual(self.run_gate().returncode, 0)
        report.unlink()
        report.symlink_to("../index.html")
        self.assert_rejected()

    def test_verified_identity_matches_all_unbounded_database_collections(self):
        with self.store.transaction() as conn:
            conn.execute("INSERT INTO foundational_tools (tool_id,tool_name) VALUES ('synthetic-tool','Synthetic')")
        self.rebuild()
        self.assertEqual(self.run_gate(self.store.data_dir).returncode, 0)
        # The two files still agree on counts, but lose a real retained URL.
        self.edit("wire-more.json", lambda data: data.update(headlines=[], total_count=150))
        self.assertEqual(self.run_gate().returncode, 0)
        result = self.run_gate(self.store.data_dir)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Saved Wire identities do not match", result.stderr)
        self.rebuild()
        self.edit("data.json", lambda data: data["headlines"][0].update(url="https://example.test/replaced"))
        result = self.run_gate(self.store.data_dir)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Saved Wire identities do not match", result.stderr)
        self.rebuild()
        self.edit("data.json", lambda data: data.update(foundationalTools=[]))
        result = self.run_gate(self.store.data_dir)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Saved collection identities do not match", result.stderr)

    def test_missing_working_database_does_not_create_one(self):
        with TemporaryDirectory() as temp:
            result = self.run_gate(temp)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Working history database", result.stderr)
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_workflow_gate_precedes_history_save_and_publication(self):
        workflow = (REPO / ".github/workflows/scan.yml").read_text()
        gate = "python3 -m franky.verify_site dist --state-dir .state"
        self.assertIn(gate, workflow)
        self.assertLess(workflow.index(gate), workflow.index("ci/state.sh save"))
        self.assertLess(workflow.index(gate), workflow.index("ci/publish.sh dist"))
