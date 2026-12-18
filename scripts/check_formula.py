# SPDX-License-Identifier: Apache-2.0
"""Checks the formulae a push or pull request changed with Homebrew.

Usage:
    python scripts/check_formula.py changed <base> <head>
    python scripts/check_formula.py check <base> <head>

"changed" prints the names of the changed formulae. "check" taps this checkout as
ostendorf-cloud/tap and runs `brew audit --strict`, `brew style`,
`brew install --build-from-source` and `brew test` for each changed formula. It untaps
the checkout at the end.

<base> is the commit before the change: the push's "before" on a push, the base of a
pull request on a pull request. An empty value, all zeros or a commit this clone does not
know means every formula is checked. The comparison starts at the merge base of <base>
and <head>, so a force push and a pull request check exactly the commits that are new.

Only Formula/<name>.rb counts. Deleted files are not checked. A nested path or a name
outside the Homebrew character set is an error, never a silent skip. No Formula
directory, or no changed formula, is a clean skip with exit 0.

Exit codes: 0 fine, 1 a formula failed a check, 2 wrong usage or an unreadable range.

The check EXECUTES the formula, which is Ruby, on this machine. Run it only on formulae
from a trusted source, see AGENTS.md.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

TAP = "ostendorf-cloud/tap"
LINUXBREW = Path("/home/linuxbrew/.linuxbrew")
FORMULA_PATH = re.compile(r"^Formula/([^/]+)\.rb$")
FORMULA_NAME = re.compile(r"^[a-z0-9][a-z0-9@._+-]*$")
ZERO_COMMIT = re.compile(r"^0+$")

Runner = Callable[[Sequence[str]], int]


class CheckError(Exception):
    """The range or a path cannot be used. The check exits with 2."""


def git(root: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", *arguments],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return result.stdout


def has_commit(root: Path, reference: str) -> bool:
    """True when the reference names a commit this clone knows."""
    if not reference or ZERO_COMMIT.match(reference):
        return False
    try:
        git(root, "cat-file", "-e", f"{reference}^{{commit}}")
    except subprocess.CalledProcessError:
        return False
    return True


def list_paths(root: Path, base: str, head: str) -> list[str]:
    """Returns the paths under Formula/ that changed between base and head.

    Without a usable base it returns every path under Formula/ at head.
    """
    if not has_commit(root, head):
        raise CheckError(f"head '{head}' is not a commit")
    try:
        if has_commit(root, base):
            start = git(root, "merge-base", base, head).strip()
            output = git(
                root,
                "diff",
                "-z",
                "--name-only",
                "--no-renames",
                "--diff-filter=d",
                start,
                head,
                "--",
                "Formula",
            )
        else:
            output = git(
                root, "ls-tree", "-r", "-z", "--name-only", head, "--", "Formula"
            )
    except subprocess.CalledProcessError as error:
        raise CheckError(f"git failed: {error.stderr.strip()}") from error
    return [path for path in output.split("\0") if path]


def formula_names(paths: Iterable[str]) -> list[str]:
    """Returns the sorted formula names of the paths, or raises CheckError."""
    names = set()
    for path in paths:
        if not (path.startswith("Formula/") and path.endswith(".rb")):
            continue
        match = FORMULA_PATH.match(path)
        if match is None:
            raise CheckError(f"nested formula path '{path}' is not supported")
        name = match[1]
        if not FORMULA_NAME.match(name):
            raise CheckError(f"unexpected formula name '{name}' in '{path}'")
        names.add(name)
    return sorted(names)


def changed_formulae(root: Path, base: str, head: str) -> list[str]:
    """Returns the names of the formulae that changed between base and head."""
    names = formula_names(list_paths(root, base, head))
    for name in names:
        if not (root / "Formula" / f"{name}.rb").is_file():
            raise CheckError(
                f"Formula/{name}.rb is not in the working tree: check out head first"
            )
    return names


def brew_steps(reference: str) -> list[list[str]]:
    """Returns the brew commands that check one formula, in order."""
    return [
        ["brew", "audit", "--strict", reference],
        ["brew", "style", reference],
        ["brew", "install", "--build-from-source", reference],
        ["brew", "test", reference],
    ]


def check_one(name: str, run: Runner) -> bool:
    """Runs every step for one formula. Every step runs, even after a failure."""
    reference = f"{TAP}/{name}"
    # brew audit and brew style refuse a formula of an untrusted tap. The narrow form
    # trusts this one formula of the checkout at the commit under test.
    if run(["brew", "trust", "--formula", reference]) != 0:
        print(
            f"::error file=Formula/{name}.rb::could not trust {reference}", flush=True
        )
        return False
    try:
        results = [run(step) == 0 for step in brew_steps(reference)]
    finally:
        run(["brew", "untrust", "--formula", reference])
    return all(results)


def summary(line: str) -> None:
    print(line, flush=True)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")


def list_taps() -> list[str]:
    """Returns the taps Homebrew knows."""
    result = subprocess.run(["brew", "tap"], capture_output=True, text=True, check=True)
    return result.stdout.split()


def run_checks(names: Sequence[str], run: Runner, taps: Callable[[], list[str]]) -> int:
    """Taps the checkout, checks each formula, untaps. Returns the exit code."""
    summary(f"### formula check on {os.environ.get('RUNNER_OS', 'local')}")
    if not names:
        summary("No formula changed, nothing to check.")
        return 0
    if TAP in taps():
        print(
            f"check formula: {TAP} is already tapped, untap it first,"
            " this check needs its own copy of the checkout",
            file=sys.stderr,
        )
        return 2
    if run(["brew", "tap", TAP, str(Path.cwd().resolve())]) != 0:
        print("check formula: brew tap of the checkout failed", file=sys.stderr)
        return 2
    failed = []
    try:
        for name in names:
            print(f"::group::check {name}", flush=True)
            passed = check_one(name, run)
            print("::endgroup::", flush=True)
            summary(f"- {name}: {'passed' if passed else 'FAILED'}")
            if not passed:
                failed.append(name)
    finally:
        run(["brew", "untap", "--force", TAP])
    if failed:
        summary(f"Broken formula: {' '.join(failed)}. The next release overwrites it,")
        summary("so fix the releasing tool.")
        return 1
    return 0


def subprocess_runner(command: Sequence[str]) -> int:
    return subprocess.run(list(command), check=False).returncode


def prepare_environment() -> bool:
    """Puts brew on PATH and quiets it. Returns False when brew cannot be found."""
    found = any(
        (Path(directory) / "brew").is_file()
        for directory in os.environ["PATH"].split(os.pathsep)
    )
    if not found:
        if not (LINUXBREW / "bin" / "brew").is_file():
            return False
        os.environ["PATH"] = os.pathsep.join(
            [str(LINUXBREW / "bin"), str(LINUXBREW / "sbin"), os.environ["PATH"]]
        )
    for key in (
        "HOMEBREW_NO_AUTO_UPDATE",
        "HOMEBREW_NO_ANALYTICS",
        "HOMEBREW_NO_ENV_HINTS",
        "HOMEBREW_NO_INSTALL_CLEANUP",
    ):
        os.environ[key] = "1"
    return True


def main(argv: Sequence[str]) -> int:
    if len(argv) != 3 or argv[0] not in ("changed", "check"):
        print("usage: check_formula.py changed|check <base> <head>", file=sys.stderr)
        return 2
    command, base, head = argv
    try:
        root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").strip())
        os.chdir(root)
        names = changed_formulae(root, base, head)
    except (CheckError, subprocess.CalledProcessError) as error:
        print(f"check formula: {error}", file=sys.stderr)
        return 2
    if command == "changed":
        for name in names:
            print(name)
        return 0
    if names and not prepare_environment():
        print(
            "check formula: brew not found, this check needs Homebrew on the runner",
            file=sys.stderr,
        )
        return 2
    return run_checks(names, subprocess_runner, list_taps)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
