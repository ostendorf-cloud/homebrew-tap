<!-- markdownlint-disable MD013 MD033 MD036 MD041 -->
<div align="center">

<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/wordmark-dark.svg">
    <img src=".github/assets/wordmark.svg" alt="homebrew-tap" height="48">
  </picture>
</h1>

**Install the tools of ostendorf-cloud with Homebrew**

[![License](https://img.shields.io/badge/license-Apache--2.0-00656e?style=flat-square&labelColor=24292f)](LICENSE)
[![CI](https://img.shields.io/github/actions/workflow/status/ostendorf-cloud/homebrew-tap/check.yaml?label=CI&style=flat-square&labelColor=24292f)](https://github.com/ostendorf-cloud/homebrew-tap/actions/workflows/check.yaml)
[![Scorecard](https://img.shields.io/ossf-scorecard/github.com/ostendorf-cloud/homebrew-tap?label=scorecard&style=flat-square&labelColor=24292f&color=00656e)](https://scorecard.dev/viewer/?uri=github.com/ostendorf-cloud/homebrew-tap)

**[🤝 Contributing](CONTRIBUTING.md)** · **[🔒 Security](SECURITY.md)**

</div>

---

## ✨ Why this tap

Each tool of ostendorf-cloud publishes its own formula to this tap when it cuts a release. The
formula points at the release archive and its checksum, so `brew install` downloads the same
binary as the release page and Homebrew checks its SHA-256 sum. You do not build from source and
you do not unpack archives by hand.

Every change to a formula runs `brew audit --strict`, `brew style`, `brew install` and `brew test`
on macOS and Linux.

## 📋 What you need

- [Homebrew](https://brew.sh) on macOS or Linux.
- An Intel or ARM processor for a formula. A cask is for macOS only.

## 🚀 Install a formula

```sh
brew install ostendorf-cloud/tap/<name>
```

Homebrew maps the tap `ostendorf-cloud/tap` to this repository. The command taps it on first use.
Update a tool with `brew upgrade <name>`.

## 📦 What is in the tap

| Name | Kind | What it does |
| --- | --- | --- |
| `gitcd` | formula | [gitcd](https://github.com/ostendorf-cloud/gitcd) clones repositories into a predictable layout and applies a git identity profile per remote |
| `release-me` | formula | [release-me](https://github.com/ostendorf-cloud/release-me) opens release pull requests, tags and releases from conventional commits |
| `windkraft-runner` | formula | The runner of [windkraft](https://github.com/ostendorf-cloud/windkraft) runs coding agent sessions and checks on a host |
| `audio-router` | cask | [audio-router](https://github.com/ostendorf-cloud/audio-router) routes the audio of single apps to channel pairs of any output device. It needs an Apple silicon Mac with macOS Sonoma or newer |

Each tool's own repository has its documentation.

## 🛠️ Development

[CONTRIBUTING.md](CONTRIBUTING.md) explains the checks and how a tool publishes its formula.

## 🔒 Security

Report a vulnerability as described in [SECURITY.md](SECURITY.md).

## 📄 License

[Apache License 2.0](LICENSE).
