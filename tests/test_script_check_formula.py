# SPDX-License-Identifier: Apache-2.0
"""Tests of the formula check that need no Homebrew: the selection and the order of steps."""

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_formula


def git(root: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", *arguments],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def commit(root: Path, files: dict[str, str | None]) -> str:
    """Writes or deletes the files, commits them and returns the commit."""
    for name, text in files.items():
        path = root / name
        if text is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git(root, "add", "--all")
    git(
        root,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.com",
        "commit",
        "--message",
        "chore: change",
    )
    return git(root, "rev-parse", "HEAD")


class SelectionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        git(self.root, "init", "--quiet", "--initial-branch", "main")
        self.first = commit(
            self.root,
            {"Formula/alpha.rb": "class Alpha < Formula\nend\n", "README.md": "x\n"},
        )

    def test_changed_formula_is_selected(self) -> None:
        second = commit(self.root, {"Formula/beta.rb": "class Beta < Formula\nend\n"})
        names = check_formula.changed_formulae(self.root, self.first, second)
        self.assertEqual(names, ["beta"])

    def test_other_files_are_not_selected(self) -> None:
        second = commit(self.root, {"README.md": "y\n"})
        self.assertEqual(
            check_formula.changed_formulae(self.root, self.first, second), []
        )

    def test_deleted_formula_is_not_selected(self) -> None:
        second = commit(self.root, {"Formula/alpha.rb": None, "Formula/beta.rb": "b\n"})
        self.assertEqual(
            check_formula.changed_formulae(self.root, self.first, second), ["beta"]
        )

    def test_empty_base_selects_every_formula(self) -> None:
        second = commit(self.root, {"Formula/beta.rb": "b\n"})
        names = check_formula.changed_formulae(self.root, "", second)
        self.assertEqual(names, ["alpha", "beta"])

    def test_zero_base_selects_every_formula(self) -> None:
        names = check_formula.changed_formulae(self.root, "0" * 40, self.first)
        self.assertEqual(names, ["alpha"])

    def test_unknown_base_selects_every_formula(self) -> None:
        names = check_formula.changed_formulae(self.root, "f" * 40, self.first)
        self.assertEqual(names, ["alpha"])

    def test_unknown_head_is_an_error(self) -> None:
        with self.assertRaises(check_formula.CheckError):
            check_formula.changed_formulae(self.root, self.first, "f" * 40)

    def test_no_formula_directory_selects_nothing(self) -> None:
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        root = Path(other.name)
        git(root, "init", "--quiet", "--initial-branch", "main")
        head = commit(root, {"README.md": "x\n"})
        self.assertEqual(check_formula.changed_formulae(root, "", head), [])


class NamesTest(unittest.TestCase):
    def test_names_are_sorted_and_unique(self) -> None:
        paths = ["Formula/b.rb", "Formula/a.rb", "Formula/a.rb", "README.md"]
        self.assertEqual(check_formula.formula_names(paths), ["a", "b"])

    def test_nested_path_is_an_error(self) -> None:
        with self.assertRaises(check_formula.CheckError):
            check_formula.formula_names(["Formula/g/gitcd.rb"])

    def test_unexpected_name_is_an_error(self) -> None:
        with self.assertRaises(check_formula.CheckError):
            check_formula.formula_names(["Formula/Bad Name.rb"])

    def test_file_that_is_not_ruby_is_ignored(self) -> None:
        self.assertEqual(check_formula.formula_names(["Formula/notes.txt"]), [])


class RunTest(unittest.TestCase):
    def runner(
        self, failing: Sequence[str] = ()
    ) -> tuple[list[list[str]], check_formula.Runner]:
        calls: list[list[str]] = []

        def run(command: Sequence[str]) -> int:
            calls.append(list(command))
            return 1 if any(word in command for word in failing) else 0

        return calls, run

    def run_quiet(
        self, names: list[str], run: check_formula.Runner, taps: list[str]
    ) -> int:
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            return check_formula.run_checks(names, run, lambda: taps)

    def test_steps_run_in_order_and_the_tap_is_removed(self) -> None:
        calls, run = self.runner()
        self.assertEqual(self.run_quiet(["gitcd"], run, []), 0)
        verbs = [command[1] for command in calls]
        self.assertEqual(
            verbs,
            ["tap", "trust", "audit", "style", "install", "test", "untrust", "untap"],
        )

    def test_a_failing_step_fails_the_check_but_the_rest_runs(self) -> None:
        calls, run = self.runner(failing=["audit"])
        self.assertEqual(self.run_quiet(["gitcd"], run, []), 1)
        self.assertIn(["brew", "test", "ostendorf-cloud/tap/gitcd"], calls)
        self.assertEqual(calls[-1][1], "untap")

    def test_no_formula_runs_no_command(self) -> None:
        calls, run = self.runner()
        self.assertEqual(self.run_quiet([], run, []), 0)
        self.assertEqual(calls, [])

    def test_an_existing_tap_is_an_error(self) -> None:
        calls, run = self.runner()
        self.assertEqual(self.run_quiet(["gitcd"], run, ["ostendorf-cloud/tap"]), 2)
        self.assertEqual(calls, [])

    def test_every_formula_is_checked_after_one_fails(self) -> None:
        calls, run = self.runner(failing=["ostendorf-cloud/tap/a"])
        self.assertEqual(self.run_quiet(["a", "b"], run, []), 1)
        self.assertIn(["brew", "test", "ostendorf-cloud/tap/b"], calls)

    def test_failed_trust_skips_the_steps_of_that_formula(self) -> None:
        calls, run = self.runner(failing=["trust"])
        self.assertEqual(self.run_quiet(["gitcd"], run, []), 1)
        self.assertNotIn(
            ["brew", "audit", "--strict", "ostendorf-cloud/tap/gitcd"], calls
        )


class MainTest(unittest.TestCase):
    def test_wrong_usage_exits_with_two(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(check_formula.main([]), 2)
            self.assertEqual(check_formula.main(["lint", "a", "b"]), 2)


if __name__ == "__main__":
    unittest.main()
