import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "claude-local-cleanup" / "scripts"))
import cleanup


class CleanupTests(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.home = Path(self.workspace.name).resolve() / "profile with spaces"
        self.home.mkdir()
        self.layout = cleanup.Layout(self.home, "windows")
        self.browser = self.home / "AppData/Local/Google/Chrome/User Data/Default"

    def write(self, relative, content):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def cookie_db(self, partitioned=True):
        path = self.browser / "Network/Cookies"
        path.parent.mkdir(parents=True)
        with contextlib.closing(sqlite3.connect(path)) as db, db:
            if partitioned:
                db.execute("CREATE TABLE cookies (host_key TEXT, top_frame_site_key TEXT, value TEXT)")
                db.executemany("INSERT INTO cookies VALUES (?, ?, ?)", [
                    (".claude.ai", "", "fixture-credential"),
                    ("console.anthropic.com", "", "fixture-credential"),
                    ("tracker.example", "https://claude.ai", "fixture-partitioned"),
                    ("anthropic.com.example", "", "keep-similar"),
                    ("notclaude.ai", "", "keep-lookalike"),
                    ("tracker.example", "https://other.example", "keep-other-partition"),
                ])
            else:
                db.execute("CREATE TABLE cookies (host_key TEXT, value TEXT)")
                db.executemany("INSERT INTO cookies VALUES (?, ?)", [
                    ("claude.com", "fixture-credential"), ("example.com", "keep")
                ])
        return path

    def select(self, kind):
        return [item.id for item in cleanup.inventory(self.layout).items if item.kind == kind]

    def clean(self, selection):
        preview = cleanup.plan(self.layout, selection)
        with patch("cleanup.running_applications", return_value=set()):
            return cleanup.apply(self.layout, selection, preview.confirmation)

    def test_audit_has_choices_and_does_not_reveal_or_change_secrets(self):
        credentials = self.write(".claude/.credentials.json", '{"claudeAiOauth":{"accessToken":"fixture-secret"}}')
        backup = self.write(".claude.json.backup", '{"oauthAccount":{"secret":"backup-secret"}}')
        originals = [path.read_bytes() for path in (credentials, backup)]
        audit = cleanup.inventory(self.layout)
        report = json.dumps(audit.public(), ensure_ascii=False)
        self.assertNotIn("fixture-secret", report)
        self.assertNotIn("backup-secret", report)
        self.assertEqual(set(audit.protected) & {"projects", "documents", "media", "backups"},
                         {"projects", "documents", "media", "backups"})
        self.assertEqual(len(audit.backups), 1)
        self.assertEqual([path.read_bytes() for path in (credentials, backup)], originals)

    def test_explicit_selection_keeps_unselected_data_and_other_login_metadata(self):
        credentials = self.write(".claude/.credentials.json", '{"claudeAiOauth":{"accessToken":"sample"},"mcpOAuth":{"connection":{"token":"keep"}}}')
        backup = self.write(".claude.json.backup", '{"oauthAccount":{"sample":true}}')
        project = self.write("my work/report.txt", "keep")
        log = self.write("AppData/Local/Claude/Logs/chrome-native-host.log", "demo")
        results = self.clean(self.select("json"))
        self.assertEqual([r["status"] for r in results], ["cleared"])
        self.assertEqual(json.loads(credentials.read_text()), {"mcpOAuth": {"connection": {"token": "keep"}}})
        self.assertTrue(backup.is_file() and project.is_file() and log.is_file())

    def test_changed_plan_or_wrong_confirmation_never_applies(self):
        path = self.write(".claude.json", '{"oauthAccount":{"one":true},"prefs":"keep"}')
        selection = self.select("json")
        plan = cleanup.plan(self.layout, selection)
        path.write_text('{"oauthAccount":{"changed":true},"prefs":"keep"}', encoding="utf-8")
        with self.assertRaises(cleanup.CleanupError):
            cleanup.apply(self.layout, selection, plan.confirmation)
        self.assertIn("changed", path.read_text())
        with self.assertRaises(cleanup.CleanupError):
            cleanup.plan(self.layout, [])
        with self.assertRaises(cleanup.CleanupError):
            cleanup.plan(self.layout, ["backups"])

    def test_cookies_are_origin_scoped_including_site_partitions(self):
        db_path = self.cookie_db()
        result, = self.clean(self.select("cookies"))
        self.assertEqual(result["detail"], {"removed": 3, "retained": 3, "remaining_targets": 0})
        with contextlib.closing(sqlite3.connect(db_path)) as db:
            values = {value for (value,) in db.execute("SELECT value FROM cookies")}
        self.assertEqual(values, {"keep-similar", "keep-lookalike", "keep-other-partition"})
        self.assertEqual(self.select("cookies"), [])

    def test_legacy_cookies_work_and_live_browser_blocks_changes(self):
        db_path = self.cookie_db(partitioned=False)
        selected = self.select("cookies")
        preview = cleanup.plan(self.layout, selected)
        old_db = db_path.read_bytes()
        with patch("cleanup.running_applications", return_value={"chrome.exe"}):
            result, = cleanup.apply(self.layout, selected, preview.confirmation)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(old_db, db_path.read_bytes())
        result, = self.clean(selected)
        self.assertEqual(result["detail"]["retained"], 1)

    def test_removes_only_identified_indexeddb_and_skips_shared_storage(self):
        target = self.write("AppData/Local/Google/Chrome/User Data/Default/IndexedDB/https_claude.ai_0.indexeddb.leveldb/0001.log", "fixture")
        other = self.write("AppData/Local/Google/Chrome/User Data/Default/IndexedDB/https_notclaude.ai_0.indexeddb.leveldb/0001.log", "keep")
        shared = self.write("AppData/Local/Google/Chrome/User Data/Default/Local Storage/leveldb/0001.log", "keep")
        result, = self.clean(self.select("origin"))
        self.assertEqual(result["status"], "cleared")
        self.assertFalse(target.parent.exists())
        self.assertTrue(other.exists() and shared.exists())

    def test_macos_and_custom_configuration_paths(self):
        path = self.write("Library/Application Support/Claude/config.json", '{"lastKnownAccountUuid":"fixture", "locale":"zh"}')
        custom = self.write("configuration with spaces/.credentials.json", '{"claudeAiOauth":{"accessToken":"fixture"}}')
        self.layout = cleanup.Layout(self.home, "macos", custom.parent)
        self.assertEqual(len(self.select("json")), 2)
        self.clean(self.select("json"))
        self.assertEqual(json.loads(path.read_text()), {"locale": "zh"})
        self.assertEqual(json.loads(custom.read_text()), {})

    def test_symlink_and_cache_backups_are_not_candidates(self):
        external = self.write("outside/project.txt", "keep")
        log = self.home / "AppData/Local/Claude/Logs/chrome-native-host.log"
        log.parent.mkdir(parents=True)
        try:
            log.symlink_to(external)
        except OSError:
            self.skipTest("Symlinks are unavailable with current process privileges")
        target = self.write("AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/Crashpad/backup/project.txt", "keep")
        self.assertEqual(self.select("file"), [])
        self.assertEqual(self.select("cache"), [])
        self.assertTrue(target.exists() and external.exists())

    def test_identity_reset_requires_selection_and_preserves_account_cleanup(self):
        path = self.write(".claude.json", json.dumps({"machineID": "old-machine", "userID": "old-user",
                           "oauthAccount": {"email": "fixture"}, "projects": {"work": {"allowedTools": []}}}))
        backup = self.write(".claude.json.backup", path.read_text())
        original_backup = backup.read_bytes()
        audit = cleanup.inventory(self.layout)
        rotation = [item for item in audit.items if item.kind == "identity"]
        self.assertEqual(len(rotation), 1)
        self.assertEqual(rotation[0].public()["recommendation"], "可选，单独选择")
        self.assertEqual(json.loads(path.read_text())["machineID"], "old-machine")
        with patch("cleanup.running_applications", return_value=set()):
            chosen = [item.id for item in audit.items if item.path == path]
            preview = cleanup.plan(self.layout, chosen)
            results = cleanup.apply(self.layout, chosen, preview.confirmation)
        self.assertTrue(all(item["status"] == "cleared" for item in results))
        data = json.loads(path.read_text())
        self.assertRegex(data["machineID"], r"^[a-f0-9]{64}$")
        self.assertRegex(data["userID"], r"^[a-f0-9]{64}$")
        self.assertNotEqual(data["machineID"], data["userID"])
        self.assertEqual(data["projects"], {"work": {"allowedTools": []}})
        self.assertNotIn("oauthAccount", data)
        self.assertEqual(backup.read_bytes(), original_backup)
        self.assertNotIn(data["machineID"], json.dumps(results))

    def test_unknown_backup_inside_cache_is_preserved_even_without_symlinks(self):
        backup = self.write("AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/Cache/data.backup", "keep")
        self.assertEqual(self.select("cache"), [])
        self.assertTrue(backup.exists())

    def test_file_changes_with_preserved_size_and_time_invalidate_plan(self):
        import os
        path = self.write(".claude.json", '{"oauthAccount":"one"}')
        original_stat = path.stat()
        selected = self.select("json")
        preview = cleanup.plan(self.layout, selected)
        path.write_text('{"oauthAccount":"two"}', encoding="utf-8")
        os.utime(path, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
        with patch("cleanup.running_applications", return_value=set()):
            with self.assertRaises(cleanup.CleanupError):
                cleanup.apply(self.layout, selected, preview.confirmation)

    def test_identity_and_signin_do_not_become_enabled_by_recommended_choice(self):
        path = self.write(".claude.json", '{"machineID":"original", "oauthAccount":{"a":1}}')
        audit = cleanup.inventory(self.layout)
        recommended = [item.id for item in audit.items if item.public()["recommendation"].startswith("建议")]
        self.clean(recommended)
        self.assertEqual(json.loads(path.read_text())["machineID"], "original")

    def test_custom_browser_root_and_beta_profiles_are_covered(self):
        target = self.write("my-browser/Profile 2/IndexedDB/https_claude.com_0.indexeddb.leveldb/data", "fixture")
        self.layout = cleanup.Layout(self.home, "windows", browser_roots=(target.parents[3],), browser_processes=("custom-browser",))
        ids = self.select("origin")
        self.assertEqual(len(ids), 1)
        result, = self.clean(ids)
        self.assertEqual(result["status"], "cleared")

    def test_live_write_ahead_log_is_unknown_and_is_not_a_cleanup_item(self):
        db = self.cookie_db()
        journal = db.with_name(db.name + "-wal")
        journal.write_bytes(b"active transaction")
        audit = cleanup.inventory(self.layout)
        self.assertEqual(self.select("cookies"), [])
        self.assertTrue(any(row["path"] == str(db) for row in audit.unverified))

    def test_shared_memory_sidecar_is_verified_before_any_database_write(self):
        import os
        db = self.cookie_db()
        outside = self.write("preserve-shared-memory", "protected content")
        os.link(outside, db.with_name(db.name + "-shm"))
        before = outside.read_bytes()
        self.assertEqual(self.select("cookies"), [])
        self.assertEqual(outside.read_bytes(), before)

    def test_locked_or_invalid_json_does_not_leak_raw_values_in_errors(self):
        path = self.write(".claude.json", '{"oauthAccount":"fixture-secret", broken')
        audit = cleanup.inventory(self.layout)
        self.assertEqual(self.select("json"), [])
        self.assertTrue(path.is_file())
        self.assertNotIn("fixture-secret", json.dumps(audit.public()))

    def test_identity_reset_can_create_missing_application_identifiers(self):
        path = self.write(".claude.json", '{"projects":{"a":1}}')
        result, = self.clean(self.select("identity"))
        self.assertEqual(result["status"], "cleared")
        data = json.loads(path.read_text())
        self.assertRegex(data["machineID"], r"^[a-f0-9]{64}$")
        self.assertRegex(data["userID"], r"^[a-f0-9]{64}$")

    def test_foreign_home_links_are_refused_by_path_validation(self):
        from types import SimpleNamespace
        actual = cleanup.Path.lstat
        target = self.write(".claude.json", '{"oauthAccount":{}}')

        def special_stat(path):
            if path == target.parent:
                return SimpleNamespace(st_mode=0o40755, st_file_attributes=0x400)
            return actual(path)

        with patch.object(cleanup.Path, "lstat", special_stat):
            with self.assertRaises(cleanup.CleanupError):
                cleanup.verified_path(self.home, target)

    def test_plain_file_backup_and_session_names_stay_out_of_log_selection(self):
        backup = self.write("AppData/Local/Claude/Logs/main.backup.log", "keep")
        session = self.write(".claude/projects/work/session.jsonl", "keep")
        audit = cleanup.inventory(self.layout)
        self.assertFalse(any(item.path in (backup, session) for item in audit.items))

    def test_hardlinked_cookie_database_is_never_mutated(self):
        import os
        db = self.cookie_db()
        alias = self.home / "personal-cookie-backup"
        os.link(db, alias)
        audit = cleanup.inventory(self.layout)
        self.assertFalse(any(item.path == db for item in audit.items))
        self.assertTrue(any(row["path"] == str(db) for row in audit.unverified))
        with contextlib.closing(sqlite3.connect(alias)) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM cookies").fetchone()[0], 6)

    def test_process_inspection_failure_keeps_partial_results(self):
        self.write("AppData/Local/Claude/Logs/a.log", "sample")
        self.write("AppData/Local/Claude/Logs/b.log", "sample")
        selection = self.select("file")
        preview = cleanup.plan(self.layout, selection)
        with patch("cleanup.running_applications", side_effect=[set(), cleanup.CleanupError("进程状态不可用")]):
            results = cleanup.apply(self.layout, selection, preview.confirmation)
        self.assertEqual([row["status"] for row in results], ["cleared", "not_completed"])
        self.assertEqual(sum(p.exists() for p in (self.home / "AppData/Local/Claude/Logs").iterdir()), 1)

    def test_custom_configuration_account_file_is_discovered_and_cleaned(self):
        path = self.write("alternate config/.claude.json", '{"oauthAccount":{"a":1},"machineID":"old","prefs":true}')
        self.layout = cleanup.Layout(self.home, "windows", config_dir=path.parent)
        selection = [item.id for item in cleanup.inventory(self.layout).items if item.kind == "json"]
        result, = self.clean(selection)
        self.assertEqual(result["status"], "cleared")
        self.assertEqual(json.loads(path.read_text()), {"machineID": "old", "prefs": True})

    def test_custom_browser_needs_actual_process_guard(self):
        path = self.write("custom browser/Default/IndexedDB/https_claude.ai_0.indexeddb.leveldb/data", "fixture")
        self.layout = cleanup.Layout(self.home, "windows", browser_roots=(path.parents[3],))
        selection = self.select("origin")
        preview = cleanup.plan(self.layout, selection)
        with patch("cleanup.running_applications", return_value=set()):
            result, = cleanup.apply(self.layout, selection, preview.confirmation)
        self.assertEqual(result["status"], "not_completed")
        self.assertTrue(path.exists())
        self.layout = cleanup.Layout(self.home, "windows", browser_roots=(path.parents[3],), browser_processes=("custom-browser",))
        preview = cleanup.plan(self.layout, selection)
        with patch("cleanup.running_applications", return_value={"custom-browser.exe"}):
            result, = cleanup.apply(self.layout, selection, preview.confirmation)
        self.assertEqual(result["status"], "blocked")

    def test_command_entrypoint_audit_preview_apply_and_repeat(self):
        import os
        path = self.write(".claude.json", '{"oauthAccount":{"private":"fixture-secret"},"projects":{"work":true}}')

        def command(argv):
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                status = cleanup.main(argv)
            self.assertEqual(status, 0)
            self.assertNotIn("fixture-secret", stream.getvalue())
            return json.loads(stream.getvalue())

        with patch.object(cleanup.Path, "home", return_value=self.home), patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": ""}), patch("cleanup.running_applications", return_value=set()):
            found = command(["audit"])
            selected = next(item["id"] for item in found["items"] if item["kind"] == "json")
            preview = command(["plan", "--select", selected])
            result = command(["apply", "--select", selected, "--confirm", preview["confirmation"]])
            self.assertEqual(result[0]["status"], "cleared")
            final = command(["audit"])
            self.assertFalse(any(item["id"] == selected for item in final["items"]))
        self.assertEqual(json.loads(path.read_text()), {"projects": {"work": True}})


if __name__ == "__main__":
    unittest.main()
