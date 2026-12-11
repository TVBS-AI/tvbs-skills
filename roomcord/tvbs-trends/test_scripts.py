"""Tests of scripts/test-cli.sh, the test build's CLI, run as an agent runs it, with a stub curl and npx that record
what they got. Run from the repo's root:

    python3 -m unittest discover -s roomcord/tvbs-trends -v
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import pack_skill as ps

TEST_CLI_SH = ps.SCRIPTS / "test-cli.sh"

# Records its arguments, then answers as curl -o <file> does: the served body, or a failure when log/fail exists.
STUB_CURL = """#!/bin/bash
log='{log}'
printf '%s\\n' "$@" >"$log/args"
out=''
while [[ $# -gt 0 ]]; do [[ "$1" == -o ]] && out="$2"; shift; done
[[ -z "$out" ]] || cat "$log/body" >"$out"
[[ ! -f "$log/fail" ]] || {{ echo 'curl: (60) SSL certificate problem' >&2; exit 60; }}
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
        stub(self.bin, "curl", STUB_CURL.format(log=self.log))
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

    @unittest.skipUnless(shutil.which("shellcheck"), "shellcheck is not installed")
    def test_shellcheck(self) -> None:
        run = subprocess.run(["shellcheck", str(TEST_CLI_SH)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout)


if __name__ == "__main__":
    unittest.main()
