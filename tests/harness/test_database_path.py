"""The diagnostic and the live store must accept the same database locations."""

from contextlib import closing, redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from harness.__main__ import doctor, main
from harness.contracts import HarnessError, ROOT
from harness.store import Store


class DatabasePathTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name).resolve()

    def check_path(self, path, allowed):
        with patch("harness.store.sqlite3.connect") as connect:
            result = doctor(path)
            connect.assert_not_called()
        check = next(c for c in result["checks"] if c["check"] == "database_path")
        self.assertEqual(check["ok"], allowed, check)
        self.assertEqual(result["ok"], allowed, result)
        if allowed:
            self.assertEqual(check["detail"], str(Path(path).expanduser().resolve()))
        else:
            with self.assertRaisesRegex(HarnessError, check["detail"]):
                Store(path)

    def test_relative_file_in_non_repository_cwd(self):
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.folder)
        self.check_path("project.sqlite", True)
        self.assertEqual(list(self.folder.iterdir()), [])
        with closing(Store("project.sqlite")) as store:
            self.assertEqual(store.path, self.folder / "project.sqlite")
        self.check_path("project.sqlite", True)

    def test_other_repositories_and_worktrees(self):
        for kind in ("repository", "worktree"):
            with self.subTest(kind=kind):
                root = self.folder / kind
                nested = root / "subfolder"
                nested.mkdir(parents=True)
                marker = root / ".git"
                if kind == "repository":
                    marker.mkdir()
                else:
                    marker.write_text("gitdir: ../metadata", encoding="utf-8")
                self.check_path(nested / "project.sqlite", False)
                self.assertEqual(list(nested.iterdir()), [])

    def test_source_tree_without_git_metadata(self):
        with patch("harness.store.ROOT", self.folder):
            self.check_path(self.folder / "project.sqlite", False)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_directory_alias_into_repository(self):
        root = self.folder / "checkout"
        (root / ".git").mkdir(parents=True)
        alias = self.folder / "alias"
        try:
            alias.symlink_to(root, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"Cannot create a directory symlink: {exc}")
        self.check_path(alias / "project.sqlite", False)
        self.assertFalse((root / "project.sqlite").exists())

    def test_directory_and_missing_parent(self):
        self.check_path(self.folder, False)
        self.check_path(self.folder / "missing" / "project.sqlite", False)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_doctor_returns_json_and_nonzero_status_for_invalid_path(self):
        output = io.StringIO()
        with patch.object(sys, "argv", ["harness", "--db", str(self.folder), "doctor"]):
            with redirect_stdout(output):
                self.assertEqual(main(), 2)
        self.assertFalse(json.loads(output.getvalue())["ok"])

    def test_cli_doctor_and_existing_project_expand_home(self):
        def run(*args):
            output = io.StringIO()
            with patch.object(sys, "argv", ["harness", "--db", "~/project.sqlite", *args]):
                with redirect_stdout(output):
                    self.assertEqual(main(), 0)
            return json.loads(output.getvalue())

        home = str(self.folder)
        with patch.dict(os.environ, HOME=home, USERPROFILE=home):
            self.assertTrue(run("doctor")["ok"])
            self.assertEqual(list(self.folder.iterdir()), [])
            run("init", str(ROOT / "examples/harness/project.json"))
            self.assertTrue((self.folder / "project.sqlite").is_file())
            run("start", "demo")
