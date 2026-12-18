<!-- markdownlint-disable MD013 MD033 MD036 MD041 -->
<div align="center">

<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/wordmark-dark.svg">
    <img src=".github/assets/wordmark.svg" alt="homebrew-tap" height="48">
  </picture>
</h1>

**Homebrew formulae and casks for the tools of ostendorf-cloud**

[![License](https://img.shields.io/badge/license-Apache--2.0-00656e?style=flat-square&labelColor=24292f)](LICENSE)
[![CI](https://img.shields.io/github/actions/workflow/status/ostendorf-cloud/homebrew-tap/checks.yaml?label=CI&style=flat-square&labelColor=24292f)](https://github.com/ostendorf-cloud/homebrew-tap/actions/workflows/checks.yaml)
[![OpenSSF Scorecard](https://img.shields.io/ossf-scorecard/github.com/ostendorf-cloud/homebrew-tap?label=OpenSSF%20Scorecard&style=flat-square&labelColor=24292f)](https://scorecard.dev/viewer/?uri=github.com/ostendorf-cloud/homebrew-tap)

**[🤝 Contributing](CONTRIBUTING.md)** · **[🔒 Security](SECURITY.md)**

</div>

---

## ✨ What it is

This tap installs the command line tools and apps of ostendorf-cloud with Homebrew, on macOS and
Linux. Each tool's own release workflow publishes its formula here, so a formula always matches
the latest release of its tool.

## 📦 Install

```sh
brew tap ostendorf-cloud/tap
brew install gitcd
```

Homebrew maps the tap `ostendorf-cloud/tap` to the repository `homebrew-tap`. You can also
install without tapping first:

```sh
brew install ostendorf-cloud/tap/gitcd
```

| Name | Kind | What it does |
| --- | --- | --- |
| `gitcd` | formula | [gitcd](https://github.com/ostendorf-cloud/gitcd) clones repositories into a predictable layout and applies a git identity profile per remote |
| `audio-router` | cask | [audio-router](https://github.com/ostendorf-cloud/audio-router) routes the audio of single apps to channel pairs of any output device |

## 📤 Publish a formula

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

The token is read from `GH_TOKEN` only, never from an argument, and the script never prints it.
`--tap` and `--branch` default to `ostendorf-cloud/homebrew-tap` and `main`. `release` and
`render` print or write the file instead, for a dry run. The checksums file is `checksums.txt` unless `--checksums-name` says otherwise, with one
`<sha256>  <archive name>` line per archive. A pattern has to match exactly one archive, and
all four platforms are required. `render_formula.py render` takes the four URLs and checksums
directly. The archive holds the binary at its top level, named by `--binary`.

Every push to `main` runs the formula checks on macOS and Linux. A red check means a published
formula is broken: fix the tool's release workflow and cut a release, because the next release
overwrites the formula.

## 🛠️ Development

```sh
task setup   # install the pinned tools
task check   # every check, in parallel
```

[CONTRIBUTING.md](CONTRIBUTING.md) explains how to propose a change.

## 🔒 Security

Report a vulnerability as described in [SECURITY.md](SECURITY.md).

## 📄 License

[Apache License 2.0](LICENSE).
