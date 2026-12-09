#!/usr/bin/env bash
# One request to the TVBS Trends v2 API, with the key taken from the environment. For a RoomCord agent whose owner
# set the key in managed egress (SKILL.md, key=set). RoomCord intercepts that agent's traffic to a host with an egress
# key and re-signs the host's certificate with the platform's own certificate authority. The
# system's trust store trusts that authority, so curl connects; the CLI trusts only Node's bundled authorities, so it
# cannot. Hosts without an egress key keep their own certificate: every other agent uses the CLI.
#
#   TVBS_TRENDS_API_URL=https://trends.tvbs.ai bash scripts/trends.sh latest geo=TW window_hours=4
#   TVBS_TRENDS_API_URL=https://trends.tvbs.ai bash scripts/trends.sh timeline keyword=颱風 window_hours=24
#   TVBS_TRENDS_API_URL=https://trends.tvbs.ai bash scripts/trends.sh topic topic=娛樂 only_uncovered=true
#
# <command> is one of the CLI's nine data commands, sent as GET to the same v2 endpoint the CLI uses (endpoint below,
# copied from the CLI's src/api.js). Each name=value is one query parameter: the CLI option without its leading --,
# with - written as _. curl percent-encodes the value, so Chinese goes as it is.
#
# TVBS_TRENDS_API_URL  https://<host> of the API, no path: one of ALLOWED_HOSTS. The key goes nowhere else.
# TVBS_TRENDS_API_KEY  the key (a team key or a personal ttk_ token), or on RoomCord the placeholder its egress puts
#                      there: the key's prefix and length, other characters (measured by News Radar, 2026-12-02).
#                      The proxy swaps it for the key in "Authorization: Bearer" on the credential's hosts. It
#                      reaches curl on stdin (-K -) as that header: never on a command line, never printed.
#
# stdout: the response body, whatever the status; nothing when curl failed. stderr: one line, "HTTP <status>".
# Exit status: 0 for 2xx; 22 for any other HTTP status; 2 for wrong usage or a missing variable (nothing was sent);
# 1 when curl itself failed (no connection, a TLS error, an answer over MAX_BYTES).
set -euo pipefail
set +x          # a trace would print the key
export LC_ALL=C # the patterns below are ASCII ranges, whatever the caller's locale
# Commands are looked for in the absolute directories of PATH only. A relative entry, or an empty one, is the
# directory the script runs in: a file there named env or curl would be run instead, and read the key on its stdin.
absolute='' rest="${PATH:-}:"
while [[ -n "$rest" ]]; do
  [[ "${rest%%:*}" != /* ]] || absolute+="${absolute:+:}${rest%%:*}"
  rest="${rest#*:}"
done
export PATH="${absolute:-/usr/bin:/bin}"
# The key is the script's own from here on: no command it runs has it in its environment.
key="${TVBS_TRENDS_API_KEY:-}"
unset TVBS_TRENDS_API_KEY

MAX_SECONDS=110   # the analysis commands are slow; Cloudflare in front of the API gives up after 100 s
MAX_BYTES=8388608 # 8 MiB, far above any answer
USER_AGENT="trends-query-skill/scripts-trends.sh"
# Every host the key may be sent to, written out in full. A suffix pattern is not enough: a shared hosting domain is
# open to anybody's service. A new host is a new release of this script; no variable or argument adds one.
ALLOWED_HOSTS=(trends.tvbs.ai trends.tvbs.dev)
# A personal token, anywhere in a text: it belongs in the Authorization header only, never in the query the host logs.
TOKEN_SHAPE='ttk_[A-Za-z0-9_-]{20}'
PARAM_PATTERN='^[a-z][a-z_]{0,31}=' # name=value; never name@file, which makes curl read a file
# curl gets PATH and these, and nothing else of the environment: not the key, nor anything that makes it trust another
# certificate, read a configuration or write down the session's keys. Only the system's trust store decides who the
# key is sent to; on RoomCord it trusts the egress authority (curl under env -i connected, measured by News Radar).
# RoomCord intercepts without proxy variables; a proxy elsewhere is kept: TLS keeps the key from it.
CURL_VARIABLES=(HTTPS_PROXY https_proxy ALL_PROXY all_proxy NO_PROXY no_proxy)

usage() {
  echo "usage: trends.sh <command> [name=value ...]   (needs TVBS_TRENDS_API_URL and TVBS_TRENDS_API_KEY)" >&2
  echo "error: $*" >&2
  exit 2
}

# The CLI's command and the v2 endpoint it calls (clients/npm/src/api.js, COMMANDS). Only these paths are sent.
endpoint() {
  case "$1" in
    trending) echo /api/v2/trends/live/trending ;;
    interest) echo /api/v2/trends/live/interest ;;
    momentum) echo /api/v2/trends/live/momentum ;;
    latest) echo /api/v2/trends/snapshots/latest ;;
    snapshot) echo /api/v2/trends/snapshots ;;
    timeline) echo /api/v2/trends/snapshots/timeline ;;
    opportunities) echo /api/v2/trends/opportunities ;;
    topic) echo /api/v2/trends/topic ;;
    digest) echo /api/v2/trends/digest ;;
    *) return 1 ;;
  esac
}

command="${1:-}"
path="$(endpoint "$command")" ||
  usage "the command is one of trending, interest, momentum, latest, snapshot, timeline, opportunities, topic, digest"
shift
allowed=0
for host in "${ALLOWED_HOSTS[@]}"; do
  [[ "${TVBS_TRENDS_API_URL:-}" != "https://${host}" ]] || allowed=1
done
[[ "$allowed" -eq 1 ]] ||
  usage "TVBS_TRENDS_API_URL must be exactly https://trends.tvbs.ai (production) or https://trends.tvbs.dev (testing), without a path or a trailing slash"
# The key goes into curl's config as one quoted line: a quote, a backslash, a space or a line break would end it early.
# Nothing else is checked: a placeholder cannot be told from a key by its shape, and either may be sent.
[[ -n "$key" ]] ||
  usage "TVBS_TRENDS_API_KEY is not set: this script is for an agent whose owner set the key in RoomCord's managed egress"
[[ "$key" =~ ^[[:graph:]]+$ && "$key" != *[\"\\]* && ${#key} -le 1024 ]] ||
  usage "TVBS_TRENDS_API_KEY holds a quote, a backslash, a space or a control character: it is not a key"

# A refusal names the parameter by its position, never by its text: the text may be the key.
encoded=() position=1
for param in "$@"; do
  position=$((position + 1))
  [[ "$param" != *"$key"* && ! "$param" =~ $TOKEN_SHAPE ]] || usage "argument ${position} holds a key"
  [[ "$param" =~ $PARAM_PATTERN ]] ||
    usage "argument ${position} is not name=value with the name in lowercase letters and _ (for example window_hours=24)"
  [[ ! "$param" =~ [[:cntrl:]] ]] || usage "argument ${position} holds a control character"
  encoded+=(--data-urlencode "$param")
done

curl_env=(PATH="$PATH")
for name in "${CURL_VARIABLES[@]}"; do
  [[ -z "${!name:-}" ]] || curl_env+=("${name}=${!name}")
done

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
: >"$tmp/answer" # printed only when curl got all of it
# No -L: a redirect is never followed, so the key's header goes to the checked host only (-q keeps a .curlrc that
# sets it out). -G puts the --data-urlencode parameters in the query of a GET.
printf 'header = "Authorization: Bearer %s"\n' "$key" |
  env -i "${curl_env[@]}" curl -q --silent --show-error --max-time "$MAX_SECONDS" --max-filesize "$MAX_BYTES" \
    -K - -G -o "$tmp/answer" -w '%{stderr}HTTP %{http_code}\n' -A "$USER_AGENT" \
    ${encoded[@]+"${encoded[@]}"} "${TVBS_TRENDS_API_URL}${path}" 2>"$tmp/status" ||
  { cat "$tmp/status" >&2; exit 1; }
# curl before 8.4.0 does not stop an answer of unknown size at --max-filesize: neither is one over it printed.
[[ "$(wc -c <"$tmp/answer")" -le "$MAX_BYTES" ]] ||
  { echo "trends.sh: the answer is over $((MAX_BYTES / 1048576)) MiB" >&2; exit 1; }
cat "$tmp/answer"
cat "$tmp/status" >&2
[[ "$(tail -1 "$tmp/status")" =~ ^HTTP\ 2[0-9][0-9]$ ]] || exit 22
