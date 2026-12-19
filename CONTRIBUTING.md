# Contributing

Thank you for considering a contribution to this tap.

## Proposing a change

Open an issue before starting a non-trivial change. Describe the problem and the proposed
approach, and wait for discussion before opening a pull request.

A trivial fix, such as a typo or a small documentation clarification, can skip straight to a
pull request.

A formula is not changed by hand. A tool's release workflow writes it with
`scripts/render_formula.py`, and the next release overwrites a hand edit. A change to how every
formula looks belongs in that script, with a test.

## Commit and pull request conventions

- Commit subjects and pull request titles follow
  [Conventional Commits](https://www.conventionalcommits.org).
- Branch names follow `<type>/<subject>`, for example `fix/123-audit-warning` or
  `docs/129-publish-steps`.

## Developer Certificate of Origin

Every commit needs a `Signed-off-by` trailer. Add it with:

```sh
git commit -s
```

The trailer certifies the text below, the Developer Certificate of Origin:

```text
Developer Certificate of Origin
Version 1.1

Copyright (C) 2004, 2006 The Linux Foundation and its contributors.

Everyone is permitted to copy and distribute verbatim copies of this
license document, but changing it is not allowed.


Developer's Certificate of Origin 1.1

By making a contribution to this project, I certify that:

(a) The contribution was created in whole or in part by me and I
    have the right to submit it under the open source license
    indicated in the file; or

(b) The contribution is based upon previous work that, to the best
    of my knowledge, is covered under an appropriate open source
    license and I have the right under that license to submit that
    work with modifications, whether created in whole or in part
    by me, under the same open source license (unless I am
    permitted to submit under a different license), as indicated
    in the file; or

(c) The contribution was provided directly to me by some other
    person who certified (a), (b) or (c) and I have not modified
    it.

(d) I understand and agree that this project and the contribution
    are public and that a record of the contribution (including all
    personal information I submit with it, including my sign-off) is
    maintained indefinitely and may be redistributed consistent with
    this project or the open source license(s) involved.
```

Signing off means the contributor certifies they wrote the change, or otherwise have the
right to submit it under this project's license, Apache-2.0.

CI enforces this with three jobs, each over every commit of a pull request. `commit-subjects`
fails on a subject that is not a Conventional Commit. `commit-signoff` fails on a missing
`Signed-off-by` line. `commit-signatures` fails on a commit that GitHub does not report as
verified. Merge commits are skipped by the first two. The failing check names every commit it
rejected. Amend the most recent one with `git commit --amend --signoff`, or several with
`git rebase --signoff <base branch>`, then push with `--force-with-lease`.

Commits are also cryptographically signed: sign every commit and upload the public key to your
GitHub account. A pull request is merged with a squash: its title becomes the commit subject,
so the title follows the same Conventional Commits rules.

## Local development

```sh
task setup   # mise install, the pinned toolchain
task check   # every check this repository runs in CI, in parallel
```

`task --list` shows the individual checks, `check:<name>`, if you want to run just one.

`task check:formula` needs Homebrew. It taps this checkout as `ostendorf-cloud/tap`, installs
every formula that changed since `origin/main` and runs it. It stops when that tap already
exists on your machine. Set `BASE` and `HEAD` to check another range.

Turn on the commit hook, which rejects a message that is not a Conventional Commit. It needs
`python3` on the path.

```sh
git config core.hooksPath hooks/git
```

## Publish a formula

A tool publishes its formula from its own release workflow, after the release is public.
`scripts/render_formula.py` is the one place that knows how a formula is written. A tool never
carries its own template. The release workflow does these steps:

1. Create a token of the release GitHub App, limited to `homebrew-tap`, with `contents: write`.
2. Check out this repository at a pinned commit, to get the script.
3. Run `render_formula.py publish` with the token in `GH_TOKEN`. It reads the checksums file of
   the release, picks the archive of each platform by a name pattern, renders the formula and
   writes it to `main` through the GitHub Contents API. GitHub creates the commit and signs it,
   so the workflow needs no push and no signing key. The commit message is
   `feat(formula): <name> <version>` with a `Signed-off-by` line of the identity you pass in
   `--signoff`. A formula that is already identical is left alone.

```yaml
- id: token
  uses: actions/create-github-app-token@<commit>  # <version>
  with:
    client-id: ${{ vars.GH_APP_RELEASE_CLIENT_ID }}
    private-key: ${{ secrets.GH_APP_RELEASE_PRIVATE_KEY }}
    owner: ostendorf-cloud
    repositories: homebrew-tap
    permission-contents: write
- uses: actions/checkout@<commit>  # <version>
  with:
    repository: ostendorf-cloud/homebrew-tap
    ref: <commit of the tap that holds the script>
    path: tap-script
    persist-credentials: false
- name: Publish the formula
  env:
    TAG: ${{ github.ref_name }}
    GH_TOKEN: ${{ steps.token.outputs.token }}
  run: >
    python3 tap-script/scripts/render_formula.py publish
    --signoff "release bot <release@ostendorf.cloud>"
    --repository "$GITHUB_REPOSITORY" --tag "$TAG" --version "${TAG#v}"
    --name gitcd --binary gitcd --test-command "gitcd version"
    --description "Clone repositories into a predictable layout and set a git identity per remote"
    --homepage "https://github.com/$GITHUB_REPOSITORY" --license Apache-2.0 --depends-on git
    --darwin-arm64 "*_darwin_arm64.tar.gz" --darwin-amd64 "*_darwin_amd64.tar.gz"
    --linux-arm64 "*_linux_arm64.tar.gz" --linux-amd64 "*_linux_amd64.tar.gz"
```

The script reads the token from `GH_TOKEN` only, never from an argument, and never prints it.
`--tap` and `--branch` default to `ostendorf-cloud/homebrew-tap` and `main`. The commands
`release` and `render` print or write the file instead, for a dry run. The checksums file is
`checksums.txt` unless `--checksums-name` says otherwise, with one `<sha256>  <archive name>`
line per archive. A pattern has to match exactly one archive, and all four platforms are
required. `render_formula.py render` takes the four URLs and checksums directly. The archive
holds the binary at its top level, named by `--binary`.

Every push to `main` runs the formula checks on macOS and Linux. A red check means a published
formula is broken. Fix the tool's release workflow and cut a release, because the next release
overwrites the formula.
