# SPDX-License-Identifier: Apache-2.0
"""Tests of the formula renderer: the shape of gitcd, the checksums file and the inputs."""

import base64
import contextlib
import dataclasses
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_formula

GOLDEN = ROOT / "tests" / "testdata" / "gitcd.rb"
BASE = "https://github.com/ostendorf-cloud/gitcd/releases/download/v0.2.0"
SHA = {
    "darwin-arm64": "b72fcd7513f24138f9cfa09949aaf91e08953ca9f8b8e914c14fd63423bc8ff2",
    "darwin-amd64": "217bc7f1490007003d25829ac503f81e887c1f1997ef96061680575336294576",
    "linux-arm64": "8f12097292cbc75ec3bac60c01361877dcaf380ec328d3c9f788574179688426",
    "linux-amd64": "7326b50039df2668e01ce3b8948e45efee0eef552c117fd3d64351adab55298f",
}
CHECKSUMS = "".join(
    f"{sha}  gitcd_{platform.replace('-', '_')}.tar.gz\n"
    for platform, sha in SHA.items()
)
DESCRIPTION = (
    "Clone repositories into a predictable layout and set a git identity per remote"
)
METADATA = [
    "--name=gitcd",
    f"--description={DESCRIPTION}",
    "--homepage=https://github.com/ostendorf-cloud/gitcd",
    "--license=Apache-2.0",
    "--version=0.2.0",
    "--binary=gitcd",
    "--test-command=gitcd version",
    "--depends-on=git",
]
PATTERNS = [
    "--darwin-arm64=*_darwin_arm64.tar.gz",
    "--darwin-amd64=*_darwin_amd64.tar.gz",
    "--linux-arm64=*_linux_arm64.tar.gz",
    "--linux-amd64=*_linux_amd64.tar.gz",
]


def gitcd() -> render_formula.Formula:
    archives = {
        platform: render_formula.Archive(
            f"{BASE}/gitcd_{platform.replace('-', '_')}.tar.gz", sha
        )
        for platform, sha in SHA.items()
    }
    return render_formula.Formula(
        name="gitcd",
        description=DESCRIPTION,
        homepage="https://github.com/ostendorf-cloud/gitcd",
        license="Apache-2.0",
        version="0.2.0",
        binary="gitcd",
        test_command="gitcd version",
        archives=archives,
        depends_on=("git",),
    )


def run_main(*argv: str, fetch=None) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        if fetch is None:
            code = render_formula.main(list(argv))
        else:
            code = render_formula.main(list(argv), fetch=fetch)
    return code, out.getvalue(), err.getvalue()


class RenderTest(unittest.TestCase):
    def test_gitcd_matches_the_golden_file(self) -> None:
        self.assertEqual(
            render_formula.render(gitcd()), GOLDEN.read_text(encoding="utf-8")
        )

    def test_without_dependencies_there_is_no_depends_on_line(self) -> None:
        text = render_formula.render(dataclasses.replace(gitcd(), depends_on=()))
        self.assertNotIn("depends_on", text)
        self.assertIn('  license "Apache-2.0"\n\n  on_macos do\n', text)

    def test_test_command_without_arguments(self) -> None:
        text = render_formula.render(dataclasses.replace(gitcd(), test_command="gitcd"))
        self.assertIn('shell_output("#{bin}/gitcd")', text)

    def test_class_names_follow_homebrew(self) -> None:
        self.assertEqual(render_formula.class_name("gitcd"), "Gitcd")
        self.assertEqual(render_formula.class_name("audio-router"), "AudioRouter")
        self.assertEqual(render_formula.class_name("tool@2"), "ToolAT2")

    def test_missing_platform_is_an_error(self) -> None:
        archives = dict(gitcd().archives)
        del archives["linux-arm64"]
        with self.assertRaisesRegex(ValueError, "linux-arm64"):
            render_formula.render(dataclasses.replace(gitcd(), archives=archives))

    def test_bad_checksum_is_an_error(self) -> None:
        archives = dict(gitcd().archives)
        archives["linux-arm64"] = render_formula.Archive(
            archives["linux-arm64"].url, "abc"
        )
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            render_formula.render(dataclasses.replace(gitcd(), archives=archives))

    def test_url_without_the_version_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "version"):
            render_formula.render(dataclasses.replace(gitcd(), version="0.3.0"))

    def test_quote_in_description_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "description"):
            render_formula.render(dataclasses.replace(gitcd(), description='say "hi"'))

    def test_interpolation_in_test_command_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "test command"):
            render_formula.render(
                dataclasses.replace(gitcd(), test_command="gitcd #{ENV}")
            )

    def test_test_command_must_start_with_the_binary(self) -> None:
        with self.assertRaisesRegex(ValueError, "binary"):
            render_formula.render(
                dataclasses.replace(gitcd(), test_command="other version")
            )

    def test_http_url_is_an_error(self) -> None:
        archives = dict(gitcd().archives)
        archives["darwin-arm64"] = render_formula.Archive(
            "http://example.com/0.2.0/a.tar.gz", SHA["darwin-arm64"]
        )
        with self.assertRaisesRegex(ValueError, "https"):
            render_formula.render(dataclasses.replace(gitcd(), archives=archives))


class ChecksumsTest(unittest.TestCase):
    def test_parse_reads_sha256sum_lines(self) -> None:
        parsed = render_formula.parse_checksums(CHECKSUMS)
        self.assertEqual(parsed["gitcd_linux_arm64.tar.gz"], SHA["linux-arm64"])
        self.assertEqual(len(parsed), 4)

    def test_parse_accepts_the_binary_marker_and_upper_case(self) -> None:
        parsed = render_formula.parse_checksums(
            f"{SHA['linux-arm64'].upper()} *a.tar.gz\n"
        )
        self.assertEqual(parsed, {"a.tar.gz": SHA["linux-arm64"]})

    def test_parse_rejects_a_bad_line(self) -> None:
        with self.assertRaisesRegex(ValueError, "line 2"):
            render_formula.parse_checksums(
                f"{SHA['linux-arm64']}  a.tar.gz\nnot a checksum\n"
            )

    def test_pattern_picks_one_archive(self) -> None:
        parsed = render_formula.parse_checksums(CHECKSUMS)
        name, sha = render_formula.pick_archive(parsed, "*_darwin_arm64.tar.gz")
        self.assertEqual(
            (name, sha), ("gitcd_darwin_arm64.tar.gz", SHA["darwin-arm64"])
        )

    def test_pattern_without_match_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "no archive"):
            render_formula.pick_archive({"a.tar.gz": SHA["linux-arm64"]}, "*.zip")

    def test_pattern_with_two_matches_is_an_error(self) -> None:
        parsed = {
            "a_linux.tar.gz": SHA["linux-arm64"],
            "b_linux.tar.gz": SHA["linux-amd64"],
        }
        with self.assertRaisesRegex(ValueError, "more than one"):
            render_formula.pick_archive(parsed, "*_linux.tar.gz")


class CommandTest(unittest.TestCase):
    def test_release_reads_the_checksums_and_renders_gitcd(self) -> None:
        urls = []

        def fetch(url: str) -> str:
            urls.append(url)
            return CHECKSUMS

        code, out, err = run_main(
            "release", *METADATA, "--repository=ostendorf-cloud/gitcd", "--tag=v0.2.0",
            *PATTERNS, fetch=fetch,
        )  # fmt: skip
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(urls, [f"{BASE}/checksums.txt"])
        self.assertEqual(out, GOLDEN.read_text(encoding="utf-8"))

    def test_release_reads_a_local_checksums_file_and_writes_the_output(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            checksums = Path(directory) / "checksums.txt"
            checksums.write_text(CHECKSUMS, encoding="utf-8")
            output = Path(directory) / "gitcd.rb"
            code, _, err = run_main(
                "release", *METADATA, "--repository=ostendorf-cloud/gitcd", "--tag=v0.2.0",
                f"--checksums-file={checksums}", f"--output={output}", *PATTERNS,
            )  # fmt: skip
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(
                output.read_text(encoding="utf-8"), GOLDEN.read_text(encoding="utf-8")
            )

    def test_release_with_an_unreadable_release_exits_with_two(self) -> None:
        def fetch(url: str) -> str:
            raise OSError("HTTP Error 404")

        code, _, err = run_main(
            "release", *METADATA, "--repository=ostendorf-cloud/gitcd", "--tag=v0.2.0",
            *PATTERNS, fetch=fetch,
        )  # fmt: skip
        self.assertEqual(code, 2)
        self.assertIn("404", err)

    def test_release_with_a_missing_platform_exits_with_two(self) -> None:
        code, _, err = run_main(
            "release", *METADATA, "--repository=ostendorf-cloud/gitcd", "--tag=v0.2.0",
            *PATTERNS, fetch=lambda url: CHECKSUMS.splitlines()[0] + "\n",
        )  # fmt: skip
        self.assertEqual(code, 2)
        self.assertIn("no archive", err)

    def test_render_takes_explicit_urls(self) -> None:
        arguments = []
        for platform, sha in SHA.items():
            name = f"gitcd_{platform.replace('-', '_')}.tar.gz"
            arguments += [f"--{platform}", f"{BASE}/{name}", sha]
        code, out, err = run_main("render", *METADATA, *arguments)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, GOLDEN.read_text(encoding="utf-8"))

    def test_wrong_usage_exits_with_two(self) -> None:
        self.assertEqual(run_main("release")[0], 2)
        self.assertEqual(run_main()[0], 2)


SIGNOFF = "Release Bot <release@example.com>"
URL = "https://api.github.com/repos/ostendorf-cloud/homebrew-tap/contents/Formula/gitcd.rb"


class FakeApi:
    """Answers with recorded responses and keeps every request."""

    def __init__(self, answers: list[tuple[int, dict]]) -> None:
        self.answers = list(answers)
        self.requests: list[tuple[str, str, dict | None]] = []

    def __call__(self, method: str, url: str, body: dict | None) -> tuple[int, dict]:
        self.requests.append((method, url, body))
        return self.answers.pop(0)


def recorded(text: str) -> dict:
    content = base64.encodebytes(text.encode("utf-8")).decode("ascii")
    return {"sha": "abc123", "content": content}


def publish_main(
    api: FakeApi, *extra: str, token: str = "secret-token"
) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = render_formula.main(
            [
                "publish", *METADATA, "--repository=ostendorf-cloud/gitcd", "--tag=v0.2.0",
                f"--signoff={SIGNOFF}", f"--checksums-file={CHECKSUMS_FILE}", *PATTERNS, *extra,
            ],
            api=api,
            environment={"GH_TOKEN": token} if token else {},
        )  # fmt: skip
    return code, out.getvalue(), err.getvalue()


CHECKSUMS_DIRECTORY = tempfile.TemporaryDirectory()
CHECKSUMS_FILE = Path(CHECKSUMS_DIRECTORY.name) / "checksums.txt"
CHECKSUMS_FILE.write_text(CHECKSUMS, encoding="utf-8")


class PublishTest(unittest.TestCase):
    golden = GOLDEN.read_text(encoding="utf-8")

    def test_a_new_formula_is_created_without_sha(self) -> None:
        api = FakeApi([(404, {"message": "Not Found"}), (201, {})])
        code, out, err = publish_main(api)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("created", out)
        method, url, body = api.requests[1]
        self.assertEqual((method, url), ("PUT", URL))
        assert body is not None
        self.assertNotIn("sha", body)
        self.assertEqual(body["branch"], "main")
        self.assertEqual(base64.b64decode(str(body["content"])).decode(), self.golden)
        self.assertEqual(
            body["message"],
            f"feat(formula): gitcd 0.2.0\n\nSigned-off-by: {SIGNOFF}\n",
        )

    def test_an_existing_formula_is_updated_with_its_sha(self) -> None:
        api = FakeApi([(200, recorded("old\n")), (200, {})])
        code, out, _ = publish_main(api)
        self.assertEqual(code, 0)
        self.assertIn("updated", out)
        assert api.requests[1][2] is not None
        self.assertEqual(api.requests[1][2]["sha"], "abc123")
        self.assertTrue(api.requests[0][1].endswith("?ref=main"))

    def test_an_identical_formula_is_not_written(self) -> None:
        api = FakeApi([(200, recorded(self.golden))])
        code, out, _ = publish_main(api)
        self.assertEqual(code, 0)
        self.assertIn("unchanged", out)
        self.assertEqual(len(api.requests), 1)

    def test_no_author_or_committer_is_sent(self) -> None:
        api = FakeApi([(404, {}), (201, {})])
        publish_main(api)
        body = api.requests[1][2]
        assert body is not None
        self.assertEqual(set(body), {"message", "content", "branch"})

    def test_a_refused_write_names_the_bypass_and_not_the_token(self) -> None:
        api = FakeApi(
            [(404, {}), (403, {"message": "Repository rule violations found"})]
        )
        code, out, err = publish_main(api)
        self.assertEqual(code, 2)
        self.assertIn("HTTP 403", err)
        self.assertIn("bypass", err)
        self.assertNotIn("secret-token", out + err)

    def test_an_unreadable_formula_is_an_error(self) -> None:
        code, _, err = publish_main(FakeApi([(500, {})]))
        self.assertEqual(code, 2)
        self.assertIn("HTTP 500", err)

    def test_a_missing_token_is_an_error_before_any_request(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = render_formula.main(
                ["publish", *METADATA, "--repository=ostendorf-cloud/gitcd", "--tag=v0.2.0",
                 f"--signoff={SIGNOFF}", f"--checksums-file={CHECKSUMS_FILE}", *PATTERNS],
                environment={},
            )  # fmt: skip
        self.assertEqual(code, 2)
        self.assertIn("GH_TOKEN", err.getvalue())

    def test_a_bad_signoff_is_an_error_before_any_request(self) -> None:
        api = FakeApi([])
        code, _, err = publish_main(api, "--signoff=nobody")
        self.assertEqual(code, 2)
        self.assertIn("--signoff", err)
        self.assertEqual(api.requests, [])

    def test_the_token_is_not_an_argument(self) -> None:
        self.assertEqual(publish_main(FakeApi([]), "--token=x")[0], 2)

    def test_another_tap_and_branch_are_used(self) -> None:
        api = FakeApi([(404, {}), (201, {})])
        publish_main(api, "--tap=example/tap", "--branch=release")
        self.assertIn("/repos/example/tap/contents/", api.requests[0][1])
        self.assertTrue(api.requests[0][1].endswith("?ref=release"))


if __name__ == "__main__":
    unittest.main()
