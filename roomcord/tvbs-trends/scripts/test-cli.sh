#!/usr/bin/env bash
# Test build only (trends-query-test): runs a TVBS Trends CLI that is not on npm yet, against the test environment.
# pack_skill.py --test fills in the three values below; this copy, with the placeholders, refuses to run.
#
#   bash scripts/test-cli.sh auth login --no-wait --name "RoomCord Assistant"
#   bash scripts/test-cli.sh latest --geo TW --window-hours 4
#
# Before every run it checks the CLI package's SHA-256, downloading the package first when it is missing or does not
# match. A download that does not match is deleted and nothing runs (exit 2). Then it runs that package with npx from
# /, so no .npmrc or node_modules of the calling directory takes part, and adds --base-url, so every call goes to the
# test environment. Exit status: the CLI's; 2 when the package does not match; 1 when it could not be downloaded.
set -euo pipefail
CLI_URL='@@CLI_TARBALL_URL@@'
CLI_SHA256='@@CLI_TARBALL_SHA256@@'
BASE_URL='@@BASE_URL@@'
MAX_SECONDS=120

fail() {
  echo "test-cli.sh: $1" >&2
  exit "$2"
}
[[ "$CLI_SHA256" =~ ^[0-9a-f]{64}$ && "$CLI_URL" == https://* && "$BASE_URL" == https://* ]] ||
  fail "this copy has no CLI package filled in: build the test package with pack_skill.py --test" 2

sha256() {
  if command -v sha256sum >/dev/null; then sha256sum -- "$1" | cut -d' ' -f1; else shasum -a 256 -- "$1" | cut -d' ' -f1; fi
}

dir="${XDG_CACHE_HOME:-$HOME/.cache}/trends-query-test"
# Named by its hash: npx keeps what it installed from a path, so a new package never reuses an old install.
package="$dir/tvbs-trends-$CLI_SHA256.tgz"
if [[ ! -f "$package" || "$(sha256 "$package")" != "$CLI_SHA256" ]]; then
  mkdir -p "$dir"
  # Each run downloads into a file of its own and moves it into place only once it matches: runs at the same time
  # never write into, check or delete one another's download, and the package is never seen half written.
  part="$(mktemp "$dir/download.XXXXXX")" # the X's last: BSD mktemp fills only trailing ones
  curl -q --fail --silent --show-error --proto '=https' --max-time "$MAX_SECONDS" -o "$part" "$CLI_URL" ||
    { rm -f "$part"; fail "could not download the CLI package from $CLI_URL" 1; }
  [[ "$(sha256 "$part")" == "$CLI_SHA256" ]] ||
    { rm -f "$part"; fail "the downloaded CLI package does not have the SHA-256 this skill pins; nothing was run" 2; }
  mv -f "$part" "$package"
fi

cd /
exec npx -y --package "$package" -- tvbs-trends "$@" --base-url "$BASE_URL"
