import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import sys
import unittest
import subprocess
import shutil

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/install.py"
SPEC = importlib.util.spec_from_file_location("installer", SCRIPT)
INSTALLER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(INSTALLER)
VALIDATE_SPEC = importlib.util.spec_from_file_location("validator", SCRIPT.with_name("validate.py"))
VALIDATOR = importlib.util.module_from_spec(VALIDATE_SPEC)
VALIDATE_SPEC.loader.exec_module(VALIDATOR)


def fixture(name):
    return {
        "skill": name,
        "repository": f"https://github.com/NextVariable/{name}",
        "revision": "a" * 40,
        "path": f"skills/{name}",
    }


def fake_fetch(item, checkout):
    source = checkout / item["path"]
    source.mkdir(parents=True)
    (source / "SKILL.md").write_text(item["skill"], encoding="utf-8")
    (source / "LICENSE").write_text("test license", encoding="utf-8")
    return source


class PinnedSourceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "source"
        self.root.mkdir()
        self.git("init", "--quiet")
        self.skill = self.root / "skills/one/SKILL.md"
        self.skill.parent.mkdir(parents=True)
        self.skill.write_text("original", encoding="utf-8")
        self.git("add", "skills")
        self.git("commit", "-qm", "skill source")
        self.pin = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return subprocess.run([
            "git", "-C", str(self.root), "-c", "user.name=Fixture",
            "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgSign=false",
            "-c", f"core.hooksPath={self.root.parent / 'empty-hooks'}", *args,
        ], capture_output=True, text=True, check=True).stdout.strip()

    def test_pin_allows_later_docs_but_rejects_skill_drift(self):
        (self.root / "README.md").write_text("guide", encoding="utf-8")
        self.git("add", "README.md")
        self.git("commit", "-qm", "guide")
        self.assertIn("OK:", VALIDATOR.verify_pinned_skills(self.root, self.pin))
        self.skill.write_text("changed", encoding="utf-8")
        self.git("commit", "-qam", "changed skill")
        with self.assertRaisesRegex(ValueError, "differs from HEAD"):
            VALIDATOR.verify_pinned_skills(self.root, self.pin)

    def test_full_history_requires_existing_reachable_commit_even_for_identical_trees(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            VALIDATOR.verify_pinned_skills(self.root, "0" * 40)
        with self.assertRaisesRegex(ValueError, "must be a commit"):
            VALIDATOR.verify_pinned_skills(self.root, self.git("rev-parse", "HEAD:skills"))
        linked = self.root.parent / "linked"
        self.git("worktree", "add", "-q", "--detach", str(linked), self.pin)
        self.assertIn("OK:", VALIDATOR.verify_pinned_skills(linked, self.pin))
        self.git("commit", "--allow-empty", "-qm", "later metadata")
        with self.assertRaisesRegex(ValueError, "not an ancestor"):
            VALIDATOR.verify_pinned_skills(linked, self.git("rev-parse", "HEAD"))

    def test_incomplete_sources_report_a_skip_without_using_a_parent_repository(self):
        for archive in (self.root.parent / "unpacked", self.root / "nested"):
            archive.mkdir()
            self.assertIn("SKIP:", VALIDATOR.verify_pinned_skills(archive, "0" * 40))
        self.git("commit", "--allow-empty", "-qm", "metadata")
        shallow = self.root.parent / "shallow"
        self.git("clone", "-q", "--depth=1", self.root.resolve().as_uri(), str(shallow))
        self.assertIn("SKIP: shallow", VALIDATOR.verify_pinned_skills(shallow, self.pin))


class FirstRunTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dest = Path(folder.name) / "new project" / "skills"

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--dest", str(self.dest), *args],
            capture_output=True, text=True, timeout=20,
        )

    def test_preview_is_read_only_and_scoped_to_selection(self):
        self.assertEqual(self.cli().returncode, 0)
        self.assertFalse(self.dest.parent.exists())
        existing = self.dest / "global-sales-retention"
        existing.mkdir(parents=True)
        (existing / "mine").write_text("keep")
        self.assertEqual(self.cli("--only", "global-growth-content").returncode, 0)
        conflict = self.cli()
        self.assertEqual(conflict.returncode, 1)
        self.assertIn("docs/upgrading.md", conflict.stderr)
        self.assertNotIn("Add --install", conflict.stdout)
        self.assertEqual((existing / "mine").read_text(), "keep")
        self.assertEqual(list(self.dest.iterdir()), [existing])

    def test_preview_detects_file_in_parent_path(self):
        self.dest.parent.write_text("keep")
        result = self.cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("not a directory", result.stderr)
        self.assertEqual(self.dest.parent.read_text(), "keep")

    def test_install_requires_full_option(self):
        self.assertEqual(self.cli("--i").returncode, 2)
        self.assertFalse(self.dest.exists())

    def test_unknown_name_explains_chat_prefix(self):
        result = self.cli("--only", "$global-sales-retention")
        self.assertEqual(result.returncode, 1)
        self.assertIn("without the $ prefix", result.stderr)
        self.assertIn("global-growth-content", result.stderr)
        self.assertFalse(self.dest.exists())


class InstallerTests(unittest.TestCase):
    def test_shared_snapshot_preserves_five_independent_installations(self):
        catalog = INSTALLER.load_catalog()
        record = INSTALLER.validate_install_record(
            catalog, INSTALLER.ROOT / "validation/accepted-install.json"
        )
        expected = {s["skill"]: s["file_sha256"] for s in record["skills"]}
        names = {s["skill"] for s in catalog}
        self.assertEqual({p.parent.name for p in (INSTALLER.ROOT / "skills").glob("*/SKILL.md")}, names)
        calls = []

        def checkout(item, path):
            calls.append(item["revision"])
            shutil.copytree(INSTALLER.ROOT / "skills", path / "skills", symlinks=True)
            return path / item["path"]

        with tempfile.TemporaryDirectory() as temp:
            for selection in [None, *([name] for name in sorted(names))]:
                dest = Path(temp) / (selection[0] if selection else "all")
                calls.clear()
                chosen = INSTALLER.select(catalog, selection)
                INSTALLER.install(chosen, dest, checkout)
                self.assertEqual(calls, [catalog[0]["revision"]])
                self.assertEqual({p.name for p in dest.iterdir()}, set(selection or names))
                for unit in dest.iterdir():
                    paths = {p.relative_to(unit).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                             for p in unit.rglob("*") if p.is_file()}
                    self.assertEqual(paths, expected[unit.name])
                    header = (unit / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1]
                    self.assertIn(f"name: {unit.name}", header.splitlines())
                    self.assertIn(f"${unit.name}", (unit / "agents/openai.yaml").read_text(encoding="utf-8"))

    def test_mixed_sources_and_revisions_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "catalog.json"
            for field, value in (("repository", "https://github.com/NextVariable/old"), ("revision", "0" * 40)):
                entries = INSTALLER.load_catalog()
                entries[1][field] = value
                path.write_text(json.dumps({"schema_version": 1, "skills": entries}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    INSTALLER.load_catalog(path)

    def test_acceptance_must_match_catalog_revision(self):
        entries = [fixture("one")]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "record.json"
            row = {**entries[0], "format_check": "passed"}
            path.write_text(json.dumps({"skills": [row]}), encoding="utf-8")
            INSTALLER.validate_install_record(entries, path)
            row["revision"] = "b" * 40
            path.write_text(json.dumps({"skills": [row]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "revisions differ"):
                INSTALLER.validate_install_record(entries, path)

    def test_malformed_catalog_returns_a_clear_error(self):
        samples = [
            None,
            [],
            {"schema_version": True, "skills": []},
            {"schema_version": 1, "skills": [None]},
            {"schema_version": 1, "skills": [{"skill": 12}]},
        ]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "catalog.json"
            for sample in samples:
                with self.subTest(sample=sample):
                    path.write_text(json.dumps(sample), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        INSTALLER.load_catalog(path)

    def test_install_excludes_machine_generated_cache(self):
        def with_cache(item, checkout):
            source = fake_fetch(item, checkout)
            (source / "scripts/__pycache__").mkdir(parents=True)
            (source / "scripts/__pycache__/helper.pyc").write_bytes(b"local-machine-cache")
            (source / ".DS_Store").write_bytes(b"desktop-metadata")
            (source / "scripts/helper.py").write_text("print('ready')", encoding="utf-8")
            return source

        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "target"
            INSTALLER.install([fixture("one")], dest, with_cache)
            self.assertTrue((dest / "one/scripts/helper.py").is_file())
            self.assertTrue((dest / "one/LICENSE").is_file())
            self.assertFalse((dest / "one/scripts/__pycache__").exists())
            self.assertFalse((dest / "one/.DS_Store").exists())

    def test_real_checkout_does_not_run_downloaded_hook(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            origin = root / "fixture.git"
            origin.mkdir()
            hooks = root / "trusted-fixture-hooks"
            hooks.mkdir()

            def git(*args):
                return subprocess.run(
                    ["git", "-C", str(origin), "-c", f"core.hooksPath={hooks}", *args],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout.strip()

            git("init", "--quiet")
            git("config", "user.name", "Fixture")
            git("config", "user.email", "fixture@example.invalid")
            source = origin / "skills/one"
            source.mkdir(parents=True)
            (source / "SKILL.md").write_text("fixture", encoding="utf-8")
            (source / "LICENSE").write_text("fixture", encoding="utf-8")
            hostile = origin / ".empty-hooks/post-checkout"
            hostile.parent.mkdir()
            hostile.write_text(
                "#!/bin/sh\nprintf 'executed\\n' > executed-marker.txt\n", encoding="utf-8"
            )
            hostile.chmod(0o755)
            git("add", ".")
            git("update-index", "--chmod=+x", ".empty-hooks/post-checkout")
            git("-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "fixture")
            item = fixture("one")
            item["repository"] = str(origin)[:-4]
            item["revision"] = git("rev-parse", "HEAD")
            checkout = root / "download"
            fetched = INSTALLER.fetch(item, checkout)
            self.assertTrue((fetched / "SKILL.md").is_file())
            self.assertFalse((checkout / "executed-marker.txt").exists())

    def test_select_unknown_is_error(self):
        with self.assertRaises(ValueError):
            INSTALLER.select([fixture("one")], ["missing"])

    def test_existing_directory_is_never_changed(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp)
            existing = dest / "one"
            existing.mkdir()
            (existing / "custom.md").write_text("keep")
            with self.assertRaises(ValueError):
                INSTALLER.install([fixture("one")], dest, fake_fetch)
            self.assertEqual((existing / "custom.md").read_text(), "keep")
            self.assertFalse((existing / "SKILL.md").exists())

    def test_failed_second_download_writes_nothing(self):
        def failing(item, checkout):
            if item["skill"] == "two":
                raise OSError("simulated offline")
            return fake_fetch(item, checkout)

        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "target"
            with self.assertRaises(OSError):
                INSTALLER.install([fixture("one"), fixture("two")], dest, failing)
            self.assertFalse(dest.exists())

    def test_install_copies_only_complete_unit(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "target"
            installed = INSTALLER.install([fixture("one"), fixture("two")], dest, fake_fetch)
            self.assertEqual(installed, ["one", "two"])
            self.assertEqual((dest / "one/SKILL.md").read_text(), "one")
            self.assertTrue((dest / "two/LICENSE").is_file())
            self.assertFalse((dest / ".git").exists())

    def test_reject_traversal_in_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            entries = [fixture(f"skill-{i}") for i in range(5)]
            entries[0]["path"] = "../escape"
            path = Path(temp) / "catalog.json"
            path.write_text(json.dumps({"schema_version": 1, "skills": entries}))
            with self.assertRaisesRegex(ValueError, "unexpected install path"):
                INSTALLER.load_catalog(path)

    def test_missing_license_never_installs(self):
        def incomplete(item, checkout):
            source = fake_fetch(item, checkout)
            (source / "LICENSE").unlink()
            return source

        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "target"
            with self.assertRaises(ValueError):
                INSTALLER.install([fixture("one")], dest, incomplete)
            self.assertFalse(dest.exists())


if __name__ == "__main__":
    unittest.main()
