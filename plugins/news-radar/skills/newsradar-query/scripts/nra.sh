#!/usr/bin/env bash
# One request to the NewsRadar API, with the key taken from the environment. The skill's fallback: its CLI
# (SKILL.md) pairs for a personal key and sends requests; this script is for a network that must go through a proxy,
# a machine that, as its person says, has no Node 22 and cannot have Node 22 installed, and an environment that sets
# NODE_EXTRA_CA_CERTS, where the CLI refuses to run (curl here never gets that variable, see CURL_VARIABLES). It
# reads a key from NEWSRADAR_API_KEY only, never the CLI's files.
#
#   scripts/nra.sh GET  /v1/dimensions/category
#   scripts/nra.sh POST /v1/articles/search '{"q": "颱風", "size": 5}'
#   scripts/nra.sh POST /v1/articles/lookup @body.json
#   scripts/nra.sh DELETE /v1/auth/keys/<key_id>        (revokes a personal key of one's own)
#   scripts/nra.sh GET  /llms.txt                      (public: sent without the key)
#   scripts/nra.sh GET  /v1/openapi.json               (public)
#
# NEWSRADAR_API_URL   https://<host> of the API, no path: one of ALLOWED_HOSTS below. The key goes nowhere else.
# NEWSRADAR_API_KEY   a team key (nra_) or a personal key (nrp_), of the environment ALLOWED_HOSTS names for that
#                     host, or the stand-in a managed egress proxy puts there for one (see STAND_IN_PATTERN). It
#                     reaches curl on stdin (-K -): never on a command line, never printed.
# NEWSRADAR_AGENT_RUN_ID (optional) is sent as X-Agent-Run-Id, so the calls of one task can be found together:
#                     1 to 64 letters, digits and . _ : - (a header: a line break in it would add headers of its own).
#
# stdout: the response body, whatever the status; nothing when curl failed. stderr: one line, "HTTP <status>".
# Exit status: 0 for 2xx; 22 for any other HTTP status (the body is the error envelope: read code and hint);
# 2 for wrong usage or a missing variable (nothing was sent); 1 when curl itself failed (no connection, a TLS error,
# an answer over MAX_BYTES).
set -euo pipefail
set +x          # a trace would print the key
export LC_ALL=C # the patterns below are ASCII ranges, whatever the caller's locale
unset CDPATH    # cd goes where it is told and prints nothing
# Commands are looked for in the absolute directories of PATH only. A relative entry, or an empty one, is the
# directory the script runs in: a file there named env or curl would be run instead, and read the key on its stdin.
absolute='' rest="${PATH:-}:"
while [[ -n "$rest" ]]; do
  [[ "${rest%%:*}" != /* ]] || absolute+="${absolute:+:}${rest%%:*}"
  rest="${rest#*:}"
done
export PATH="${absolute:-/usr/bin:/bin}"
# The key is the script's own from here on: no command it runs has it in its environment.
key="${NEWSRADAR_API_KEY:-}"
unset NEWSRADAR_API_KEY

MAX_SECONDS=35 # the service gives up after 30 s
# Many times the largest page (/llms-full.txt is under 200 KB).
MAX_BYTES=8388608 # 8 MiB, of an answer or of a body file (SKILL.md says the same)
SKILL_VERSION=0.4.1 # the plugin's version (.claude-plugin/plugin.json), sent in X-Client
KEY_PATTERN='^nr[ap]_(dev|stg|prd)_[0-9A-Za-z]{43}$' # a team key (nra_) or a personal key (nrp_)
# RoomCord's managed egress gives an agent a stand-in with a key's shape and random letters and digits, the
# environment included (measured once, 2026-12-03; RoomCord does not document it). Its proxy swaps it for the key on
# the hosts it lists. A value of this shape whose environment is not dev, stg or prd is never a key, so it may go to
# any host of ALLOWED_HOSTS; a real key keeps going only to a host of its own environment.
STAND_IN_PATTERN='^nr[ap]_[0-9A-Za-z]{3}_[0-9A-Za-z]{43}$'
# Any secret a caller may hold, anywhere in a text: a team key, a personal key, a pairing's device code (nrd_), or a
# stand-in for a key.
SECRET_SHAPE='nr[apd]_[0-9A-Za-z]{3}_[0-9A-Za-z]{43}'
# Every host the key may be sent to, written out in full, after the environment whose keys it takes (the <env> of
# nra_<env>_... and nrp_<env>_...): a key goes only to a host of its own environment. A suffix pattern is not enough: a shared hosting
# domain is open to anybody's service, and a request to one of those would hand over the key. A new host is a new
# release of this script; no environment variable and no argument adds one.
ALLOWED_HOSTS=(
  prd newsradar-api.tvbs.ai
  stg newsradar-api.tvbs.dev
)
PATH_PATTERN='^/[A-Za-z0-9/._~%?&=+:,@!*()-]*$'
PUBLIC_PATTERN='^/(llms(-full)?\.txt|v1/openapi\.json|docs/[a-z/-]+\.md)$'
# The pairing calls answer with a device code and then the new key, which this script would print to stdout: they are
# the CLI's (auth login), which keeps both out of its output. Matched on the path as resolved (see resolved below).
PAIRING_PATTERN='^/v1/auth/pairings(/poll)?$'
CONTROL_PATTERN='%([01][0-9A-Fa-f]|7[Ff])' # %00 to %1F and %7F, written with percent-encoding
RUN_ID_PATTERN='^[A-Za-z0-9._:-]{1,64}$'
# In any case (/DEV is /dev on a case-insensitive disk, as macOS has); pwd -P keeps the two slashes of //dev.
SYSTEM_DIR_PATTERN='^/+([Dd][Ee][Vv]|[Pp][Rr][Oo][Cc])/'
# curl gets PATH and these, and nothing else of the environment: not the key, nor anything that makes it trust another
# certificate, read a configuration or write down the session's keys. Only the system's trust store decides who the
# key is sent to. A proxy is kept (a company network may need one): TLS keeps the key from it. SYSTEMROOT: Windows.
CURL_VARIABLES=(HTTPS_PROXY https_proxy ALL_PROXY all_proxy NO_PROXY no_proxy SYSTEMROOT)

usage() {
  echo "usage: nra.sh <GET|POST|DELETE> </path> [json | @file]   (needs NEWSRADAR_API_URL and NEWSRADAR_API_KEY)" >&2
  echo "error: $*" >&2
  exit 2
}

# The path with its . and .. segments resolved and its empty ones dropped: what curl, or a host on the way that
# normalizes paths, may make of it.
resolved() {
  local part
  local -a parts=() kept=()
  IFS=/ read -r -a parts <<<"$1"
  for part in ${parts[@]+"${parts[@]}"}; do
    case "$part" in
      '' | .) ;;
      ..) [[ ${#kept[@]} -eq 0 ]] || kept=("${kept[@]:0:${#kept[@]}-1}") ;;
      *) kept+=("$part") ;;
    esac
  done
  local IFS=/
  printf '/%s' "${kept[*]-}"
}
# True when the path has a . or .. segment, or an empty one but for a trailing slash.
has_odd_segment() {
  local rest="${1#/}" segment
  while [[ "$rest" == */* ]]; do
    segment="${rest%%/*}" rest="${rest#*/}"
    [[ -n "$segment" && "$segment" != . && "$segment" != .. ]] || return 0
  done
  [[ "$rest" == . || "$rest" == .. ]]
}

method="${1:-}" path="${2:-}" data="${3:-}"
[[ "$method" == GET || "$method" == POST || "$method" == DELETE ]] || usage "the method is GET, POST or DELETE"
[[ "$path" =~ $PATH_PATTERN ]] || usage "the path starts with / and is percent-encoded (no spaces, quotes or #)"
# A key goes in the Authorization header only: not in the path, nor its query, which the host logs.
# Nor written with percent-encoding, which the host decodes: the check reads a decoded copy, the path goes as it is.
decoded="${path%%\%*}"
rest="${path:${#decoded}}"
while [[ -n "$rest" ]]; do # starts with %
  if [[ "$rest" =~ ^%([0-9A-Fa-f][0-9A-Fa-f]) ]]; then
    printf -v character '%b' "\\x${BASH_REMATCH[1]}"
    decoded+="$character" rest="${rest:3}"
  else
    decoded+='%' rest="${rest:1}"
  fi
  plain="${rest%%\%*}"
  decoded+="$plain" rest="${rest:${#plain}}"
done
[[ ! "$decoded" =~ $SECRET_SHAPE ]] || usage "the path holds a key or a device code"
# A control character in the path, before its query: no endpoint has one, and the service answers 404 to it. Read
# on the path as written (PATH_PATTERN lets no control character in unencoded): a bash variable cannot hold the %00
# that decoding it would give.
[[ ! "${path%%\?*}" =~ $CONTROL_PATTERN ]] || usage "the path holds a control character (%00 to %1F, or %7F): no endpoint has one"
# The checks read the path as a host does: before its query, once decoded. A pairing call is refused however it is
# written; then any path with a . or .. or empty segment, so that curl, which drops those, sends what was checked.
[[ ! "$(resolved "${decoded%%\?*}")" =~ $PAIRING_PATTERN ]] ||
  usage "the path is a pairing call: pair with the CLI's auth login (SKILL.md), which keeps the key out of the output"
if has_odd_segment "${path%%\?*}" || has_odd_segment "${decoded%%\?*}"; then
  usage "the path has a . or .. or an empty segment (or one written with %): write the path it stands for"
fi
host_env='' addresses='' label=''
for ((i = 0; i < ${#ALLOWED_HOSTS[@]}; i += 2)); do
  label="internal testing"
  [[ "${ALLOWED_HOSTS[i]}" != prd ]] || label="production"
  addresses+=" https://${ALLOWED_HOSTS[i + 1]} (${label})"
  [[ "${NEWSRADAR_API_URL:-}" != "https://${ALLOWED_HOSTS[i + 1]}" ]] || host_env="${ALLOWED_HOSTS[i]}"
done
[[ -n "$host_env" ]] ||
  usage "NEWSRADAR_API_URL is not an address of the NewsRadar API: it must be exactly one of these, without a path or a trailing slash:${addresses}"
[[ "$method" == POST || -z "$data" ]] || usage "only POST takes a body"
# The key goes in the Authorization header only, never in a body (where the API and its logs would read it).
[[ ! "$data" =~ $SECRET_SHAPE ]] || usage "the body holds a key or a device code"
# A body file is read by the script, which gives curl a copy: curl reads the key's config from its own stdin and never
# opens a path the caller named. The file is not -, nothing under /dev or /proc (/proc/self/environ holds the key), and
# no link, which may point there.
if [[ "$data" == @* ]]; then
  file="${data#@}"
  dir="$(cd -P -- "$(dirname -- "$file")" 2>/dev/null && pwd -P)" || dir=/dev
  [[ "$file" != - && ! -L "$file" && -f "$file" && -r "$file" && ! "$dir/" =~ $SYSTEM_DIR_PATTERN ]] ||
    usage "the body file is a regular file you can read, not a link, not - and not a file under /dev or /proc: ${file}"
fi
[[ -z "${NEWSRADAR_AGENT_RUN_ID:-}" || "$NEWSRADAR_AGENT_RUN_ID" =~ $RUN_ID_PATTERN ]] ||
  usage "NEWSRADAR_AGENT_RUN_ID is 1 to 64 letters, digits and . _ : - (nothing else: it is sent as a header)"
# The API's request log keeps the run id.
[[ ! "${NEWSRADAR_AGENT_RUN_ID:-}" =~ $SECRET_SHAPE ]] || usage "NEWSRADAR_AGENT_RUN_ID holds a key or a device code"

curl_env=(PATH="$PATH")
for name in "${CURL_VARIABLES[@]}"; do
  [[ -z "${!name:-}" ]] || curl_env+=("${name}=${!name}")
done
CURL=(env -i "${curl_env[@]}" curl)

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
if [[ "$data" == @* ]]; then
  head -c "$((MAX_BYTES + 1))" <"$file" >"$tmp/body"
  [[ "$(wc -c <"$tmp/body")" -le "$MAX_BYTES" ]] || usage "the body file is over $((MAX_BYTES / 1048576)) MiB: ${file}"
  # What was read is what goes, whatever the file was when the checks above looked at it (a link put there since, to
  # /proc/self/environ, would hold the key). grep failing to read it refuses it too.
  found=0
  grep -qE -- "$SECRET_SHAPE" "$tmp/body" || found=$?
  [[ "$found" -eq 1 ]] || usage "the body file holds a key or a device code, or could not be read: ${file}"
  data="@$tmp/body"
fi
: >"$tmp/answer" # printed only when curl got all of it: an answer cut off at MAX_BYTES is not
# No -L: a redirect is never followed, so the key's header goes to the checked host only (SKILL.md's rewrite rules
# say the script keeps this; -q and env -i keep a config that sets it out).
args=(-q --silent --show-error --max-time "$MAX_SECONDS" --max-filesize "$MAX_BYTES" -X "$method" -o "$tmp/answer"
  -w '%{stderr}HTTP %{http_code}\n'
  -H "X-Client: newsradar-skill/${SKILL_VERSION}")
[[ -z "${NEWSRADAR_AGENT_RUN_ID:-}" ]] || args+=(-H "X-Agent-Run-Id: ${NEWSRADAR_AGENT_RUN_ID}")
body=() # after -K - on the command line: curl has read stdin to its end before it reads a body
[[ -z "$data" ]] || body=(-H 'Content-Type: application/json' --data-binary "$data")

if [[ "$path" =~ $PUBLIC_PATTERN ]]; then
  "${CURL[@]}" "${args[@]}" ${body[@]+"${body[@]}"} "${NEWSRADAR_API_URL}${path}" 2>"$tmp/status" ||
    { cat "$tmp/status" >&2; exit 1; }
else
  [[ "$key" =~ $KEY_PATTERN || "$key" =~ $STAND_IN_PATTERN ]] ||
    usage "NEWSRADAR_API_KEY is not set or is not a NewsRadar key (/llms.txt says how to get one; never paste it into a chat)"
  [[ ! "$key" =~ $KEY_PATTERN || "$key" == "nra_${host_env}_"* || "$key" == "nrp_${host_env}_"* ]] ||
    usage "NEWSRADAR_API_KEY is a key of another environment: ${NEWSRADAR_API_URL} takes only keys that start with nra_${host_env}_ or nrp_${host_env}_"
  printf 'header = "Authorization: Bearer %s"\n' "$key" |
    "${CURL[@]}" "${args[@]}" -K - ${body[@]+"${body[@]}"} "${NEWSRADAR_API_URL}${path}" 2>"$tmp/status" ||
    { cat "$tmp/status" >&2; exit 1; }
fi
# curl before 8.4.0 does not stop an answer of unknown size at --max-filesize: neither is one over it printed.
[[ "$(wc -c <"$tmp/answer")" -le "$MAX_BYTES" ]] ||
  { echo "nra.sh: the answer is over $((MAX_BYTES / 1048576)) MiB" >&2; exit 1; }
cat "$tmp/answer"
cat "$tmp/status" >&2
[[ "$(tail -1 "$tmp/status")" =~ ^HTTP\ 2[0-9][0-9]$ ]] || exit 22
