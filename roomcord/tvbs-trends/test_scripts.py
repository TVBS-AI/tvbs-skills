"""Tests of the package's scripts, run as an agent runs them, with a stub curl and npx that record what they got:
scripts/trends.sh (the egress key's path) and scripts/test-cli.sh (the test build's CLI). Run from the repo's root:

    python3 -m unittest discover -s roomcord/tvbs-trends -v
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import pack_skill as ps

TRENDS_SH = ps.SCRIPTS / "trends.sh"
TEST_CLI_SH = ps.SCRIPTS / "test-cli.sh"
KEY = "ttk_" + "k3Y-" * 10 + "abc"  # shaped like a personal token, made up
BASE = "https://trends.tvbs.ai"
# The REST fallback of the Claude Code skill lists each CLI command's endpoint: "`opportunities`→`/api/v2/...`".
CLAUDE_CODE_ENDPOINTS = dict(
    re.findall(r"`([a-z]+)`→`(/api/v2/[a-z/]+)`", (ps.CLAUDE_CODE_SKILL / "SKILL.md").read_text(encoding="utf-8"))
)

# Records its arguments, stdin and environment, then answers as curl -o <file> -w '%{stderr}HTTP %{http_code}\n' does.
STUB_CURL = """#!/bin/bash
log='{log}'
printf '%s\\n' "$@" >"$log/args"
cat >"$log/stdin"
env >"$log/env"
out=''
while [[ $# -gt 0 ]]; do [[ "$1" == -o ]] && out="$2"; shift; done
[[ -z "$out" ]] || cat "$log/body" >"$out"
[[ ! -f "$log/fail" ]] || {{ echo 'curl: (60) SSL certificate problem' >&2; exit 60; }}
echo "HTTP $(cat "$log/status")" >&2
"""


def stub(directory: Path, name: str, text: str) -> None:
    path = directory / name
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)


class Scratch(unittest.TestCase):
    """A scratch directory with stub programs on PATH, in front of the system's."""

    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.bin = self.dir / "bin"
        self.log = self.dir / "log"
        self.bin.mkdir()
        self.log.mkdir()
        self.path = f"{self.bin}:/usr/bin:/bin"

    def sent(self) -> bool:
        return (self.log / "args").exists()

    def args(self) -> list[str]:
        return (self.log / "args").read_text(encoding="utf-8").splitlines()


class TrendsSh(Scratch):
    def setUp(self) -> None:
        super().setUp()
        stub(self.bin, "curl", STUB_CURL.format(log=self.log))
        self.answer(200, '{"meta": {}, "data": []}')

    def answer(self, status: int, body: str) -> None:
        (self.log / "status").write_text(str(status))
        (self.log / "body").write_text(body)

    def run_script(self, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
        environment = {"PATH": self.path, "TVBS_TRENDS_API_URL": BASE, "TVBS_TRENDS_API_KEY": KEY, **env}
        environment = {name: value for name, value in environment.items() if value is not None}
        return subprocess.run(
            [str(TRENDS_SH), *args],
            env=environment, cwd=self.dir, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30,
        )

    def test_the_key_reaches_curl_on_stdin_only(self) -> None:
        run = self.run_script("latest", "geo=TW", CURL_CA_BUNDLE="/tmp/ca.pem", HTTPS_PROXY="http://proxy:3128")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual((self.log / "stdin").read_text(), f'header = "Authorization: Bearer {KEY}"\n')
        self.assertNotIn(KEY, "\n".join(self.args()))
        curl_env = (self.log / "env").read_text()
        self.assertNotIn(KEY, curl_env)
        self.assertNotIn("CURL_CA_BUNDLE", curl_env)
        self.assertIn("HTTPS_PROXY=http://proxy:3128", curl_env)
        self.assertNotIn(KEY, run.stdout + run.stderr)

    def test_a_placeholder_of_any_keys_shape_goes_as_the_bearer(self) -> None:
        # RoomCord's placeholder keeps the key's prefix and length; a team key has no fixed shape.
        for placeholder in ("ttk_" + "Zq9" * 14 + "x", "changeme_newsroom", "Tk." + "a1B2" * 16):
            with self.subTest(placeholder=placeholder):
                run = self.run_script("latest", **{"TVBS_TRENDS_API_KEY": placeholder})
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual((self.log / "stdin").read_text(), f'header = "Authorization: Bearer {placeholder}"\n')
                self.assertNotIn(placeholder, "\n".join(self.args()) + run.stdout + run.stderr)

    def test_each_command_goes_to_the_endpoint_the_cli_uses(self) -> None:
        self.assertEqual(len(CLAUDE_CODE_ENDPOINTS), 9)
        for command, path in CLAUDE_CODE_ENDPOINTS.items():
            with self.subTest(command=command):
                run = self.run_script(command)
                self.assertEqual(run.returncode, 0, run.stderr)
                args = self.args()
                self.assertEqual(args[-1], f"{BASE}{path}")
                self.assertIn("-G", args)
                self.assertNotIn("-L", args)

    def test_parameters_go_in_the_query_encoded_by_curl(self) -> None:
        run = self.run_script("timeline", "keyword=颱風", "window_hours=24", "timeframe=now 7-d")
        self.assertEqual(run.returncode, 0, run.stderr)
        pairs = [pair for pair in zip(self.args(), self.args()[1:]) if pair[0] == "--data-urlencode"]
        self.assertEqual([value for _, value in pairs], ["keyword=颱風", "window_hours=24", "timeframe=now 7-d"])

    def test_the_body_goes_to_stdout_and_the_status_to_stderr(self) -> None:
        run = self.run_script("latest")
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, '{"meta": {}, "data": []}', "HTTP 200\n"))
        self.answer(401, '{"detail": "Unauthorized"}')
        run = self.run_script("latest")
        self.assertEqual((run.returncode, run.stdout, run.stderr), (22, '{"detail": "Unauthorized"}', "HTTP 401\n"))

    def test_a_curl_failure_exits_1_with_nothing_on_stdout(self) -> None:
        (self.log / "fail").touch()
        run = self.run_script("latest")
        self.assertEqual((run.returncode, run.stdout), (1, ""))
        self.assertIn("SSL certificate problem", run.stderr)

    def test_refuses_before_anything_is_sent(self) -> None:
        cases = {
            "no command": ((), {}),
            "an unknown command": (("whoami",), {}),
            "an auth call": (("auth",), {}),
            "http": (("latest",), {"TVBS_TRENDS_API_URL": "http://trends.tvbs.ai"}),
            "a trailing slash": (("latest",), {"TVBS_TRENDS_API_URL": "https://trends.tvbs.ai/"}),
            "a lookalike host": (("latest",), {"TVBS_TRENDS_API_URL": "https://trends.tvbs.ai.example.com"}),
            "another host": (("latest",), {"TVBS_TRENDS_API_URL": "https://example.com"}),
            "no server": (("latest",), {"TVBS_TRENDS_API_URL": None}),
            "no key": (("latest",), {"TVBS_TRENDS_API_KEY": None}),
            "an empty key": (("latest",), {"TVBS_TRENDS_API_KEY": ""}),
            "a key with a quote": (("latest",), {"TVBS_TRENDS_API_KEY": 'ab"cd'}),
            "a key with a backslash": (("latest",), {"TVBS_TRENDS_API_KEY": "ab\\cd"}),
            "a key with a space": (("latest",), {"TVBS_TRENDS_API_KEY": "ab cd"}),
            "a key with a line break": (("latest",), {"TVBS_TRENDS_API_KEY": "ab\ncd"}),
            "a parameter without =": (("latest", "geo"), {}),
            "a parameter read from a file": (("latest", "geo@/etc/passwd"), {}),
            "an uppercase name": (("latest", "Geo=TW"), {}),
            "a value with a line break": (("latest", "geo=TW\nX-Evil: 1"), {}),
            "the key in a parameter": (("latest", f"keyword={KEY}"), {}),
            "the key as a parameter": (("latest", KEY), {}),
            "the key as the command": ((KEY,), {}),
            "a token in a parameter": (("latest", "keyword=ttk_" + "Z" * 30), {}),
            "a token as a parameter's name": (("latest", "ttk_" + "Z" * 30 + "=x"), {}),
        }
        for name, (args, env) in cases.items():
            with self.subTest(case=name):
                run = self.run_script(*args, **env)
                self.assertEqual(run.returncode, 2, run.stderr)
                self.assertFalse(self.sent())
                self.assertNotIn(KEY, run.stdout + run.stderr)
                self.assertNotIn("ttk_", run.stdout + run.stderr)

    def test_a_relative_path_entry_is_never_used(self) -> None:
        stub(self.dir, "curl", f"#!/bin/bash\ntouch '{self.log}/planted'\n")
        run = self.run_script("latest", PATH=f".:{self.path}")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertFalse((self.log / "planted").exists())
        self.assertTrue(self.sent())

    def test_both_builds_servers_are_allowed(self) -> None:
        for base in (ps.PRODUCTION, ps.TESTING):
            with self.subTest(base=base):
                run = self.run_script("latest", TVBS_TRENDS_API_URL=base)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(self.args()[-1], f"{base}/api/v2/trends/snapshots/latest")

    @unittest.skipUnless(shutil.which("shellcheck"), "shellcheck is not installed")
    def test_shellcheck(self) -> None:
        run = subprocess.run(["shellcheck", str(TRENDS_SH), str(TEST_CLI_SH)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout)


class TestCliSh(Scratch):
    URL = "https://example.com/cli/tvbs-ai-tvbs-trends.tgz"

    def setUp(self) -> None:
        super().setUp()
        self.package = self.dir / "served.tgz"
        self.package.write_bytes(b"the CLI package")
        self.sha256 = hashlib.sha256(self.package.read_bytes()).hexdigest()
        build = ps.testing_build(ps.load_meta(), self.URL, self.sha256)
        self.script = self.dir / "test-cli.sh"
        self.script.write_bytes(ps.filled_test_cli(build))
        self.script.chmod(0o755)
        self.cache = self.dir / "cache"
        stub(self.bin, "curl", STUB_CURL.format(log=self.log).replace('echo "HTTP', ': "HTTP'))
        stub(self.bin, "npx", f"#!/bin/bash\npwd >'{self.log}/npx-cwd'\nprintf '%s\\n' \"$@\" >'{self.log}/npx'\n")
        self.serve(self.package.read_bytes())

    def serve(self, content: bytes) -> None:
        (self.log / "body").write_bytes(content)

    def run_script(self, script: Path, *args: str) -> subprocess.CompletedProcess[str]:
        env = {"PATH": self.path, "HOME": str(self.dir), "XDG_CACHE_HOME": str(self.cache)}
        return subprocess.run(
            [str(script), *args], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30
        )

    def cached(self) -> Path:
        return self.cache / "trends-query-test" / f"tvbs-trends-{self.sha256}.tgz"

    def ran(self) -> list[str] | None:
        npx = self.log / "npx"
        return npx.read_text().splitlines() if npx.exists() else None

    def test_downloads_checks_and_runs_the_package_from_the_root_against_testing(self) -> None:
        run = self.run_script(self.script, "auth", "login", "--no-wait", "--name", "RoomCord Assistant")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.args()[-1], self.URL)
        self.assertEqual(self.cached().read_bytes(), self.package.read_bytes())
        self.assertEqual(
            self.ran(),
            ["-y", "--package", str(self.cached()), "--", "tvbs-trends", "auth", "login", "--no-wait", "--name",
             "RoomCord Assistant", "--base-url", "https://trends.tvbs.dev"],
        )
        self.assertEqual((self.log / "npx-cwd").read_text(), "/\n")

    def test_a_package_that_does_not_match_is_deleted_and_nothing_runs(self) -> None:
        self.serve(b"something else")
        run = self.run_script(self.script, "latest")
        self.assertEqual(run.returncode, 2)
        self.assertIn("SHA-256", run.stderr)
        self.assertIsNone(self.ran())
        self.assertEqual(list((self.cache / "trends-query-test").iterdir()), [])

    def test_a_cached_package_is_checked_on_every_run(self) -> None:
        self.assertEqual(self.run_script(self.script, "latest").returncode, 0)
        (self.log / "args").unlink()
        self.assertEqual(self.run_script(self.script, "latest").returncode, 0)
        self.assertFalse(self.sent())  # it matched, so it was not downloaded again
        self.cached().write_bytes(b"changed since")
        self.assertEqual(self.run_script(self.script, "latest").returncode, 0)
        self.assertTrue(self.sent())
        self.assertEqual(self.cached().read_bytes(), self.package.read_bytes())

    def test_first_runs_at_the_same_time_each_get_the_package(self) -> None:
        # A download that writes half, pauses and writes the rest: concurrent runs overlap their downloads.
        stub(self.bin, "curl", f"""#!/bin/bash
out=''
while [[ $# -gt 0 ]]; do [[ "$1" == -o ]] && out="$2"; shift; done
{{ head -c 7 '{self.log}/body'; sleep 0.3; tail -c +8 '{self.log}/body'; }} >"$out"
""")
        env = {"PATH": self.path, "HOME": str(self.dir), "XDG_CACHE_HOME": str(self.cache)}
        runs = [
            subprocess.Popen([str(self.script), "latest"], env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            for _ in range(4)
        ]
        results = [(run.wait(timeout=30), run.stderr.read()) for run in runs]
        for run in runs:
            run.stdout.close()
            run.stderr.close()
        self.assertEqual([code for code, _ in results], [0] * 4, results)
        self.assertEqual(self.cached().read_bytes(), self.package.read_bytes())
        self.assertEqual(list((self.cache / "trends-query-test").iterdir()), [self.cached()])

    def test_a_failed_download_exits_1_and_nothing_runs(self) -> None:
        (self.log / "fail").touch()
        run = self.run_script(self.script, "latest")
        self.assertEqual(run.returncode, 1)
        self.assertIsNone(self.ran())

    def test_the_copy_in_the_repo_refuses_to_run(self) -> None:
        run = self.run_script(TEST_CLI_SH, "latest")
        self.assertEqual(run.returncode, 2)
        self.assertIn("pack_skill.py --test", run.stderr)
        self.assertFalse(self.sent())
        self.assertIsNone(self.ran())


if __name__ == "__main__":
    unittest.main()
