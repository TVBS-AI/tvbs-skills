"""Builds the RoomCord edition of the trends-query skill: a package for the RoomCord skill market.

The Claude Code skill (plugins/tvbs-trends/skills/trends-query/) stays the one source of what an agent needs to know
about the API: which command answers which question, the options, the response envelope and the common cases. The
RoomCord edition takes those sections as they are and writes its own text only where a RoomCord agent differs: it
always uses one server and one CLI, pinned to CLI_VERSION; an agent runs the data commands at once and lets the CLI
choose RoomCord's identity or a key; it pairs only when the CLI says it has neither, and keeps that key in its home.

    python3 pack_skill.py                     renders SKILL.md (the market build) from SKILL.template.md
    python3 pack_skill.py --pack DIR          writes DIR/trends-query-<version>.tgz and prints its SHA-256
    python3 pack_skill.py --pack DIR --test --cli-tarball TGZ --cli-url URL
                                              writes DIR/trends-query-test-<version>.tgz: the private test build

Two builds come from the same sources. The market build talks to production and runs the CLI from npm. The test build
talks to the test environment and runs a CLI that is not on npm yet: scripts/test-cli.sh downloads TGZ from URL,
checks the SHA-256 this script takes from TGZ, and runs it with npx. Only the market build's SKILL.md is committed,
so a change to the Claude Code skill shows up as a diff of the RoomCord one; the tests fail until it is rendered again.

SKILL.template.md is SKILL.md with directives, each alone on its line, and placeholders:

    <!-- include: <heading> -->                    the text of that section of the Claude Code SKILL.md
    <!-- include: <heading>; skip: <a> | <b> -->   the same, without the bullets whose text starts with <a> or <b>
    <!-- build: market --> ... <!-- build: end -->  lines kept only in that build (market or test); a block of
                                                   the other build may follow at once, before the end
    {{id}} {{skill_version}}                       the build's market id, and the skill's version from skill.json
    {{base}} {{cli_version}}                       the build's server, and the CLI version
    {{cli <args>}}                                 the build's whole command line that runs the CLI with <args>

A section's text runs from its heading to the next heading of any level, so a section never brings its subsections.
The Claude Code skill runs `npx -y @tvbs-ai/tvbs-trends@latest`; an included section has each such command written
the build's way, and nothing of it is left. The package holds, at its root, SKILL.md and skill.yaml (the manifest,
with the SHA-256 of every other file); the test build also holds scripts/test-cli.sh. Every entry has mtime 0 and
owner 0, so packing one commit twice gives the same bytes.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import sys
import tarfile
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "SKILL.template.md"
RENDERED = HERE / "SKILL.md"
META = HERE / "skill.json"
SCRIPTS = HERE / "scripts"
REPO = HERE.parents[1]
CLAUDE_CODE_SKILL = REPO / "plugins/tvbs-trends/skills/trends-query"
REGENERATE = "python3 roomcord/tvbs-trends/pack_skill.py"

CLI_PACKAGE = "@tvbs-ai/tvbs-trends"
# The CLI the RoomCord edition runs. It tries the agent's RoomCord identity before any key, and sends the key when the
# server or the Hub's egress proxy refuses the identity; it trusts the certificate authorities its environment trusts
# (so RoomCord's egress proxy works for every key, personal ones too), and tells an out-of-date agent the exact skill
# update to run. The skill's 〈失敗時怎麼做〉 keys on that version's messages.
CLI_VERSION = "0.6.1"
CLAUDE_CODE_CLI = f"npx -y {CLI_PACKAGE}@latest"
CLI_PIN = re.compile(rf"{re.escape(CLI_PACKAGE)}@([0-9A-Za-z.-]+)")
CLI_MENTION = re.compile(r"\bCLI (\d+\.\d+\.\d+)")
PRODUCTION = "https://trends.tvbs.ai"
TESTING = "https://trends.tvbs.dev"
# A personal token (ttk_ and 43 base64url characters), or a value written after the key's variable.
KEY_SHAPES = (re.compile(r"ttk_[A-Za-z0-9_-]{43}"), re.compile(r"TVBS_TRENDS_API_KEY=[A-Za-z0-9_-]{8}"))
# The market's key check before a publish, as README.md describes it: a line with name=value or name: value, where
# the name holds one of these words and the value looks like a key. The market does not publish its pattern. This one
# is set from what is known: it stops the line the first publish was stopped on, and no line that was published.
MARKET_KEY_CHECK = re.compile(
    r"(?i)[a-z0-9_-]*(?:secret|token|passw(?:or)?d|api[ _-]?key)[a-z0-9_-]*[\"'`]?\s*[=:]\s*[\"'`]?[!-~]{8,}"
)
# test-cli.sh's values, which only the test build fills in.
PLACEHOLDERS = ("@@CLI_TARBALL_URL@@", "@@CLI_TARBALL_SHA256@@", "@@BASE_URL@@")
URL = re.compile(r"^https://[A-Za-z0-9.-]+(/[A-Za-z0-9._~%+-]+)+$")

HEADING = re.compile(r"^(#{1,6}) (.+?)\s*$")
FENCE = re.compile(r"^\s*```")
DIRECTIVE = re.compile(r"^<!-- include: (?P<heading>[^;]+?)(?:; skip: (?P<skip>.+?))? -->$")
BUILD_BLOCK = re.compile(r"^<!-- build: (?P<kind>market|test|end) -->$")
PLACEHOLDER = re.compile(r"\{\{(?P<name>id|skill_version|base|cli_version|cli (?P<args>[^}]+))\}\}")
REFERENCE = re.compile(r"〈([^〉]+)〉")
FRONTMATTER = re.compile(r"\A---\n(?P<body>.*?)\n---\n", re.S)
CODE_LINE = re.compile(rf"^(?P<indent>\s*){re.escape(CLAUDE_CODE_CLI)} (?P<args>.*?)(?P<more> \\)?$")
INLINE_COMMAND = re.compile(rf"`{re.escape(CLAUDE_CODE_CLI)} (?P<args>[^`]+)`")
SHELL_SYNTAX = re.compile(r"[|;&#`$]")
MARKET_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")

FILE_MODE = 0o644
SCRIPT_MODE = 0o755


class Build(NamedTuple):
    """One package: `kind` is market or test, `version` is the skill's. The test build also has the CLI package it
    downloads."""

    kind: str
    id: str
    version: str
    name: str
    base: str
    cli_url: str = ""
    cli_sha256: str = ""


class PackageFile(NamedTuple):
    content: bytes
    mode: int


def market_build(meta: Mapping[str, str]) -> Build:
    return Build("market", meta["id"], meta["version"], meta["name"], PRODUCTION)


def testing_build(meta: Mapping[str, str], cli_url: str, cli_sha256: str) -> Build:
    if not URL.match(cli_url):
        raise ValueError(f"--cli-url is an https:// address of letters, digits and . _ ~ % + - only: {cli_url}")
    if not re.fullmatch(r"[0-9a-f]{64}", cli_sha256):
        raise ValueError("the CLI package's SHA-256 is 64 lowercase hex digits")
    name = f"{meta['name']}（測試）"
    return Build("test", f"{meta['id']}-test", meta["version"], name, TESTING, cli_url, cli_sha256)


def cli_command(build: Build, args: str) -> str:
    """The whole command line that runs the CLI with `args` in `build`."""
    if build.kind == "market":
        return f"(cd / && npx -y {CLI_PACKAGE}@{CLI_VERSION} {args})"
    return f"bash scripts/test-cli.sh {args}"


def _plain_args(args: str) -> str:
    if SHELL_SYNTAX.search(args):
        raise ValueError(f"cannot rewrite a CLI command with shell syntax in its arguments: {args}")
    return args


def with_build_commands(text: str, build: Build) -> str:
    """`text` with each command of the Claude Code skill, `npx -y @tvbs-ai/tvbs-trends@latest <args>`, written as
    `build` runs the CLI: a line of a code block (which may go on with ` \\` to a pipe), or an inline code span."""
    lines = []
    in_fence = False
    for line in text.split("\n"):
        if FENCE.match(line):
            in_fence = not in_fence
        elif in_fence and (code := CODE_LINE.match(line)):
            command = cli_command(build, _plain_args(code.group("args")))
            line = f"{code.group('indent')}{command}{code.group('more') or ''}"
        elif not in_fence:
            line = INLINE_COMMAND.sub(lambda m: f"`{cli_command(build, _plain_args(m.group('args')))}`", line)
        lines.append(line)
    rewritten = "\n".join(lines)
    if f"{CLI_PACKAGE}@latest" in rewritten:
        raise ValueError("a CLI command of the Claude Code skill is written in a way this script cannot rewrite")
    return rewritten


def sections(markdown: str) -> dict[str, str]:
    """Each heading's title and its text: the lines up to the next heading of any level, without blank lines at
    either end. A line in a code fence is never a heading."""
    found: dict[str, list[str]] = {}
    current: list[str] | None = None
    in_fence = False
    for line in markdown.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
        heading = None if in_fence else HEADING.match(line)
        if heading:
            title = heading.group(2)
            if title in found:
                raise ValueError(f"heading {title!r} appears twice")
            current = found[title] = []
        elif current is not None:
            current.append(line)
    return {title: "\n".join(lines).strip("\n") for title, lines in found.items()}


def _bullet_text(bullet: str) -> str:
    return bullet.removeprefix("- ").removeprefix("**")


def without_bullets(text: str, skips: tuple[str, ...]) -> str:
    """`text` without each top-level bullet (a line starting with "- " and the indented lines after it) whose text,
    after "- " and an opening "**", starts with one of `skips`. Each skip has to match exactly one bullet."""
    blocks: list[list[str]] = []
    for line in text.split("\n"):
        if line.startswith("- ") or not blocks or not line.startswith((" ", "\t")):
            blocks.append([line])
        else:
            blocks[-1].append(line)
    kept: list[list[str]] = []
    matched = dict.fromkeys(skips, 0)
    for block in blocks:
        hits = [skip for skip in skips if block[0].startswith("- ") and _bullet_text(block[0]).startswith(skip)]
        for skip in hits:
            matched[skip] += 1
        if not hits:
            kept.append(block)
    wrong = {skip: count for skip, count in matched.items() if count != 1}
    if wrong:
        raise ValueError(f"each skip must match one bullet: {wrong}")
    return "\n".join(line for block in kept for line in block)


def _included(directive: re.Match[str], source: Mapping[str, str], build: Build) -> str:
    heading = directive.group("heading").strip()
    if heading not in source:
        raise ValueError(f"no section {heading!r} in the Claude Code SKILL.md")
    skip = directive.group("skip")
    skips = tuple(part.strip() for part in skip.split("|")) if skip else ()
    text = without_bullets(source[heading], skips) if skips else source[heading]
    return with_build_commands(text, build)


def _placeholders(line: str, build: Build) -> str:
    def value(match: re.Match[str]) -> str:
        name = match.group("name")
        if name == "id":
            return build.id
        if name == "skill_version":
            return build.version
        if name == "base":
            return build.base
        if name == "cli_version":
            return CLI_VERSION
        return cli_command(build, match.group("args"))

    return PLACEHOLDER.sub(value, line)


def cli_pins(markdown: str) -> set[str]:
    return set(CLI_PIN.findall(markdown))


def check(rendered: str, build: Build) -> None:
    """Refuses a rendered SKILL.md that would mislead a RoomCord agent: a directive or placeholder left over, a CLI
    other than the build's, the other build's server, or a 〈…〉 that names no heading of its own."""
    leftover = [line for line in rendered.splitlines() if line.startswith("<!--") or "{{" in line or "@@" in line]
    if leftover:
        raise ValueError(f"directive or placeholder not understood: {leftover[0]}")
    pins = cli_pins(rendered)
    expected = {CLI_VERSION} if build.kind == "market" else set()
    if pins != expected:
        raise ValueError(f"the {build.kind} build pins the CLI as {sorted(pins)}, not {sorted(expected)}")
    mentions = set(CLI_MENTION.findall(rendered))
    if mentions - {CLI_VERSION}:
        raise ValueError(f"the {build.kind} build names CLI versions {sorted(mentions)}, not {CLI_VERSION}")
    other = TESTING if build.kind == "market" else PRODUCTION
    if other.removeprefix("https://") in rendered:
        raise ValueError(f"the {build.kind} build names {other}")
    titles = set(sections(rendered))
    dangling = sorted(set(REFERENCE.findall(rendered)) - titles)
    if dangling:
        raise ValueError(f"〈…〉 names no heading: {dangling}")


def render(template: str, claude_code_skill: str, build: Build) -> str:
    """SKILL.md of `build`: `template` with each directive replaced by what it includes or keeps."""
    source = sections(claude_code_skill)
    lines = []
    block = "end"
    for line in template.splitlines():
        if marker := BUILD_BLOCK.match(line):
            kind = marker.group("kind")
            if kind == block:  # a block of the other build may follow at once; the last one ends
                raise ValueError(f"build blocks do not nest and each one ends: {line}")
            block = kind
            continue
        if block not in ("end", build.kind):
            continue
        directive = DIRECTIVE.match(line)
        lines.append(_included(directive, source, build) if directive else _placeholders(line, build))
    if block != "end":
        raise ValueError("a build block has no <!-- build: end -->")
    rendered = "\n".join(lines) + "\n"
    check(rendered, build)
    return rendered


def frontmatter(skill_md: str) -> dict[str, str]:
    """The `key: value` lines between the opening and closing `---` (one line each, as SKILL.md writes them)."""
    match = FRONTMATTER.match(skill_md)
    if not match:
        raise ValueError("SKILL.md has no frontmatter")
    pairs = (line.split(": ", 1) for line in match.group("body").splitlines())
    return {key: value for key, value in pairs}


def load_meta(path: Path = META) -> dict[str, str]:
    meta = json.loads(path.read_text(encoding="utf-8"))
    if set(meta) != {"id", "version", "name", "trustLevel"}:
        raise ValueError(f"{path.name} has the fields id, version, name and trustLevel, nothing else")
    if not MARKET_ID.match(meta["id"]) or not SEMVER.match(meta["version"]):
        raise ValueError(f"{path.name}: id is a lowercase slug and version is MAJOR.MINOR.PATCH")
    if meta["trustLevel"] != "community":
        raise ValueError(f"{path.name}: a skill a tenant publishes is community")
    return meta


def cli_tarball_sha256(path: Path) -> str:
    """The SHA-256 of an npm package of the CLI, after checking it is CLI_VERSION of CLI_PACKAGE."""
    content = path.read_bytes()
    try:
        with tarfile.open(fileobj=io.BytesIO(content), mode="r:gz") as tar:
            member = tar.extractfile("package/package.json")
            package = json.loads(member.read()) if member else {}
    except (tarfile.TarError, KeyError, ValueError) as error:
        raise ValueError(f"{path} is not an npm package with a package.json: {error}") from None
    found = (package.get("name"), package.get("version"))
    if found != (CLI_PACKAGE, CLI_VERSION):
        raise ValueError(f"{path} is {found[0]}@{found[1]}, not {CLI_PACKAGE}@{CLI_VERSION}")
    return hashlib.sha256(content).hexdigest()


def manifest(meta: Mapping[str, str], build: Build, description: str, files: Mapping[str, PackageFile]) -> str:
    """skill.yaml as the market's packages write it. Text values are JSON strings, which YAML reads the same."""
    lines = [
        "schemaVersion: 1",
        "kind: HubSkill",
        f"id: {build.id}",
        f"version: {meta['version']}",
        f"name: {json.dumps(build.name, ensure_ascii=False)}",
        f"description: {json.dumps(description, ensure_ascii=False)}",
        f"trustLevel: {meta['trustLevel']}",
        "checksums:",
        "    algorithm: sha256",
        "    files:",
    ]
    lines += [f"        {path}: {hashlib.sha256(file.content).hexdigest()}" for path, file in sorted(files.items())]
    return "\n".join(lines) + "\n"


def filled_test_cli(build: Build) -> bytes:
    """scripts/test-cli.sh with the test build's CLI package and server filled in."""
    text = (SCRIPTS / "test-cli.sh").read_text(encoding="utf-8")
    for placeholder, value in zip(PLACEHOLDERS, (build.cli_url, build.cli_sha256, build.base)):
        if text.count(placeholder) != 1:
            raise ValueError(f"scripts/test-cli.sh must hold {placeholder} once")
        text = text.replace(placeholder, value)
    return text.encode()


def package_files(rendered: str, meta: Mapping[str, str], build: Build) -> dict[str, PackageFile]:
    """Every file of the package, by its path in the package."""
    head = frontmatter(rendered)
    if head.get("name") != build.id:
        raise ValueError(f"SKILL.md's name is {head.get('name')!r}, the market id is {build.id!r}")
    files = {"SKILL.md": PackageFile(rendered.encode(), FILE_MODE)}
    if build.kind == "test":
        files["scripts/test-cli.sh"] = PackageFile(filled_test_cli(build), SCRIPT_MODE)
    yaml = manifest(meta, build, head["description"], files)
    return {**files, "skill.yaml": PackageFile(yaml.encode(), FILE_MODE)}


def key_shaped(files: Mapping[str, PackageFile]) -> list[str]:
    """The paths of the files that hold text shaped like a key."""
    return sorted(path for path, file in files.items() if any(s.search(file.content.decode()) for s in KEY_SHAPES))


def stopped_by_key_check(files: Mapping[str, PackageFile]) -> list[str]:
    """`path:line` of each line the market's key check would stop."""
    return [
        f"{path}:{number}"
        for path, file in sorted(files.items())
        for number, line in enumerate(file.content.decode().splitlines(), 1)
        if MARKET_KEY_CHECK.search(line)
    ]


def tarball(files: Mapping[str, PackageFile]) -> bytes:
    """A gzipped tar of `files` at its root, in path order, with nothing that changes from one run to the next."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for path, file in sorted(files.items()):
            info = tarfile.TarInfo(path)
            info.size, info.mode, info.mtime = len(file.content), file.mode, 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            tar.addfile(info, io.BytesIO(file.content))
    packed = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=packed, mtime=0) as gz:
        gz.write(raw.getvalue())
    return packed.getvalue()


def rendered_now(build: Build) -> str:
    template = TEMPLATE.read_text(encoding="utf-8")
    return render(template, (CLAUDE_CODE_SKILL / "SKILL.md").read_text(encoding="utf-8"), build)


def pack(out: Path, build: Build) -> Path:
    """Writes the package of `build` into `out`. The market build packs the committed SKILL.md, after checking it is
    the one the sources render."""
    meta = load_meta()
    rendered = rendered_now(build)
    if build.kind == "market" and RENDERED.read_text(encoding="utf-8") != rendered:
        raise ValueError(f"roomcord/tvbs-trends/SKILL.md is out of date: run {REGENERATE}")
    files = package_files(rendered, meta, build)
    leaked = key_shaped(files)
    if leaked:
        raise ValueError(f"key-shaped text in {leaked}")
    stopped = stopped_by_key_check(files)
    if stopped:
        raise ValueError(f"the market's key check would stop {stopped}")
    target = out / f"{build.id}-{meta['version']}.tgz"
    target.write_bytes(tarball(files))
    return target


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=REGENERATE, description="Render or pack the RoomCord trends-query skill.")
    parser.add_argument("--pack", metavar="DIR", type=Path, help="write the package into this existing directory")
    parser.add_argument("--test", action="store_true", help="pack the private test build instead of the market one")
    parser.add_argument("--cli-tarball", metavar="TGZ", type=Path, help="test build: the CLI package (npm pack)")
    parser.add_argument("--cli-url", metavar="URL", help="test build: the https:// address TGZ is downloaded from")
    return parser


def main(argv: list[str]) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    test_options = args.cli_tarball is not None or args.cli_url is not None
    if args.test and (args.pack is None or args.cli_tarball is None or args.cli_url is None):
        parser.error("--test needs --pack, --cli-tarball and --cli-url")
    if test_options and not args.test:
        parser.error("--cli-tarball and --cli-url are for --test only")
    if args.pack is not None and not args.pack.is_dir():
        parser.error(f"--pack needs an existing directory: {args.pack}")
    try:
        meta = load_meta()
        if args.pack is None:
            rendered = rendered_now(market_build(meta))
            if not RENDERED.exists() or RENDERED.read_text(encoding="utf-8") != rendered:
                RENDERED.write_text(rendered, encoding="utf-8")
                print(RENDERED.name)
            return 0
        build = market_build(meta)
        if args.test:
            build = testing_build(meta, args.cli_url, cli_tarball_sha256(args.cli_tarball))
        target = pack(args.pack, build)
    except (ValueError, OSError) as error:
        print(f"pack_skill: {error}", file=sys.stderr)
        return 1
    print(f"{target}\nsha256 {hashlib.sha256(target.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
