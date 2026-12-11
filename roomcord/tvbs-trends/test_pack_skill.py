"""Tests of pack_skill.py: the RoomCord edition stays in step with the Claude Code skill, both builds say what a
RoomCord agent needs, and the packages are what the market takes. Run from the repo's root:

    python3 -m unittest discover -s roomcord/tvbs-trends -v
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pack_skill as ps

CLAUDE_CODE_SKILL_MD = (ps.CLAUDE_CODE_SKILL / "SKILL.md").read_text(encoding="utf-8")
META = ps.load_meta()
MARKET = ps.market_build(META)
TEST = ps.testing_build(META, "https://example.com/cli/tvbs-ai-tvbs-trends.tgz", "0" * 64)
H1 = "TVBS Trends 趨勢查詢（RoomCord）"
# Sections the RoomCord edition takes whole.
TAKEN_WHOLE = (
    "共用參數",
    "各指令專屬參數",
    "回應信封",
    "⚠️ `data` 的型別依指令而不同（最容易解析錯的地方）",
    "趨勢項目核心欄位",
    "`opportunities` 的分類（`trend_classification`）",
    "`digest` 的 `data`",
    "常見情境對應",
)
# Taken whole too, with their CLI commands written the build's way.
TAKEN_WITH_COMMANDS = ("選對指令（最重要）", "常用指令範例")
# How each build writes a CLI command, matched independently of pack_skill.py so the tests can undo it.
BUILD_COMMAND = {
    "market": re.compile(rf"\(cd / && npx -y @tvbs-ai/tvbs-trends@{re.escape(ps.CLI_VERSION)} ([^)\n]+)\)"),
    "test": re.compile(r"bash scripts/test-cli\.sh ([^`\n]+?)(?=`|$| \\$)", re.M),
}
DETECTION = (
    '(set +x; case "$HOME" in */tenants/wcr_*) a=room ;; */tenants/u*) a=assistant ;; *) a=other ;; esac; '
    'k=unset; [ -n "${TVBS_TRENDS_API_KEY:+x}" ] && k=set; echo "agent=$a key=$k")'
)
# What the pinned CLI writes on stderr after the code of a certificate it does not trust, copied from its
# clients/npm/src/trust.js. STRICT is the rule for a personal key, which a `ttk_` value in the variable gets too;
# HUB is the rule for the key RoomCord supplies. CANNOT_RESET is the start of an exit 2 message of the strict rule.
STRICT_CERTIFICATE_HINT = (
    "伺服器的憑證不是 Node 內建的憑證機構簽發的。這個 CLI 只信任 Node 內建的憑證機構（不理會 NODE_EXTRA_CA_CERTS），"
    "連線途中有 proxy 換掉憑證時就會連不上。token 沒有送出。"
)
HUB_CERTIFICATE_HINT = (
    "伺服器的憑證不是 Node 目前信任的憑證機構簽發的（包含 NODE_EXTRA_CA_CERTS 加進來的）。"
    "這個環境的憑證由 RoomCord 提供，連線也經過 RoomCord 的 proxy，請通知 AI 部門。"
)
CANNOT_RESET = "Node 因此信任內建以外的憑證機構，握有這些機構的人就能解開連線、讀到你的 token。這個 CLI 只信任 Node 內建的憑證機構，但 Node "
KEYED_ON = re.compile(r"^  - `key=set`，stderr 有「([^」]+)」：")
# Any word of pairing: the command, the steps, the section that holds them, the button.
PAIRING = re.compile(r"auth login|配對|第 \d|開始之前|允許")


def rendered(build: ps.Build = MARKET) -> str:
    return ps.rendered_now(build)


def as_claude_code(text: str, build: ps.Build) -> str:
    """`text` with the build's CLI commands written back as the Claude Code skill writes them."""
    return BUILD_COMMAND[build.kind].sub(lambda m: f"{ps.CLAUDE_CODE_CLI} {m.group(1)}", text)


def built(build: ps.Build = MARKET) -> dict[str, ps.PackageFile]:
    return ps.package_files(rendered(build), META, build)


def members(tgz: bytes) -> dict[str, tuple[tarfile.TarInfo, bytes]]:
    with tarfile.open(fileobj=io.BytesIO(tgz), mode="r:gz") as tar:
        return {info.name: (info, tar.extractfile(info).read()) for info in tar.getmembers()}


def npm_package(path: Path, name: str = ps.CLI_PACKAGE, version: str = ps.CLI_VERSION) -> Path:
    """A minimal npm package at `path`, as `npm pack` lays one out."""
    content = json.dumps({"name": name, "version": version}).encode()
    with tarfile.open(path, mode="w:gz") as tar:
        info = tarfile.TarInfo("package/package.json")
        info.size = len(content)
        tar.addfile(info, io.BytesIO(content))
    return path


def bullet(section: str, start: str) -> list[str]:
    """The one top-level bullet of `section` that starts with `start`, then each of its indented bullets."""
    lines = section.splitlines()
    (first,) = [i for i, line in enumerate(lines) if line.startswith(start)]
    rest = lines[first + 1 :]
    end = next((i for i, line in enumerate(rest) if not line.startswith("  - ")), len(rest))
    return [lines[first], *rest[:end]]


def key_set_branches(text: str) -> list[str]:
    """Each bullet that starts with `key=set`, at any depth, with the deeper bullets under it."""
    lines = text.splitlines()
    branches = []
    for first, line in enumerate(lines):
        opening = re.match(r"( *)- `key=set`", line)
        if not opening:
            continue
        deeper = opening.group(1) + "  "
        rest = lines[first + 1 :]
        end = next((i for i, below in enumerate(rest) if not below.startswith(deeper)), len(rest))
        branches.append("\n".join([line, *rest[:end]]))
    return branches


def step(start: str, number: int) -> str:
    """Step `number` of 開始之前's numbered list, with its indented bullets."""
    lines = start.splitlines()
    first = lines.index(next(line for line in lines if line.startswith(f"{number}. ")))
    rest = [line for line in lines[first + 1 :]]
    end = next((i for i, line in enumerate(rest) if not line.startswith("   ")), len(rest))
    return "\n".join([lines[first], *rest[:end]])


class SharedSections(unittest.TestCase):
    def test_committed_skill_md_is_the_market_build_the_sources_render(self) -> None:
        committed = ps.RENDERED.read_text(encoding="utf-8")
        self.assertEqual(committed, rendered(MARKET), f"out of date: run {ps.REGENERATE}")

    def test_both_builds_take_the_claude_code_sections_as_they_are(self) -> None:
        source = ps.sections(CLAUDE_CODE_SKILL_MD)
        for build in (MARKET, TEST):
            found = ps.sections(rendered(build))
            with self.subTest(build=build.kind):
                self.assertEqual(found[H1], source["TVBS Trends"])
                for heading in TAKEN_WHOLE:
                    self.assertEqual(found[heading], source[heading], heading)
                for heading in TAKEN_WITH_COMMANDS:
                    self.assertEqual(as_claude_code(found[heading], build), source[heading], heading)

    def test_the_claude_code_cli_is_never_left(self) -> None:
        for build in (MARKET, TEST):
            self.assertNotIn("@tvbs-ai/tvbs-trends@latest", rendered(build), build.kind)


class MarketBuild(unittest.TestCase):
    def test_every_npx_runs_the_pinned_cli_from_the_root(self) -> None:
        text = rendered(MARKET)
        self.assertEqual(text.count("npx -y"), text.count(f"(cd / && npx -y @tvbs-ai/tvbs-trends@{ps.CLI_VERSION} "))
        self.assertEqual(ps.cli_pins(text), {ps.CLI_VERSION})
        self.assertGreater(text.count("npx -y"), 10)

    def test_talks_to_production_only(self) -> None:
        text = rendered(MARKET)
        self.assertNotIn("tvbs.dev", text)
        self.assertIn("一律連 `https://trends.tvbs.ai`", text)
        self.assertNotIn("scripts/test-cli.sh", text)

    def test_the_detection_line_prints_the_agent_kind_and_never_the_key(self) -> None:
        start = ps.sections(rendered(MARKET))["開始之前"]
        self.assertIn(f"```bash\n{DETECTION}\n```", start)
        stand_in = "ttk_" + "S" * 43
        for home, env_key, expected in (
            ("/data/tenants/wcr_<room id>", stand_in, "agent=room key=set"),
            ("/data/tenants/u<user id>", None, "agent=assistant key=unset"),
            ("/home/someone", "", "agent=other key=unset"),
        ):
            env = {"HOME": home, "PATH": "/usr/bin:/bin"}
            if env_key is not None:
                env["TVBS_TRENDS_API_KEY"] = env_key
            run = subprocess.run(["bash", "-xc", DETECTION], env=env, capture_output=True, text=True, check=True)
            self.assertEqual(run.stdout, f"{expected}\n", home)
            self.assertNotIn(stand_in, run.stdout + run.stderr)

    def test_each_agent_kind_pairs_under_its_own_name(self) -> None:
        start = ps.sections(rendered(MARKET))["開始之前"]
        paths = [line for line in start.splitlines() if line.startswith("- `key=")]
        self.assertEqual([line.split("：")[0] for line in paths], ["- `key=set`", "- `key=unset`"])
        for kind, name in (("assistant", "RoomCord Assistant"), ("room", "RoomCord room agent"), ("other", "RoomCord agent")):
            self.assertIn(f"`{kind}` 是 `{name}`", paths[1])
        login = f'`(cd / && npx -y @tvbs-ai/tvbs-trends@{ps.CLI_VERSION} auth login --no-wait --name "<名稱>")`'
        self.assertIn(login, step(start, 1))
        self.assertIn(login, step(start, 3))

    def test_the_message_with_the_code_explains_the_page_and_whose_key_it_is(self) -> None:
        message = step(ps.sections(rendered(MARKET))["開始之前"], 2)
        self.assertIn("**在同一則訊息裡**", message)
        self.assertIn("「這個申請和你現在不在同一個網路，來自 US」，看不出國家時是「這個申請和你現在不在同一個網路，來源不明」：兩種都是正常的", message)
        self.assertIn("頁面不會顯示代碼，要他自己輸入 `user_code`", message)
        self.assertIn("要按「拒絕」", message)
        (shared,) = [line for line in message.splitlines() if "`agent=room` 或 `agent=other` 時" in line]
        self.assertIn("這把 key 屬於按「允許」的人", shared)
        self.assertIn("room 裡的每一個人", shared)
        self.assertIn("用量算在他身上", shared)
        self.assertIn("到 `https://trends.tvbs.ai/account` 撤銷", shared)

    def test_an_agent_with_a_key_from_roomcord_runs_the_cli_at_once_and_never_pairs(self) -> None:
        for build in (MARKET, TEST):
            text = rendered(build)
            start = ps.sections(text)["開始之前"]
            key_set, *rules = bullet(start, "- `key=set`")
            with self.subTest(build=build.kind):
                self.assertIn("不用配對：跳過下面第 1 到 4 步，直接到〈選對指令（最重要）〉選指令，照〈常用指令範例〉執行 CLI。", key_set)
                self.assertIn("（平台共用的 key，或這個 agent 的擁有者設在 managed egress 的 team key）", key_set)
                for rule in (
                    "不要執行 `auth login`",
                    "不要請任何人配對、開網址、輸入代碼或提供 key",
                    "不要加 `--api-key`",
                    "不要設定、更改或取消 `TVBS_TRENDS_API_KEY`",
                    "不要自己用 curl 或其他指令帶著 `TVBS_TRENDS_API_KEY` 送請求",
                    "不要自己加 `X-RoomCord-Tenant` 這類 header",
                    "然後停下來，不要配對",
                ):
                    self.assertIn(rule, "\n".join(rules))
                self.assertIn("\n下面第 1 到 4 步是配對，只有 `key=unset` 時才做：\n\n1. ", start)
                self.assertIn("RoomCord 已經替 agent 準備好 key 時直接回答，不用配對", ps.frontmatter(text)["description"])

    def test_a_401_with_the_key_from_roomcord_is_reported_and_never_paired_away(self) -> None:
        errors = ps.sections(rendered(MARKET))["出錯時"]
        refused, key_set, key_unset = bullet(errors, "- exit 1，stderr 以 `HTTP 401 Unauthorized` 開頭")
        self.assertIn("依〈開始之前〉的檢查印出的 `key=` 處理", refused)
        self.assertTrue(key_set.startswith("  - `key=set`："), key_set)
        for text in (
            "要通知 AI 部門；",
            "這個 agent 的擁有者如果自己在 managed egress 設了 key，要請擁有者檢查那一把。然後停下來。",
            "不要執行 `auth login`",
            "不要請任何人配對或提供 key",
            "也不要照做",
        ):
            self.assertIn(text, key_set)
        self.assertTrue(key_unset.startswith("  - `key=unset`："), key_unset)
        self.assertIn("照〈開始之前〉第 1 步再配對一次", key_unset)

    def test_says_whose_key_the_usage_counts_for(self) -> None:
        (rule,) = bullet(ps.sections(rendered(MARKET))["一定要遵守"], "- **你可能同時替很多人回答**")
        self.assertIn(
            "`key=set` 時用的是 RoomCord 準備的 key：平台共用的 key，或這個 agent 的擁有者設在 managed egress 的 team key。"
            "用量記在那把 key 上，CLI 會一併回報這個 agent 的 tenant id。",
            rule,
        )
        self.assertIn("擁有者設的是個人 key 時，CLI 不會把它送過 RoomCord 的 proxy，查不到資料", rule)
        self.assertIn("配對的 agent 用的是按「允許」那個人的 key，用量算在他身上", rule)

    def test_a_certificate_error_with_the_key_from_roomcord_names_which_of_two_causes(self) -> None:
        for build in (MARKET, TEST):
            rule, personal, proxy = bullet(ps.sections(rendered(build))["一定要遵守"], "- **憑證或 TLS 出錯")
            with self.subTest(build=build.kind):
                self.assertIn("`key=set` 時也不要因此改去配對", rule)
                # Each cause is told by words that only its own message has. A paired agent (`key=unset`) gets the
                # strict message as well, so both causes have to say `key=set`: KEYED_ON matches nothing else.
                messages = {personal: STRICT_CERTIFICATE_HINT, proxy: HUB_CERTIFICATE_HINT}
                for cause, own in messages.items():
                    (words,) = KEYED_ON.findall(cause)
                    self.assertIn(words, own)
                    for other in {STRICT_CERTIFICATE_HINT, HUB_CERTIFICATE_HINT, CANNOT_RESET} - {own}:
                        self.assertNotIn(words, other)
                for text in (
                    "設了一把個人 key（`ttk_` 開頭的 key）",
                    "不會把個人 key 送過 RoomCord 的 proxy",
                    "要請設定這把 key 的人換成 AI 部門給的 team key，或把它拿掉。然後停下來。",
                ):
                    self.assertIn(text, personal)
                self.assertIn("要請他通知 AI 部門。然後停下來。", proxy)

    def test_the_only_words_of_pairing_where_roomcord_supplies_the_key_forbid_it(self) -> None:
        # A sentence added to one of these branches that tells the agent to pair shows up here as one more clause.
        for build in (MARKET, TEST):
            # In the order of the text: 開始之前, the two causes of a certificate error, the 401.
            start, personal, proxy, refused = key_set_branches(rendered(build))
            found = [
                clause.strip(" -")
                for branch in (start, personal, proxy, refused)
                for clause in re.split(r"[，。；：（）\n]", branch)
                if PAIRING.search(clause)
            ]
            self.assertEqual(
                found,
                [
                    "不用配對",
                    "跳過下面第 1 到 4 步",
                    "不要執行 `auth login`",
                    "不要請任何人配對、開網址、輸入代碼或提供 key",
                    "不要配對",
                    "配對解決不了這個錯誤",
                    "不要執行 `auth login`",
                    "不要請任何人配對或提供 key",
                    "stderr 那段訊息建議執行 `auth login` 或設定 `TVBS_TRENDS_API_KEY` 時",  # 也不要照做
                ],
                build.kind,
            )
            self.assertIn("stderr 那段訊息建議執行 `auth login` 或設定 `TVBS_TRENDS_API_KEY` 時，也不要照做。", refused)

    def test_a_piped_command_is_judged_by_its_stderr_not_by_the_exit_code(self) -> None:
        # The first example of 常用指令範例 pipes the CLI into jq, and the shell then reports jq's exit code.
        errors = ps.sections(rendered(MARKET))["出錯時"].splitlines()
        (piped,) = [i for i, line in enumerate(errors) if "管線" in line]
        self.assertLess(piped, next(i for i, line in enumerate(errors) if line.startswith("- ")))
        for text in (
            "不要看 exit code",
            "這時 stdout 是空的，或 stderr 有內容，就讀 stderr",
            "依它的文字照下面的規則處理，規則寫的 exit 是多少都當作符合",
            "裡面沒有錯誤訊息時（是空的，或只有 `npm warn`、`npm notice` 開頭這類不是錯誤的提示），CLI 是成功的",
            "不要因為 exit 是 0 就告訴使用者沒有資料",
        ):
            self.assertIn(text, errors[piped])

    def test_an_error_no_rule_names_is_reported_without_its_paths(self) -> None:
        # npm ends its own errors with the path of a log under the home directory, which holds the tenant id.
        (other,) = [line for line in ps.sections(rendered(MARKET))["出錯時"].splitlines() if line.startswith("- 其他的 exit 1")]
        self.assertIn("照 stderr 的原文告訴使用者（拿掉裡面的路徑：", other)
        self.assertIn("路徑裡有 tenant id", other)
        self.assertIn("然後停下來", other)

    def test_a_429_is_waited_out_by_the_person_not_retried(self) -> None:
        errors = ps.sections(rendered(MARKET))["出錯時"]
        (limit,) = [line for line in errors.splitlines() if "HTTP 429" in line]
        self.assertIn("等幾分鐘再問你一次，然後停下來", limit)
        self.assertIn("不要自己再執行，也不要一直重試", limit)

    def test_exit_2_stops_and_explains(self) -> None:
        text = rendered(MARKET)
        rules = ps.sections(text)["一定要遵守"]
        self.assertIn("- **CLI exit 2 時停下來告訴使用者**，附上 stderr 的原文", rules)
        self.assertIn("- exit 2：照〈一定要遵守〉停下來。", ps.sections(text)["出錯時"])

    def test_replies_carry_no_local_paths(self) -> None:
        rules = ps.sections(rendered(MARKET))["一定要遵守"]
        (rule,) = [line for line in rules.splitlines() if line.startswith("- **回覆裡不要附上這個 skill")]
        self.assertIn("`token_path`", rule)
        self.assertIn("`source`", rule)
        self.assertIn("tenant id", rule)

    def test_an_argument_the_cli_refuses_is_fixed_not_reported_as_unreachable(self) -> None:
        errors = ps.sections(rendered(MARKET))["出錯時"].splitlines()
        (arguments,) = [i for i, line in enumerate(errors) if "Missing required option" in line]
        (unreachable,) = [i for i, line in enumerate(errors) if "沒有連上 API" in line]
        self.assertLess(arguments, unreachable)  # the agent reads the bullets in order
        for message in ("must be one of 4, 24, 48", "must not be empty", "Unknown option", "什麼都沒送"):
            self.assertIn(message, errors[arguments])
        (server,) = [line for line in errors if "HTTP 422" in line]
        self.assertNotIn("window-hours", server)

    def test_npx_installing_at_the_same_time_is_retried_once_then_reported(self) -> None:
        # npm 10 fails concurrent first runs of one npx package with these, under exit codes other than 1 and 2.
        for build in (MARKET, TEST):
            found = ps.sections(rendered(build))
            self.assertIn("- exit 不是 0：見〈出錯時〉。", step(found["開始之前"], 1), build.kind)
            errors = found["出錯時"].splitlines()
            (npm,) = [i for i, line in enumerate(errors) if "npm error code EEXIST" in line]
            (other,) = [i for i, line in enumerate(errors) if line.startswith("- 其他的 exit 1")]
            self.assertLess(npm, other, build.kind)
            for text in ("`ENOTEMPTY`", "`ENOENT`", "找不到 `tvbs-trends`", "不論 exit 是多少", "只重試這一次",
                         "拿掉裡面的路徑", "然後停下來"):
                self.assertIn(text, errors[npm], build.kind)

    def test_any_agent_reads_a_command_s_options_from_its_help(self) -> None:
        (options,) = bullet(ps.sections(rendered(MARKET))["保持最新"], "- 一個指令現在有哪些參數")
        help_command = f"`(cd / && npx -y @tvbs-ai/tvbs-trends@{ps.CLI_VERSION} <指令> --help)`"
        self.assertEqual(options, f"- 一個指令現在有哪些參數：執行 {help_command}。")

    def test_a_second_pending_after_approval_is_tried_once_more_then_explained(self) -> None:
        third = step(ps.sections(rendered(MARKET))["開始之前"], 3)
        self.assertIn("等一分鐘再執行一次同一行，還是 `pending` 就停下來", third)


class TestBuild(unittest.TestCase):
    def test_is_its_own_skill_and_talks_to_testing_only(self) -> None:
        text = rendered(TEST)
        self.assertEqual(ps.frontmatter(text)["name"], "trends-query-test")
        self.assertNotIn("trends.tvbs.ai", text)
        self.assertIn("一律連 `https://trends.tvbs.dev`", text)
        self.assertIn("`https://trends.tvbs.dev/account`", text)

    def test_runs_every_cli_command_through_test_cli_sh_and_never_npm(self) -> None:
        text = rendered(TEST)
        self.assertEqual(ps.cli_pins(text), set())
        self.assertIn('`bash scripts/test-cli.sh auth login --no-wait --name "<名稱>"`', text)
        self.assertIn("bash scripts/test-cli.sh latest --geo TW --window-hours 4\n", text)
        self.assertIn(f"這是測試版：CLI {ps.CLI_VERSION} 不從 npm 安裝", text)

    def test_needs_an_https_url_and_a_sha256(self) -> None:
        for url, sha in (
            ("http://example.com/cli.tgz", "0" * 64),
            ("https://example.com/cli.tgz?x=1", "0" * 64),
            ("https://example.com/it's.tgz", "0" * 64),
            ("https://example.com/cli.tgz", "0" * 63),
            ("https://example.com/cli.tgz", "A" * 64),
        ):
            with self.subTest(url=url, sha=sha), self.assertRaises(ValueError):
                ps.testing_build(META, url, sha)


    def test_exit_2_covers_a_package_that_does_not_match(self) -> None:
        test, market = ps.sections(rendered(TEST)), ps.sections(rendered(MARKET))
        for heading in ("一定要遵守", "出錯時"):
            self.assertIn("`test-cli.sh:` 開頭時", test[heading], heading)
            self.assertNotIn("test-cli.sh", market[heading], heading)


class Directives(unittest.TestCase):
    SOURCE = (
        "# Top\nintro\n\n## Rules\n\n- **a** first\n- b second\n  more of b\n- c third\n\n### Sub\nsub text\n"
        "\n## CLI\n\n```bash\nnpx -y @tvbs-ai/tvbs-trends@latest latest --geo TW \\\n  | jq .data\n```\n\n"
        "Help: `npx -y @tvbs-ai/tvbs-trends@latest topic --help`.\n"
    )

    def render(self, template: str, build: ps.Build = MARKET) -> str:
        with mock.patch.object(ps, "check"):  # only the directives here; check has tests of its own
            return ps.render(template, self.SOURCE, build)

    def test_a_section_stops_at_the_next_heading_of_any_level(self) -> None:
        found = ps.sections(self.SOURCE)
        self.assertEqual(found["Top"], "intro")
        self.assertEqual(found["Sub"], "sub text")
        self.assertNotIn("sub text", found["Rules"])

    def test_a_heading_inside_a_code_fence_is_text(self) -> None:
        found = ps.sections("## A\n```bash\n# not a heading\n```\nafter\n")
        self.assertEqual(list(found), ["A"])
        self.assertIn("# not a heading", found["A"])

    def test_the_same_heading_twice_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            ps.sections("## A\nx\n## A\ny\n")

    def test_skip_drops_the_bullet_with_its_indented_lines(self) -> None:
        text = self.render("## Rules\n<!-- include: Rules; skip: b -->\n")
        self.assertIn("- **a** first", text)
        self.assertIn("- c third", text)
        self.assertNotIn("second", text)
        self.assertNotIn("more of b", text)

    def test_a_skip_that_matches_no_bullet_or_two_is_refused(self) -> None:
        for skip in ("z", "a"):  # no bullet starts with z; two start with a
            with self.subTest(skip=skip), self.assertRaises(ValueError):
                ps.without_bullets("- a\n- a again\n", (skip,))

    def test_an_unknown_section_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            self.render("<!-- include: Nowhere -->\n")

    def test_included_cli_commands_are_written_the_build_s_way(self) -> None:
        market = self.render("## CLI\n<!-- include: CLI -->\n")
        self.assertIn(f"(cd / && npx -y @tvbs-ai/tvbs-trends@{ps.CLI_VERSION} latest --geo TW) \\\n  | jq .data", market)
        self.assertIn(f"`(cd / && npx -y @tvbs-ai/tvbs-trends@{ps.CLI_VERSION} topic --help)`", market)
        test = self.render("## CLI\n<!-- include: CLI -->\n", TEST)
        self.assertIn("bash scripts/test-cli.sh latest --geo TW \\\n  | jq .data", test)
        self.assertIn("`bash scripts/test-cli.sh topic --help`", test)

    def test_a_cli_command_it_cannot_rewrite_is_refused(self) -> None:
        for source in (
            "## A\n```bash\nnpx -y @tvbs-ai/tvbs-trends@latest latest | jq .\n```\n",
            "## A\n```bash\nnpx -y @tvbs-ai/tvbs-trends@latest latest  # a comment\n```\n",
            "## A\nRun npx -y @tvbs-ai/tvbs-trends@latest latest in a shell.\n",
        ):
            with self.subTest(source=source), self.assertRaises(ValueError):
                ps.render("## A\n<!-- include: A -->\n", source, MARKET)

    def test_placeholders_are_the_build_s(self) -> None:
        line = "{{id}} {{base}} {{cli_version}} `{{cli auth status}}`"
        self.assertEqual(
            self.render(line),
            f"trends-query https://trends.tvbs.ai {ps.CLI_VERSION} "
            f"`(cd / && npx -y @tvbs-ai/tvbs-trends@{ps.CLI_VERSION} auth status)`\n",
        )
        self.assertEqual(
            self.render(line, TEST),
            f"trends-query-test https://trends.tvbs.dev {ps.CLI_VERSION} `bash scripts/test-cli.sh auth status`\n",
        )

    def test_a_build_block_is_kept_only_in_its_build(self) -> None:
        template = "a\n<!-- build: market -->\nm\n<!-- build: test -->\nt\n<!-- build: end -->\nz\n"
        self.assertEqual(self.render(template), "a\nm\nz\n")
        self.assertEqual(self.render(template, TEST), "a\nt\nz\n")

    def test_a_build_block_that_does_not_end_or_nests_is_refused(self) -> None:
        for template in (
            "<!-- build: market -->\nm\n",
            "<!-- build: end -->\n",
            "<!-- build: test -->\n<!-- build: test -->\n<!-- build: end -->\n",
        ):
            with self.subTest(template=template), self.assertRaises(ValueError):
                self.render(template)


class Check(unittest.TestCase):
    MARKET_OK = f"## A\nnpx -y @tvbs-ai/tvbs-trends@{ps.CLI_VERSION}，CLI {ps.CLI_VERSION}，見〈A〉。\n"
    TEST_OK = "## A\n見〈A〉，https://trends.tvbs.dev。\n"

    def test_refuses_what_would_mislead_an_agent(self) -> None:
        for build, extra in (
            (MARKET, "<!-- include Rules -->"),
            (MARKET, "{{nope}}"),
            (MARKET, "@@CLI_TARBALL_URL@@"),
            (MARKET, "npx -y @tvbs-ai/tvbs-trends@latest"),
            (MARKET, "npx -y @tvbs-ai/tvbs-trends@0.3.0"),
            (MARKET, "CLI 0.3.0"),
            (MARKET, "https://trends.tvbs.dev"),
            (MARKET, "見〈B〉"),
            (TEST, "https://trends.tvbs.ai"),
            (TEST, f"npx -y @tvbs-ai/tvbs-trends@{ps.CLI_VERSION}"),
        ):
            text = (self.MARKET_OK if build is MARKET else self.TEST_OK) + f"{extra}\n"
            with self.subTest(build=build.kind, extra=extra), self.assertRaises(ValueError):
                ps.check(text, build)
        ps.check(self.MARKET_OK, MARKET)
        ps.check(self.TEST_OK, TEST)

    def test_the_market_build_has_to_pin_the_cli(self) -> None:
        with self.assertRaises(ValueError):
            ps.check("## A\n見〈A〉。\n", MARKET)


class CliVersion(unittest.TestCase):
    def test_every_file_here_and_in_both_packages_names_the_one_cli_version(self) -> None:
        texts = {path.name: path.read_text(encoding="utf-8") for path in ps.HERE.rglob("*") if path.suffix in (".md", ".sh")}
        for build in (MARKET, TEST):
            texts |= {f"{build.kind}:{path}": file.content.decode() for path, file in built(build).items()}
        for name, text in texts.items():
            with self.subTest(file=name):
                self.assertLessEqual(ps.cli_pins(text), {ps.CLI_VERSION})
                self.assertLessEqual(set(ps.CLI_MENTION.findall(text)), {ps.CLI_VERSION})

    def test_no_packaged_file_names_another_version(self) -> None:
        # Any MAJOR.MINOR.PATCH, however it is written: an earlier CLI's version left in a sentence is caught too.
        known = {ps.CLI_VERSION, META["version"]}
        for build in (MARKET, TEST):
            for path, file in built(build).items():
                versions = set(re.findall(r"(?<![\d.])\d+\.\d+\.\d+(?![\d.])", file.content.decode()))
                self.assertLessEqual(versions, known, f"{build.kind}:{path}")
        self.assertIn(ps.CLI_VERSION, rendered(MARKET))

    def test_the_test_build_takes_only_the_pinned_cli_package(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            good = npm_package(Path(scratch) / "good.tgz")
            self.assertEqual(ps.cli_tarball_sha256(good), hashlib.sha256(good.read_bytes()).hexdigest())
            for name, version in ((ps.CLI_PACKAGE, "0.3.0"), ("@tvbs-ai/other", ps.CLI_VERSION)):
                with self.subTest(name=name, version=version), self.assertRaises(ValueError):
                    ps.cli_tarball_sha256(npm_package(Path(scratch) / "bad.tgz", name, version))
            not_a_package = Path(scratch) / "plain.tgz"
            not_a_package.write_bytes(b"not a tarball")
            with self.assertRaises(ValueError):
                ps.cli_tarball_sha256(not_a_package)


class Package(unittest.TestCase):
    def test_holds_the_skill_its_manifest_and_the_scripts_of_its_build(self) -> None:
        self.assertEqual(sorted(built(MARKET)), ["SKILL.md", "skill.yaml"])
        self.assertEqual(sorted(built(TEST)), ["SKILL.md", "scripts/test-cli.sh", "skill.yaml"])

    def test_ships_the_scripts_its_text_runs_and_no_others(self) -> None:
        for build in (MARKET, TEST):
            text = rendered(build)
            shipped = {path for path in built(build) if path.startswith("scripts/")}
            with self.subTest(build=build.kind):
                self.assertEqual(set(re.findall(r"scripts/[A-Za-z0-9._-]+\.sh", text)), shipped)
                self.assertEqual(set(re.findall(r"[A-Za-z0-9._-]+\.sh\b", text)), {path.split("/")[1] for path in shipped})
                # A market install may not keep the files' mode: bash reads the script whether or not it is executable.
                for path in shipped:
                    self.assertIn(f"bash {path} ", text)
                    self.assertEqual(re.findall(rf"(?<!bash ){re.escape(path)}(?= )", text), [])

    def test_manifest_names_the_market_id_and_every_other_file_s_sha256(self) -> None:
        for build, name in ((MARKET, META["name"]), (TEST, f"{META['name']}（測試）")):
            files = built(build)
            yaml = files["skill.yaml"].content.decode()
            for line in (
                "schemaVersion: 1",
                "kind: HubSkill",
                f"id: {build.id}",
                f"version: {META['version']}",
                f"name: {json.dumps(name, ensure_ascii=False)}",
                "trustLevel: community",
            ):
                self.assertIn(f"\n{line}\n", f"\n{yaml}", build.kind)
            self.assertIn("\ndescription: \"在 RoomCord 查詢 TVBS Trends", yaml)
            listed = dict(re.findall(r"^ {8}(\S+): ([0-9a-f]{64})$", yaml, re.M))
            expected = {p: hashlib.sha256(f.content).hexdigest() for p, f in files.items() if p != "skill.yaml"}
            self.assertEqual(listed, expected, build.kind)

    def test_the_test_build_s_script_is_filled_in_and_executable(self) -> None:
        test_cli = built(TEST)["scripts/test-cli.sh"]
        self.assertEqual(test_cli.mode, 0o755)
        text = test_cli.content.decode()
        for value in (f"CLI_URL='{TEST.cli_url}'", f"CLI_SHA256='{TEST.cli_sha256}'", "BASE_URL='https://trends.tvbs.dev'"):
            self.assertIn(f"\n{value}\n", text)
        self.assertNotIn("@@", text)

    def test_no_file_holds_key_shaped_text(self) -> None:
        for build in (MARKET, TEST):
            self.assertEqual(ps.key_shaped(built(build)), [], build.kind)
        for leaked in ("ttk_" + "Ab-_" * 10 + "xyz", "TVBS_TRENDS_API_KEY=" + "changeme_newsroom"):
            self.assertEqual(ps.key_shaped({"f": ps.PackageFile(leaked.encode(), 0o644)}), ["f"], leaked)

    def test_no_line_would_be_stopped_by_the_market_s_key_check(self) -> None:
        for build in (MARKET, TEST):
            self.assertEqual(ps.stopped_by_key_check(built(build)), [], build.kind)
        # Each sample is put together here, so this file holds no such line. The first is the line of 0.1.0's
        # script that the market stopped.
        stopped = (
            "TOKEN" + "_SHAPE='ttk_[A-Za-z0-9_-]{20}'",
            "X-API-" + "Key: a1B2c3D4e5F6",
            "client_" + 'secret = "s3cr3t-value-0001"',
            "# the api " + "key: changeme_newsroom",
            "PASS" + "WORD=hunter2hunter2",
        )
        passed = (
            '[ -n "${TVBS_TRENDS_API_KEY:+x}" ] && k=set',
            "不要加 `--api-key`，也不要設定或更改 `TVBS_TRENDS_API_KEY`。",
            "key=set agent=room",
            "window_hours=24 num_trends=10",
        )
        for line in stopped:
            files = {"f": ps.PackageFile(f"first\n{line}\n".encode(), 0o644)}
            self.assertEqual(ps.stopped_by_key_check(files), ["f:2"], line)
        for line in passed:
            self.assertEqual(ps.stopped_by_key_check({"f": ps.PackageFile(line.encode(), 0o644)}), [], line)

    def test_pack_refuses_a_line_the_market_s_key_check_would_stop(self) -> None:
        stopped = "api_" + "key: changeme_newsroom"
        files = {**built(MARKET), "scripts/extra.sh": ps.PackageFile(stopped.encode(), 0o755)}
        with tempfile.TemporaryDirectory() as scratch, mock.patch.object(ps, "package_files", return_value=files):
            with self.assertRaises(ValueError) as caught:
                ps.pack(Path(scratch), MARKET)
            self.assertIn("scripts/extra.sh:1", str(caught.exception))
            self.assertEqual(list(Path(scratch).iterdir()), [])

    def test_no_file_of_this_folder_holds_key_shaped_text(self) -> None:
        # Not only what is packed: the README, the tests and the scripts are public in the repo too.
        files = {
            str(path.relative_to(ps.HERE)): ps.PackageFile(path.read_bytes(), 0)
            for path in ps.HERE.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
        }
        for name in ("README.md", "SKILL.template.md", "pack_skill.py", "test_scripts.py", "scripts/test-cli.sh"):
            self.assertIn(name, files)
        self.assertEqual(ps.key_shaped(files), [])

    def test_a_skill_name_other_than_the_market_id_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            ps.package_files(rendered(MARKET), META, TEST)

    def test_meta_is_checked(self) -> None:
        bad = (
            {**META, "version": "1.0"},
            {**META, "id": "Trends"},
            {**META, "trustLevel": "first_party"},
            {**META, "extra": "x"},
        )
        with tempfile.TemporaryDirectory() as scratch:
            for meta in bad:
                path = Path(scratch) / "skill.json"
                path.write_text(json.dumps(meta), encoding="utf-8")
                with self.subTest(meta=meta), self.assertRaises(ValueError):
                    ps.load_meta(path)


class Tarball(unittest.TestCase):
    def test_files_at_the_root_with_nothing_that_changes_between_runs(self) -> None:
        files = built(TEST)
        tgz = ps.tarball(files)
        self.assertEqual(tgz, ps.tarball(built(TEST)))
        self.assertEqual(tgz[4:8], b"\0\0\0\0")  # the gzip header's mtime
        found = members(tgz)
        self.assertEqual(sorted(found), sorted(files))
        for path, (info, content) in found.items():
            self.assertEqual((info.mtime, info.uid, info.gid, info.uname, info.gname), (0, 0, 0, "", ""), path)
            self.assertEqual((info.mode, content), (files[path].mode, files[path].content), path)
            self.assertTrue(info.isreg(), path)

    def test_pack_writes_the_versioned_tgz_of_each_build(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            for build in (MARKET, TEST):
                target = ps.pack(Path(scratch), build)
                self.assertEqual(target.name, f"{build.id}-{META['version']}.tgz")
                self.assertEqual(target.read_bytes(), ps.tarball(built(build)))

    def test_pack_refuses_an_out_of_date_skill_md(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            stale = Path(scratch) / "SKILL.md"
            stale.write_text("old\n", encoding="utf-8")
            with mock.patch.object(ps, "RENDERED", stale), self.assertRaises(ValueError) as caught:
                ps.pack(Path(scratch), MARKET)
            self.assertIn(ps.REGENERATE, str(caught.exception))


class Main(unittest.TestCase):
    def test_usage_errors_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            for argv in (
                ["--pack"],
                ["--pack", "/nonexistent-dir"],
                ["--other"],
                ["--pack", scratch, "--test"],
                ["--pack", scratch, "--cli-url", "https://example.com/cli.tgz"],
                ["--test", "--cli-tarball", "x.tgz", "--cli-url", "https://example.com/cli.tgz"],
            ):
                with self.subTest(argv=argv), mock.patch("sys.stderr", io.StringIO()):
                    with self.assertRaises(SystemExit) as caught:
                        ps.main(argv)
                    self.assertEqual(caught.exception.code, 2)

    def test_rendering_writes_skill_md_only_when_it_changed(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            target = Path(scratch) / "SKILL.md"  # never the committed file: the sync test has to see it as it is
            with mock.patch.object(ps, "RENDERED", target):
                with mock.patch("sys.stdout", io.StringIO()) as first:
                    self.assertEqual(ps.main([]), 0)
                with mock.patch("sys.stdout", io.StringIO()) as again:
                    self.assertEqual(ps.main([]), 0)
            self.assertEqual(target.read_text(encoding="utf-8"), rendered(MARKET))
            self.assertEqual((first.getvalue(), again.getvalue()), ("SKILL.md\n", ""))

    def test_the_test_build_packs_from_the_cli_package_and_its_url(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            cli = npm_package(Path(scratch) / "cli.tgz")
            argv = ["--pack", scratch, "--test", "--cli-tarball", str(cli), "--cli-url", "https://example.com/cli.tgz"]
            with mock.patch("sys.stdout", io.StringIO()) as out:
                self.assertEqual(ps.main(argv), 0)
            target = Path(scratch) / f"trends-query-test-{META['version']}.tgz"
            self.assertEqual(out.getvalue(), f"{target}\nsha256 {hashlib.sha256(target.read_bytes()).hexdigest()}\n")
            script = members(target.read_bytes())["scripts/test-cli.sh"][1].decode()
            self.assertIn(f"CLI_SHA256='{hashlib.sha256(cli.read_bytes()).hexdigest()}'", script)

    def test_a_refused_pack_exits_1(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            wrong = npm_package(Path(scratch) / "old.tgz", version="0.3.0")
            argv = ["--pack", scratch, "--test", "--cli-tarball", str(wrong), "--cli-url", "https://example.com/cli.tgz"]
            with mock.patch("sys.stderr", io.StringIO()) as err:
                self.assertEqual(ps.main(argv), 1)
            self.assertIn("0.3.0", err.getvalue())


if __name__ == "__main__":
    unittest.main()
