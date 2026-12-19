# homebrew-tap

Homebrew formulae and casks for ostendorf-cloud tools. The baseline rules apply and are not
repeated here.

## Layout

- `Formula/`: one formula per tool, written by that tool's release workflow through
  `scripts/render_formula.py`. Nothing here is authored by hand.
- `Casks/`: one cask per app, written by that app's release workflow. This repository does not
  check or render casks yet.
- `scripts/`: Python standard library only, tested in `tests/test_script_*.py`.
  `render_formula.py` renders a formula from the facts of a release, and reads the checksums file
  of a release. `check_formula.py` finds the changed formulae and runs the Homebrew checks, as the
  jobs `formula-macos` and `formula-linux`. The shared checks live here too:
  `check_commits.py`, `commit_msg.py`, `check_commit_signatures.py`, `check_spelling.py`,
  `check_wording.py`, `license_files.py`, `check_license_headers.py` and
  `check_license_spdx.py`. No shell script is left in the repository.
- `tests/testdata/gitcd.rb`: the expected output of the renderer for gitcd, a golden file.

## Commands

```sh
task setup           # mise install
task check           # every check, in parallel
task --list          # one task per check: check:<name>
```

- One task per check, named `check:<name>`, and one written-out CI job per task, named like it
  and running exactly that task. No matrix and no aggregate job. `check` has every `check:<name>`
  as a dependency, so they run in parallel, and holds no command of its own. CI calls the small
  tasks, never `check`.
- `check:formula` needs Homebrew, taps this checkout as `ostendorf-cloud/tap` while it runs and
  installs and executes every formula in its range. The range is `BASE` to `HEAD`, by default
  `origin/main` to `HEAD`. An empty `BASE` checks every formula. It stops when
  `ostendorf-cloud/tap` is already tapped.

## Constraints

- A formula is generated. Do not edit one by hand, and do not accept a pull request that does:
  the next release would overwrite it. A formula problem is fixed in `render_formula.py` or in
  the tool's release workflow.
- `render_formula.py` is the one place that knows how a formula is written. A tool passes
  facts, never a template.
- A tool publishing here needs write access to this repository, which is why the token of the
  release GitHub App is limited to this repository alone rather than to the organization.
- This repository must stay public. Homebrew cannot read a private tap without credentials, so a
  private tap breaks `brew install` for everyone.
- The repository name is fixed by Homebrew: a tap named `ostendorf-cloud/tap` resolves to
  `ostendorf-cloud/homebrew-tap`. Renaming it breaks every existing install.
- The split of checks: the releasing tool checks its own release before it publishes. This
  repository runs `brew audit --strict`, `brew style`, an install from source and `brew test` on
  every formula a push to `main` or a pull request changes, on a macOS and a Linux runner.
  The tap never edits or fixes a formula.
- Formulae arrive by push to `main` from release workflows, with no pull request. A red formula
  check therefore means a formula is already published and broken. Do not edit it here. Fix the
  cause in the renderer or the release workflow and cut a release. A formula that points at
  release assets can only install once those assets are public, so a failure right after a
  release can also mean the workflow pushed before publishing.
- `brew audit`, `brew style`, `brew install --build-from-source` and `brew test` load or execute
  the formula, which is Ruby, on the runner. This is acceptable only because formulae come from
  this organization's own workflows and pull requests from forks run with a read only token and
  no secrets. The workflow keeps `permissions: contents: read`, uses no secret and never uses
  `pull_request_target`.
- Homebrew refuses to load a formula from a tap that is not trusted, and `brew audit` and
  `brew style` load it. The check therefore runs `brew trust --formula ostendorf-cloud/tap/<name>`
  for each formula and `brew untrust` after it. This adds no exposure: the tapped checkout is
  this repository at the commit under test, and the install step already runs the formula.
- `brew audit` without `--online` does not download the archive. The install step is what fails
  on a wrong checksum.
- A first time contributor's pull request from a fork needs a maintainer to approve its workflow
  run before the checks start.
- Never put a placeholder formula under `Formula/`. The tests make their own repositories in a
  temporary directory.
- Formula and cask files carry no SPDX line. `scripts/license_files.py` does not cover Ruby, and
  the files name themselves as generated.
- Renovate runs outside this repository. `renovate.json` switches its `homebrew` manager off, so
  no Renovate pull request ever edits a formula.

## Git

- A pull request lands in the default branch as one squash commit. Its subject is the pull
  request title, a Conventional Commit, and its body ends with the `Signed-off-by:` trailer of
  the author. The history of the default branch is linear.
- Every commit is signed and signed off, `git commit -s`. After a rebase or any history edit,
  check both again.
- Update a branch with a rebase, never a merge from the default branch.

## Deviations

- No release tooling of its own. This repository is published to, not released.
- No Renovate workflow. Running Renovate needs a token secret, so Renovate runs outside this
  repository.
