# Changelog

## [0.4.1] - 2026-12-09

- Pin the CLI to `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 <command>)`. It no longer refuses to run when
  `NODE_EXTRA_CA_CERTS` is set: it trusts only the certificate authorities Node ships with, so a certificate
  re-signed on the way is refused (exit 1, with a sentence that says the CLI ignored the variable). On a Node too old
  to do that (before 22.19, or 24.5 on Node 24) it still exits 2; tell the person, do not use the script.
- Run one check first that prints only whether `NEWSRADAR_API_URL`, `NEWSRADAR_API_KEY` and `NODE_EXTRA_CA_CERTS`
  are set (`url=`, `key=`, `ca=`). It never prints the key, and prints the URL only when it is one the CLI takes.
- Send an environment where both the key and `NODE_EXTRA_CA_CERTS` are set (a RoomCord room agent with managed
  egress) to `scripts/nra.sh` before the CLI runs, the same environments 0.4.0 sent there after the CLI's exit 2.
- An agent that answers many people (a RoomCord room agent) never pairs: the key would be the person's who approved
  it, used for everyone. Such an agent also leaves choosing the environment to whoever runs it.
- After choosing the environment, prefix each line with `export NEWSRADAR_API_URL=<the chosen URL>;`, staging too.
- Count with `q` and with `filters.keywords` over the same time range, and say which count is which and the range.
  There is no search for articles whose title or summary alone has a word: do not page through results to count.

## [0.4.0] - 2026-12-08

- Use production at `https://newsradar-api.tvbs.ai`; staging at `https://newsradar-api.tvbs.dev` is for internal testing.
- Pin the CLI to `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 <command>)`, which supports production pairing and requests.
- Allow both exact origins in `scripts/nra.sh`. Real keys stay within their own environment; managed egress stand-ins
  may reach either allowed host.
- Say what `meta.total` of a keyword search counts: the query in the title, the AI summary or the content,
  passing mentions included, with Chinese words possibly matched character by character. For articles about the
  topic, count again with `filters.keywords` and give both numbers; never page through the results to recount.

## [0.3.2] - 2026-12-03
### Fixed
- `scripts/nra.sh` takes the stand-in RoomCord's managed egress puts in `NEWSRADAR_API_KEY`. In 0.3.1 the script
  refused it, because the stand-in has a key's shape with random letters and digits in place of the environment
  (`stg`), so a RoomCord room agent could not use the skill at all. A value of that shape whose environment is not
  `dev`, `stg` or `prd` is never a key: the script sends it only to the hosts it allows, and the egress proxy swaps
  it for the key. A real key still goes only to a host of its own environment. A stand-in in a path, a body or
  `NEWSRADAR_AGENT_RUN_ID` is refused like a key. The CLI, `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 <command>)`,
  still exits 2 there because of `NODE_EXTRA_CA_CERTS`, so a room agent uses the script as 0.3.1 says.

## [0.3.1] - 2026-12-03
### Changed
- A third case for `scripts/nra.sh`: `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 <command>)` exits 2 for every
  command where `NODE_EXTRA_CA_CERTS` is set, as in RoomCord room agents, whose egress proxy is trusted through it.
  The case applies only when `NEWSRADAR_API_KEY` is set, because there the key comes from whoever runs the
  environment. The script hands curl none of that variable or the other certificate variables, so only the system's
  trust store decides who the key goes to; the agent runs the script itself, never a rewrite that could honour those
  variables, and leaves them as they are. When the script refuses the key or the API answers 401, the agent does not
  pair and tells the person that whoever runs the environment fixes the key. Without `NEWSRADAR_API_KEY` the agent
  passes on the CLI's message as in 0.3.0, and a shared agent adds that nobody should pair there.
  `NODE_TLS_REJECT_UNAUTHORIZED=0` and certificate or TLS errors still stop the agent.

## [0.3.0] - 2026-11-24
### Changed
- A personal key now comes from pairing: the skill runs the NewsRadar CLI as
  `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 <command>)`, shows the person a link and a code to approve with their
  company account, and the key is stored by the CLI, never in the conversation. Requests go through the CLI's
  `request`. Team keys are for services and CI only. Running from `/` keeps a checkout's `.npmrc`, its
  `node_modules` and the programs in its `node_modules/.bin` (which npm puts on the PATH it builds from the working
  directory) from choosing what runs, as long as the caller's environment is clean: its `PATH`
  and its `npm_config_*` variables do not already carry the checkout. A body goes on stdin or by absolute path:
  a relative `--data @<file>` now resolves against `/`.
- `scripts/nra.sh` is the fallback for networks that need a proxy and machines that cannot have Node 22. It takes personal
  keys (`nrp_`) as well as team keys from `NEWSRADAR_API_KEY`, sends `DELETE`, and refuses the two pairing calls and
  any path with a `.`, `..` or empty segment, or with a percent-encoded control character (`%0A` and the like). A
  device code (`nrd_`) is refused wherever a key is.
- What to do when `auth status` says the key in `NEWSRADAR_API_KEY` no longer works (fix or unset it, do not pair),
  when `npx` itself fails, and when the service names another CLI version than the skill's.
- When the CLI says `could not reach … (<code>)`, the agent switches to `scripts/nra.sh` only if the code is one of
  the connection codes SKILL.md lists (failures while connecting, such as `ENOTFOUND`, `ECONNREFUSED`, `ETIMEDOUT`)
  and the network must go through a proxy; with any other code, a certificate or TLS one or one not listed, it stops
  and tells the person, as it does when `auth logout` cannot connect; when it cannot tell whether the network needs a
  proxy, it tells the person and asks. The CLI's other failures (of `auth login`, `auth logout` or `request`) are
  told to the person, not routed to the script. A personal key in `NEWSRADAR_API_KEY` that lacks a scope is replaced
  or unset by the person, not paired around, whether the CLI or the script sends it.

## [0.2.0] - 2026-11-19
### Changed
- The API has a hostname of its own, and `scripts/nra.sh` now sends requests only to it. The addresses 0.1.0 took are
  no longer accepted: set `NEWSRADAR_API_URL` to the address the error message of `scripts/nra.sh GET /llms.txt` lists.

## [0.1.0] - 2026-11-16
### Added
- Initial release
