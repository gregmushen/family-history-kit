# FamilySearch CLI

**Export your entire FamilySearch tree into a local database you can actually query — no developer key, no password, and it survives being interrupted.**

FamilySearch has no built-in GEDCOM export, and the tools that fill that gap either want your password or a developer key the program does not grant to individuals. This CLI authenticates by importing the session cookie already sitting in your Chrome, then walks your ancestry to its furthest edge with `tree export --deep`, checkpointing as it goes. Because everything lands in SQLite rather than a one-shot dump, you also get `frontier` for your brick walls, `evidence` for where the tree stops being trustworthy, and `diff` for what other people changed in the shared tree since last time.

Learn more at [FamilySearch](https://www.familysearch.org).

Created by [@gregmushen](https://github.com/gregmushen) (Greg Mushen).

## Install

The recommended path installs both the `familysearch-pp-cli` binary and the `pp-familysearch` agent skill (Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, and other agents supported by the upstream [`skills`](https://github.com/vercel-labs/skills) CLI) in one shot:

```bash
npx -y @mvanhorn/printing-press-library install familysearch
```

For CLI only (no skill):

```bash
npx -y @mvanhorn/printing-press-library install familysearch --cli-only
```

For skill only — installs the skill into the same agents as the default command above, but skips the CLI binary (use this to update or reinstall just the skill):

```bash
npx -y @mvanhorn/printing-press-library install familysearch --skill-only
```

To constrain the skill install to one or more specific agents (repeatable — agent names match the [`skills`](https://github.com/vercel-labs/skills) CLI):

```bash
npx -y @mvanhorn/printing-press-library install familysearch --agent claude-code
npx -y @mvanhorn/printing-press-library install familysearch --agent claude-code --agent codex
```

### Without Node

The generated install path is category-agnostic until this CLI is published. If `npx` is not available before publish, install Node or use the category-specific Go fallback from the public-library entry after publish.

### Pre-built binary

Download a pre-built binary for your platform from the [latest release](https://github.com/mvanhorn/printing-press-library/releases/tag/familysearch-current). On macOS, clear the Gatekeeper quarantine: `xattr -d com.apple.quarantine <binary>`. On Unix, mark it executable: `chmod +x <binary>`.

<!-- pp-hermes-install-anchor -->
## Install for Hermes

Install the CLI binary first. The installer writes binaries to a per-user managed bin directory by default: `$HOME/.local/bin` on macOS/Linux and `%LOCALAPPDATA%\Programs\PrintingPress\bin` on Windows.

```bash
npx -y @mvanhorn/printing-press-library install familysearch --cli-only
```

Then install the focused Hermes skill.

From the Hermes CLI:

```bash
hermes skills install mvanhorn/printing-press-library/cli-skills/pp-familysearch --force
```

Inside a Hermes chat session:

```bash
/skills install mvanhorn/printing-press-library/cli-skills/pp-familysearch --force
```

Restart the Hermes session or gateway if the newly installed skill is not visible immediately.

## Install for OpenClaw
Install both the CLI binary and the focused OpenClaw skill. The installer defaults binaries to a per-user bin directory (`$HOME/.local/bin` on macOS/Linux, `%LOCALAPPDATA%\Programs\PrintingPress\bin` on Windows):

```bash
npx -y @mvanhorn/printing-press-library install familysearch --agent openclaw
```

Restart the OpenClaw session or gateway if the newly installed skill is not visible immediately.

## Use with Claude Desktop

This CLI ships an [MCPB](https://github.com/modelcontextprotocol/mcpb) bundle — Claude Desktop's standard format for one-click MCP extension installs (no JSON config required).

To install:

1. Download the `.mcpb` for your platform from the [latest release](https://github.com/mvanhorn/printing-press-library/releases/tag/familysearch-current).
2. Double-click the `.mcpb` file. Claude Desktop opens and walks you through the install.
3. Fill in `FAMILYSEARCH_TOKEN` when Claude Desktop prompts you.

Requires Claude Desktop 1.0.0 or later. Pre-built bundles ship for macOS Apple Silicon (`darwin-arm64`) and Windows (`amd64`, `arm64`); for other platforms, use the manual config below.

<details>
<summary>Manual JSON config (advanced)</summary>

If you can't use the MCPB bundle (older Claude Desktop, unsupported platform), install the MCP binary and configure it manually.


Install the MCP binary from this CLI's published public-library entry or pre-built release.

Add to your Claude Desktop config (`~/Library/Application Support/Claude/claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "familysearch": {
      "command": "familysearch-pp-mcp",
      "env": {
        "FAMILYSEARCH_TOKEN": "<your-key>"
      }
    }
  }
}
```

</details>

## Authentication

FamilySearch does not issue production API keys to individuals, so this CLI does not use the developer API. It authenticates with the same bearer token the FamilySearch web app uses. Grab it from Chrome DevTools (Network tab, any /platform/ or /service/tree/ request, Request Headers, `Authorization: Bearer ...`) and export it as `FAMILYSEARCH_TOKEN`. Note the token is an opaque `p0-` string, not a JWT. Tokens are short-lived; long walks checkpoint their progress, so when a run stops with a 401 just refresh the token and re-run the same command to resume.

## Quick Start

```bash
# First export your bearer token: FAMILYSEARCH_TOKEN='p0-...' (Chrome DevTools > Network > any /platform/ request > Authorization header). Then doctor confirms it works.
familysearch-pp-cli doctor

# Resolve your own person ID - the anchor every tree walk starts from.
familysearch-pp-cli users current

# Walk your full ancestry into the local store. Safe to interrupt and re-run.
familysearch-pp-cli tree export --deep

# See how far the walk got and how much frontier remains.
familysearch-pp-cli tree status

# Get the list of brick walls to research next.
familysearch-pp-cli frontier

```

## Unique Features

These capabilities aren't available in any other tool for this API.

### Local state that compounds
- **`tree export`** — Walk your entire ancestral tree from yourself to its furthest edge, checkpointing as it goes so an interrupted run picks up where it stopped.

  _Reach for this when the user wants their whole tree, not a fixed number of generations. It is the only command here that can run for thousands of requests and survive being interrupted._

  ```bash
  familysearch-pp-cli tree export --deep --agent
  ```
- **`diff`** — Compare the current tree against a previous snapshot and report which ancestors other users changed.

  _Use it when the user wants to know what changed in their tree since they last looked, or suspects someone edited a shared ancestor._

  ```bash
  familysearch-pp-cli diff --since last --agent
  ```
- **`sql`** — Run read-only SQL against every person, couple, and relationship the walk has stored.

  _Use it for compound questions the API cannot express: surname distributions, lifespan patterns, cross-generation comparisons._

  ```bash
  familysearch-pp-cli sql "SELECT name, lifespan, source_count FROM fs_persons WHERE source_count = 0 ORDER BY generation DESC LIMIT 20" --agent
  ```
- **`search`** — Full-text search over every person ever synced, with no network call and no active session.

  _Fastest way to resolve a name to a person ID before calling any live command._

  ```bash
  familysearch-pp-cli search "Margaret" --agent --select pid,name,lifespan
  ```

### Research worklists
- **`frontier`** — List every place the tree stops and why: no parents recorded, skeleton stub record, living-person privacy, or a fetch error.

  _This is the genealogist's actual work queue. Use it when the user asks what to research next or where their tree is stuck._

  ```bash
  familysearch-pp-cli frontier --agent --select pid,name,generation,reason
  ```
- **`hints`** — List every synced ancestor that has FamilySearch record hints waiting, closest generations first.

  _Use it when the user wants a prioritised research worklist. It reports which ancestors have hints pending, not the hint text itself._

  ```bash
  familysearch-pp-cli hints --close --agent
  ```

### Honest about the data
- **`evidence`** — Report record completeness by generation and flag the depth where the tree stops being well documented.

  _Answers 'how far back is my tree actually trustworthy?' Use it before the user acts on a deep lineage claim._

  ```bash
  familysearch-pp-cli evidence --agent
  ```
- **`collapse`** — Find ancestors reachable through more than one distinct line and show each path.

  _Surfaces cousin marriages and shared ancestry within the user's own tree. Use it for questions about how lines interconnect._

  ```bash
  familysearch-pp-cli collapse --agent
  ```

## Recipes

### Full tree export from scratch

```bash
familysearch-pp-cli tree export --deep
```

With FAMILYSEARCH_TOKEN exported, walks the entire ancestry into SQLite at 8 generations per request; interrupt and re-run freely, since progress is checkpointed.

### Narrow a huge pedigree response for an agent

```bash
familysearch-pp-cli pedigree ABCD-123_ABCD-456 --num-generations 3 --agent --select ancestors.parent1.id,ancestors.parent1.name,ancestors.parent1.lifespan,ancestors.parent1.sourceCount
```

A single pedigree call returns 50-85 KB of deeply nested JSON; dotted --select paths pull just the identity and evidence fields so an agent does not burn context on the full payload.

### Find the least-supported ancestors

```bash
familysearch-pp-cli sql "SELECT pid, name, generation, source_count FROM fs_persons WHERE source_count = 0 AND skeleton = 0 ORDER BY generation LIMIT 25" --agent
```

Lists real (non-stub) ancestors with no attached sources — the highest-value research targets.

### See what changed in the shared tree

```bash
familysearch-pp-cli tree export --deep && familysearch-pp-cli diff --since last --agent
```

Re-walks the tree and reports which ancestors other FamilySearch users modified since the previous snapshot.

### Export to GEDCOM for another program

```bash
familysearch-pp-cli tree gedcom --output family.ged
```

Writes GEDCOM from the local store, so it needs no refetch and can be re-run after any sync.

## Usage

Run `familysearch-pp-cli --help` for the full command reference and flag list.

## Paths & environment variables

This CLI separates local files into four path kinds:

| Kind | Contents |
|------|----------|
| `config` | User-editable settings such as `config.toml` and saved profiles |
| `data` | Durable local data: `credentials.toml`, `data.db`, cookies, browser-session proof files, and other auth sidecars |
| `state` | Runtime state such as persisted queries, jobs, and `teach.log` |
| `cache` | Regenerable HTTP/cache files |

Each kind resolves independently. The ladder is:

1. Per-kind env var: `FAMILYSEARCH_CONFIG_DIR`, `FAMILYSEARCH_DATA_DIR`, `FAMILYSEARCH_STATE_DIR`, or `FAMILYSEARCH_CACHE_DIR`
2. `--home <dir>` for this invocation
3. `FAMILYSEARCH_HOME` for a flat relocated root
4. XDG env vars: `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME`
5. Platform defaults matching existing installs

For containers and agent sandboxes, prefer a single relocated root:

```bash
export FAMILYSEARCH_HOME=/srv/familysearch
familysearch-pp-cli doctor
```

Under `FAMILYSEARCH_HOME=/srv/familysearch`, the four dirs resolve to `/srv/familysearch/config`, `/srv/familysearch/data`, `/srv/familysearch/state`, and `/srv/familysearch/cache`.

MCP servers do not receive CLI flags from the host. Put relocation in the host `env` block:

```json
{
  "mcpServers": {
    "familysearch": {
      "command": "familysearch-pp-mcp",
      "env": {
        "FAMILYSEARCH_HOME": "/srv/familysearch"
      }
    }
  }
}
```

Precedence matters in fleets: an ambient per-kind variable such as `FAMILYSEARCH_DATA_DIR` overrides an explicit `--home` for that kind. Use `FAMILYSEARCH_HOME` or the per-kind variables for durable fleet relocation; treat `--home` as the weaker per-invocation lever.

Relocation is one-way. Unsetting `FAMILYSEARCH_HOME` does not move files back to platform defaults, and `doctor` cannot find credentials left under a former root. Move the files manually before unsetting relocation variables.

Existing installs keep working because the platform-default rung matches the legacy layout. On the first auth write, stored secrets leave `config.toml` and are consolidated into `credentials.toml` under the data directory. Run `familysearch-pp-cli doctor --fail-on warn` to check path and credential-location warnings in automation.

## Commands

### pedigree

Ancestral pedigree traversal — the basis for full-tree export

- **`familysearch-pp-cli pedigree <coupleId>`** - Read one pedigree slice anchored at a couple. Returns generation-indexed ancestors plus children; each node carries parent1ParentIds/parent2ParentIds pointing at the next generation up, which is what makes a deep recursive walk possible.

### person

Individual person records in the shared tree

- **`familysearch-pp-cli person details`** - Read a full person record: vitals, parents, spouses, conclusions, and evidence counts
- **`familysearch-pp-cli person quality`** - Read data-quality scores (completeness, consistency, verifiability) for a person
- **`familysearch-pp-cli person watch`** - Read whether the signed-in user is watching/following a person

### session

Session and tree-session state

- **`familysearch-pp-cli session current`** - Read the current session: session id, developer key, and assurance level
- **`familysearch-pp-cli session tree`** - Read the current tree session for the signed-in user

### users

Authenticated account identity

- **`familysearch-pp-cli users`** - Read the authenticated user, including the personId that anchors their tree


### Self-learning loop

This CLI caches per-question discovery so repeat queries skip the walk and structurally similar queries get answered via entity substitution. The loop also self-captures: every invocation is journaled locally, and failed-flag corrections plus fresh teaches surface as candidates on the next `recall` for confirm/reject judgment. Agents call `recall` before discovery and fire `teach &` after answering. See the `## Automatic learning` section in `SKILL.md` for the full protocol.

- **`familysearch-pp-cli recall <query>`** - Look up cached resources for a query before running discovery
- **`familysearch-pp-cli teach`** - Record a query -> resource mapping (silent on success, safe to background with `&`)
- **`familysearch-pp-cli learnings list`** - Inspect taught rows
- **`familysearch-pp-cli learnings forget <query>`** - Undo a teach
- **`familysearch-pp-cli learnings candidates`** - List auto-captured candidates awaiting confirm/reject
- **`familysearch-pp-cli learnings stats`** - Local loop metrics: recall hit rate, teach-to-reuse, playbook resolution, candidate counts
- **`familysearch-pp-cli teach-pattern`** - Install a query/resource template up front
- **`familysearch-pp-cli teach-lookup`** - Add an entity mapping (e.g. country code, team alias) for pattern substitution

Pass `--no-learn` or set `FAMILYSEARCH_NO_LEARN=true` to disable the loop for deterministic flows.

The local store's schema version stamp is one-way: once this version of `familysearch-pp-cli` opens the database, older binaries refuse it with a version error — upgrade the binary rather than downgrading.

## Output Formats

```bash
# Human-readable table (default in terminal, JSON when piped)
familysearch-pp-cli pedigree mock-value

# JSON for scripting and agents
familysearch-pp-cli pedigree mock-value --json

# Filter to specific fields
familysearch-pp-cli pedigree mock-value --json --select id,name,status

# Dry run — show the request without sending
familysearch-pp-cli pedigree mock-value --dry-run

# Agent mode — JSON + compact + no prompts in one flag
familysearch-pp-cli pedigree mock-value --agent
```

## Agent Usage

This CLI is designed for AI agent consumption:

- **Non-interactive** - never prompts, every input is a flag
- **Pipeable** - `--json` output to stdout, errors to stderr
- **Filterable** - `--select id,name` returns only fields you need
- **Previewable** - `--dry-run` shows the request without sending
- **Read-only by default** - this CLI does not create, update, delete, publish, send, or mutate remote resources
- **Offline-friendly** - sync/search commands can use the local SQLite store when available
- **Agent-safe by default** - no colors or formatting unless `--human-friendly` is set

Exit codes: `0` success, `2` usage error, `3` not found, `4` auth error, `5` API error, `7` rate limited, `10` config error.

## Health Check

```bash
familysearch-pp-cli doctor
```

Verifies configuration, credentials, and connectivity to the API.

## Configuration

Run `familysearch-pp-cli doctor` to see the resolved config, data, state, and cache directories. The platform-default config path is `~/.config/familysearch-pp-cli/config.toml`; `--home`, `FAMILYSEARCH_HOME`, and per-kind env vars can relocate it.

Static request headers can be configured under `headers`; per-command header overrides take precedence.

Environment variables:

| Name | Kind | Required | Description |
| --- | --- | --- | --- |
| `FAMILYSEARCH_TOKEN` | per_call | Yes | Set to your API credential. |

### agentcookie (optional)

If you use agentcookie to sync secrets across machines, this CLI auto-adopts agentcookie-managed credentials with no extra setup. When the daemon writes to this CLI's config, `familysearch-pp-cli doctor` reports `agentcookie: detected` and `auth-status` labels the source as `agentcookie`. Skip this section if you don't use agentcookie - the CLI works the same as any other.

## Troubleshooting
**Authentication errors (exit code 4)**
- Run `familysearch-pp-cli doctor` to check credentials
- Verify the environment variable is set: `echo $FAMILYSEARCH_TOKEN`
**Not found errors (exit code 3)**
- Check the resource ID is correct
- Run the `list` command to see available items

### API-specific
- **HTTP 401 with 'No access token is available'** — The bearer token expired. Grab a fresh Authorization header from Chrome DevTools and re-export FAMILYSEARCH_TOKEN.
- **'API returned HTML instead of JSON'** — A stale error response was cached. Re-run with --no-cache, or clear ~/.cache/familysearch-pp-cli.
- **HTTP 403 with an HTML challenge page** — The request reached Imperva without a browser User-Agent. Do not override the User-Agent header in config.toml.
- **A deep export stops partway through** — Re-run `familysearch-pp-cli tree export --deep`. Traversal state is checkpointed, so it resumes from the frontier.
- **auth set-token rejects the token as 'not JWT-shaped'** — FamilySearch issues opaque p0- tokens rather than JWTs. Use `export FAMILYSEARCH_TOKEN=...` instead.
- **Source counts all read zero** — Expected. The pedigree endpoint never populates sourceCount; use `person details <PID>` for a specific individual.

## Sources & Inspiration

This CLI was built by studying these projects and resources:

- [**getmyancestors**](https://github.com/Linekio/getmyancestors) — Python
- [**familysearch-mcp**](https://github.com/smithery-ai/familysearch-mcp) — JavaScript
- [**pyGenealogical-Tools**](https://github.com/Thimxx/pyGenealogical-Tools) — Python
- [**gedcom-lite**](https://github.com/vaelen/gedcom-lite) — Go
- [**genealogit**](https://github.com/olets/genealogit) — Shell
- [**ancestry-mcp**](https://github.com/reeeeemo/ancestry-mcp) — Python

Generated by [CLI Printing Press](https://github.com/mvanhorn/cli-printing-press)
