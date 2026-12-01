# TVBS Skills

TVBS AI Team 開源的 Claude Code Agent Skills 集合，可透過 Claude Code Plugin Marketplace 安裝。

## Quick Start

在 Claude Code 中執行：

```
/plugin marketplace add TVBS-AI/tvbs-skills
```

## Available Skills

| Plugin | Skill | Description |
|--------|-------|-------------|
| [my-wiki](my-wiki/) | `my-wiki` | Personal HTML report bookmark wiki on Cloudflare Worker + R2 + KV. Auto-guides first-time setup; publish any HTML report in one step. |
| [team-wiki](team-wiki/) | `team-wiki` | Team HTML report wiki on Cloudflare Worker + R2 + KV. Multiple teams share one Worker; per-author filtering and cross-member deletion. Zero Trust protected. |
| [company-wiki](plugins/company-wiki/) | `wiki-publish` | TVBS company HTML report wiki (wiki.tvbs.ai). Connect Claude Code / Codex with one browser approval, write readable reports (laid out with the html-report skill when the content suits it), then publish, search, organize, share with named people and teams, trash and restore them, and manage teams — anything the web can do. |
| [html-report](plugins/html-report/) | `html-report` | Turn an answer, research result, comparison or incident review into one readable HTML report. The agent writes a short Markdown draft; the bundled CLI (adapted from answer-me-with-html, MIT) lays it out with diagrams, charts and light/dark themes into a single offline file. company-wiki uses it when a report suits this layout; it is not for custom JavaScript, a given design, or text that must stay verbatim. |
| [roomcord](plugins/roomcord/) | `roomcord-agent-config` | Configure and manage RoomCord (WorkCord is RoomCord for Enterprise) room agents and custom agents — instructions, skills, schedules, API credentials — with your own login via the workcord CLI. Looks up exact commands from the CLI's live help. |
| [news-radar](plugins/news-radar/) | `newsradar-query` | Query the TVBS NewsRadar news intelligence API: search Taiwan news by keyword or meaning, fetch articles by URL, find related coverage, list the most important stories by category, and check whether each news source is updating. For TVBS staff: getting a key needs a TVBS company account. |

## License

MIT
