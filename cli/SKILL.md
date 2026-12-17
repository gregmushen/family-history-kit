---
name: pp-familysearch
description: "Export your entire FamilySearch tree into a local database you can actually query — no developer key, no password, and it survives being interrupted. Trigger phrases: `export my family tree`, `how far back does my tree go`, `what are my brick walls`, `what changed in my family tree`, `find ancestors with no sources`, `use familysearch`, `run familysearch`."
author: "Greg Mushen"
license: "Apache-2.0"
argument-hint: "<command> [args] | install cli|mcp"
allowed-tools: "Read Bash"
metadata:
  openclaw:
    requires:
      bins:
        - familysearch-pp-cli
---

# FamilySearch — Printing Press CLI

## Prerequisites: Install the CLI

This skill drives the `familysearch-pp-cli` binary. **You must verify the CLI is installed before invoking any command from this skill.** If it is missing, install it first:

1. Install via the Printing Press installer. It defaults binaries to `$HOME/.local/bin` on macOS/Linux and `%LOCALAPPDATA%\Programs\PrintingPress\bin` on Windows:
   ```bash
   npx -y @mvanhorn/printing-press-library install familysearch --cli-only
   ```
2. Verify: `familysearch-pp-cli --version`
3. Ensure the reported install directory is on `$PATH` for the agent/runtime that will invoke this skill.

If the `npx` install fails before this CLI has a public-library category, install Node or use the category-specific Go fallback after publish.

If `--version` reports "command not found" after install, the runtime cannot see the binary directory on `$PATH`. Do not proceed with skill commands until verification succeeds.

FamilySearch has no built-in GEDCOM export, and the tools that fill that gap either want your password or a developer key the program does not grant to individuals. This CLI authenticates by importing the session cookie already sitting in your Chrome, then walks your ancestry to its furthest edge with `tree export --deep`, checkpointing as it goes. Because everything lands in SQLite rather than a one-shot dump, you also get `frontier` for your brick walls, `evidence` for where the tree stops being trustworthy, and `diff` for what other people changed in the shared tree since last time.

## When to Use This CLI

Use this CLI for any question about the user's own FamilySearch family tree: exporting it, measuring how deep and how well-sourced it is, finding research leads, or detecting what other people changed in the shared tree. It is strongest on questions that span the whole tree at once, which the FamilySearch website cannot answer because it only shows one person or one pedigree slice at a time. It is not a historical-record search tool — that surface is not implemented.

## When Not to Use This CLI

Do not activate this CLI for requests that require creating, updating, deleting, publishing, commenting, upvoting, inviting, ordering, sending messages, booking, purchasing, or changing remote state. This printed CLI exposes read-only commands for inspection, export, sync, and analysis.

## Unique Capabilities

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

## Command Reference

**pedigree** — Ancestral pedigree traversal — the basis for full-tree export

- `familysearch-pp-cli pedigree <coupleId>` — Read one pedigree slice anchored at a couple.

**person** — Individual person records in the shared tree

- `familysearch-pp-cli person details` — Read a full person record: vitals, parents, spouses, conclusions, and evidence counts
- `familysearch-pp-cli person quality` — Read data-quality scores (completeness, consistency, verifiability) for a person
- `familysearch-pp-cli person watch` — Read whether the signed-in user is watching/following a person

**session** — Session and tree-session state

- `familysearch-pp-cli session current` — Read the current session: session id, developer key, and assurance level
- `familysearch-pp-cli session tree` — Read the current tree session for the signed-in user

**users** — Authenticated account identity

- `familysearch-pp-cli users` — Read the authenticated user, including the personId that anchors their tree


### Finding the right command

When you know what you want to do but not which command does it, ask the CLI directly:

```bash
familysearch-pp-cli which "<capability in your own words>"
```

`which` resolves a natural-language capability query to the best matching command from this CLI's curated feature index. Exit code `0` means at least one match; exit code `2` means no confident match — fall back to `--help` or use a narrower query.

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

## Auth Setup

FamilySearch does not issue production API keys to individuals, so this CLI does not use the developer API. It authenticates with the same bearer token the FamilySearch web app uses. Grab it from Chrome DevTools (Network tab, any /platform/ or /service/tree/ request, Request Headers, `Authorization: Bearer ...`) and export it as `FAMILYSEARCH_TOKEN`. Note the token is an opaque `p0-` string, not a JWT. Tokens are short-lived; long walks checkpoint their progress, so when a run stops with a 401 just refresh the token and re-run the same command to resume.

Run `familysearch-pp-cli doctor` to verify setup.

## Agent Mode

Add `--agent` to any command. Expands to: `--json --compact --no-input --no-color --yes`.

- **Pipeable** — JSON on stdout, errors on stderr
- **Filterable** — `--select` keeps a subset of fields. Dotted paths descend into nested structures; arrays traverse element-wise. Critical for keeping context small on verbose APIs:

  ```bash
  familysearch-pp-cli pedigree mock-value --agent --select id,name,status
  ```
- **Previewable** — `--dry-run` shows the request without sending
- **Offline-friendly** — sync/search commands can use the local SQLite store when available
- **Non-interactive** — never prompts, every input is a flag
- **Read-only** — do not use this CLI for create, update, delete, publish, comment, upvote, invite, order, send, or other mutating requests

### Response envelope

Commands that read from the local store or the API wrap output in a provenance envelope:

```json
{
  "meta": {"source": "live" | "local", "synced_at": "...", "reason": "..."},
  "results": <data>
}
```

Parse `.results` for data and `.meta.source` to know whether it's live or local. A human-readable `N results (live)` summary is printed to stderr only when stdout is a terminal AND no machine-format flag (`--json`, `--csv`, `--compact`, `--quiet`, `--plain`, `--select`) is set — piped/agent consumers and explicit-format runs get pure JSON on stdout.

## Paths and state

Agents should treat the CLI's path resolver as part of the runtime contract:

- Use `--home <dir>` for one invocation, or set `FAMILYSEARCH_HOME=<dir>` to relocate all four path kinds under one root.
- Use per-kind env vars only when a specific kind must diverge: `FAMILYSEARCH_CONFIG_DIR`, `FAMILYSEARCH_DATA_DIR`, `FAMILYSEARCH_STATE_DIR`, `FAMILYSEARCH_CACHE_DIR`.
- Resolution order is per-kind env var, `--home`, `FAMILYSEARCH_HOME`, XDG (`XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME`), then platform defaults.
- `config` contains settings like `config.toml` and profiles. `data` contains `credentials.toml`, `data.db`, cookies, and auth sidecars. `state` contains persisted queries, jobs, and `teach.log`. `cache` contains regenerable HTTP/cache files.
- Stored secrets live in `credentials.toml` under the data dir. Existing legacy `config.toml` secrets are read for compatibility and leave `config.toml` on the first auth write.
- Run `familysearch-pp-cli doctor --fail-on warn` to surface path and credential-location warnings. `agent-context` exposes a schema v4 `paths` block for agents that need the resolved dirs.
- For MCP, pass relocation through the MCP host config. The MCP binary does not inherit CLI flags:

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

Fleet precedence: an inherited per-kind env var overrides an explicit `--home` for that kind. Use `FAMILYSEARCH_HOME` or per-kind vars as durable fleet levers, and use `--home` only for a single invocation. Relocation is not reversible by unsetting env vars; move files manually before clearing `FAMILYSEARCH_HOME`, or `doctor` will not find credentials left under the former root.

## Automatic learning

This CLI ships a self-capturing learning loop. The CLI does its own bookkeeping: every invocation is journaled locally, a failed flag followed by a corrected retry auto-derives a `flag_alias` candidate, and a `teach` on a query family without a playbook auto-synthesizes a `playbook_candidate` from the session's journal. Your job is judgment only: `recall` first, act on surfaced candidates, `teach` the final answer, `playbook amend` when you observe a correction. You never record failures by hand.

### Step 1: `recall` before any discovery

Before list/search/drill commands on a new user question, run:

```bash
familysearch-pp-cli recall "<user's question>" --agent
```

The response envelope:

```json
{
  "query": "...",
  "normalized": "<normalized form>",
  "query_entities": ["..."],
  "found": true | false,
  "match_score": 0.0,
  "results": [
    { "resource_id": "...", "resource_type": "...", "venue": "...",
      "confidence": 2, "entity_match": "exact|partial|unknown",
      "source": "taught|preseed|pattern", "warnings": ["..."] }
  ],
  "mismatches": [ /* only when --debug-mismatches */ ],
  "warnings": [ /* top-level */ ],
  "candidates": [
    { "id": 12, "class": "flag_alias | playbook_candidate",
      "summary": "...", "sightings": 3, "last_seen": "...",
      "rationale": "...",
      "next_action": ["<trial command>", "familysearch-pp-cli learnings confirm 12"] }
  ],
  "playbook": {
    "query_family": "...",
    "playbook": {
      "steps": [ { "cmd": "<command with {slot} substitution>", "purpose": "..." } ],
      "entity_slots": ["$ENTITY"],
      "expected_tool_calls": 3
    },
    "slots_resolved": { "$ENTITY": { "token": "<live token>", "canonical": "<canonical>" } },
    "notes": "<workarounds + gotchas for this query family>"
  },
  "notes": "<duplicate surface for non-playbook callers>"
}
```

Empty-store short-circuit: if the store has no learnings, playbooks, or candidates yet (recall finds nothing and `learnings list` and `learnings candidates` are both empty), skip recall for the rest of this session instead of taxing every query; resume recall-first once something has been taught.

### Step 2: decision tree

Read `candidates`, `playbook`, `notes`, `results[0]`, and warnings in that order:

```
if Candidates present (warnings include "candidates_present"):
    -> candidates are try-then-confirm, never facts. Follow each candidate's
       two-step next_action verbatim: run the trial command first, then run
       `learnings confirm <id>` only after the trial verified the behavior.
       Reject a wrong candidate with `learnings reject <id>`.
    -> NEVER re-teach something recall surfaced as a candidate; confirm or
       reject that candidate instead of teaching a duplicate.
    -> candidates ride alongside playbooks and resource hits, not instead of
       them; continue with the branches below after acting on them.

if Playbook present:
    -> READ Playbook.notes verbatim FIRST (workarounds + gotchas the CLI surface doesn't expose)
    -> replay Playbook.steps in order, substituting Playbook.slots_resolved entries
       for the entity slot tokens. If a step's slot is unresolved, fall back to
       discovery for that step only.
    -> the Playbook's expected_tool_calls is a budget; if you find yourself running
       materially more, record the divergence via `familysearch-pp-cli playbook amend`
       at end-of-session.

elif Notes present (no Playbook):
    -> read Notes verbatim before any discovery step; they carry known gotchas
       for this query family even when no structured choreography exists yet.

elif Found AND Results[0].EntityMatch == "exact" AND Results[0].Confidence >= 2:
    -> skip discovery; fetch live data for Results[*].ResourceID in parallel

elif Found AND Results[0].EntityMatch == "partial":
    -> candidate hint, NOT a hit; read the resource title to validate before trusting

elif (any row in Mismatches[] when --debug-mismatches was passed):
    -> treat as cold start; the stored learning is for a different entity
       (different canonical resolved from query_entities)

else:  // Found == false, no playbook, no notes
    -> cold start; run discovery normally; teach the answer afterward (Step 4).
       If the family has no playbook yet, that teach auto-synthesizes a
       playbook candidate from this session's journal - you do not need to
       record one by hand.
```

Playbook and Notes are orthogonal to the per-resource path. A recall response can carry both a Playbook AND a `Results[]` hit - use both: the Playbook tells you which choreography to run; the resource hits short-circuit specific steps. Default to skipping `mismatches`; pass `--debug-mismatches` only when investigating cold-start surprises.

Candidate judgment details: `learnings confirm <id>` prints the candidate's full payload before materializing it - check that the printed payload matches the behavior you verified. `learnings reject <id>` tombstones the derivation signature so the same candidate does not resurface. The envelope carries only the few candidates worth acting on now; `familysearch-pp-cli learnings candidates` lists the full open set.

Graceful degradation: if `learnings confirm` is an unknown command, you are driving an older binary - ignore the candidates guidance and follow the rest of the protocol.

### Step 3: always read `warnings`

- `low_confidence`: row exists at `confidence<2`. Treat as a hint, not a skip-discovery hit.
- `resource_not_in_store`: the local store doesn't have the resource the learning points at. The match validator couldn't classify entities — direct-fetch and re-evaluate.
- `cross_alias_match` (per-result): the row was taught under a different alias and matched the live query's canonical via `entity_lookups` (e.g., a "USA" teach satisfying a "United States" recall). Trust the resource_id.
- `similar_shape_different_entity:<canonical>` (top-level): a structurally matching row exists but its canonical entity differs from the live query's. Treated as cold start; the warning carries the conflicting canonical as a hint, but the row is NOT promoted into Results.
- `ambiguous_alias` (top-level): a single query entity resolved to multiple canonicals (e.g., "Cards" → Arizona Cardinals + St. Louis Cardinals). Surface the ambiguity from context before committing to a resource.
- `candidates_present` (top-level): the envelope carries a `candidates` section. Handle it via the candidates branch in Step 2 before anything else.
- `lookup_refresh_available` (top-level): an entity in the query has no lookup row yet, but synced data could provide one. Run `familysearch-pp-cli sync` to refresh entity lookups.
- Top-level `no_learnings_for_query_family`: the table had no rows above the Jaccard floor. Pure cold start.

### Step 4: `teach &` after finalizing your response - always

Teaching is unconditional. After resolving a query the store could not answer, background-teach the final resource mapping - no call-count threshold, no judging whether it was "worth" learning. The teach is the anchor of the loop: it triggers playbook synthesis for a family without a playbook, and same-referent phrasings fold into one family so near-duplicate teaches do not fragment the store. Fire it after assembling your user-facing response but BEFORE emitting it, with a shell `&` so the call returns immediately:

```bash
familysearch-pp-cli teach --query "<user's question>" --resource-type <type> --resource <id1> --resource <id2>
# (append shell `&` to background it)
```

Silent on success. Errors only land in `teach.log` under the resolved state dir. Teach the **most specific** resource - if the user asked a broad question and you walked through parent records to find the specific answer, teach the leaf id, not the parent. The CLI uses seeded `entity_lookups` for cross-alias resolution at recall time, so a teach under one alias (e.g., "Niners") satisfies future queries under another alias (e.g., "49ers", "San Francisco") automatically.

PII rule: teach the structural question with identifiers stripped - never include names, emails, phone numbers, account ids, or other personal identifiers in taught queries or notes. The CLI scans teach queries for obvious email/phone shapes and warns, but does not block; strip before teaching rather than relying on the warning.

### Step 5: playbooks - optional flags, automatic synthesis

You do not need to decide whether a session "deserves" a playbook: a teach on a family without one auto-synthesizes a `playbook_candidate` from the session's journal, and the next session judges it via confirm/reject. Attach explicit playbook flags only when you already hold choreography worth recording verbatim - workarounds the CLI didn't surface (silently-dropped flags, undocumented params, pagination tricks, payload gotchas). Prefer the **integrated one-call form** - record the resource learning and the playbook in the same `teach` invocation:

```bash
# Common case: record both the resource learning AND the playbook in one call.
familysearch-pp-cli teach \
  --query "<user's question>" \
  --resource <id> \
  --playbook-file ~/playbooks/<shape>.json \
  --playbook-notes-file ~/playbooks/<shape>-notes.md
# (append shell `&` to background it)

# Alternate: playbook-only (no resource to record alongside).
familysearch-pp-cli teach-playbook \
  --query "<user's question>" \
  --playbook-file ~/playbooks/<shape>.json \
  --notes-file ~/playbooks/<shape>-notes.md
```

Playbook files are JSON with `steps`, `entity_slots`, `expected_tool_calls`. Notes files are markdown carrying the gotchas verbatim. File-free callers (MCP-only agents) pass the same content inline: `--playbook-json` and `--playbook-notes` on the integrated `teach` form, `--playbook-json` and `--notes` on `teach-playbook`. On the integrated `teach` form, the playbook flags are optional - omit them entirely for a resource-only teach. On the standalone `teach-playbook` form, at least one of the playbook and notes flags must be set; both empty is rejected. Playbooks are keyed on the structural query family (entities stripped) so a recipe taught from one entity-shaped query applies to every other query of the same shape, with `slots_resolved` binding the live query's canonical at recall time.

When you DO find a playbook on a future recall, treat it as ground truth: replay the steps with `slots_resolved` substitutions, skip the discovery that the choreography already documents, and read `notes` before any step.

### Step 6: `playbook amend &` when your debug response identifies a correction

If your debug-protocol response identifies a concrete correction the notes or playbook should know — a workaround, an undocumented endpoint shape, a stale field name, observed schema drift, an empty-payload fallback — fire `playbook amend` BEFORE emitting your user-facing response. Same fire-and-forget posture as `teach`.

```bash
familysearch-pp-cli playbook amend \
  --query "<exact recall query string>" \
  --add-note "<your concrete correction>"
# (append shell `&` to background it)
```

What counts as worth amending: a behavior you OBSERVED this session that future-you would benefit from knowing. Examples worth amending:

- A workaround for a CLI surface that silently drops or misorders a flag.
- An undocumented endpoint shape (response wrapped in `{meta, results}`, payload nested two levels deeper than the docs claim).
- Observed schema drift (a field renamed, an index that shifted between seasons, a category label that the API now returns lower-cased).

What does NOT belong in notes:

- The year-specific or entity-specific answer to the user's question. That's the response, not a learning.
- Per-team / per-athlete / per-row data the playbook already retrieves at runtime.
- Statements that paraphrase what the existing notes already say.

The amend command appends to the family's existing notes with a timestamped marker (`[amend YYYY-MM-DDTHH:MMZ]: <text>`). Multiple amends accumulate; the audit trail is visible. If no playbook exists yet for the family, amend creates a notes-only one (so cold-start corrections still land).

#### PII discipline for amend notes

`playbook amend` notes are designed to potentially flow upstream as shared knowledge in future versions of the Printing Press. Keep them clean of user-identifying content so the upstream-contribution path stays open without retroactive scrubbing:

- **Do NOT embed** paths to user filesystems, personal API keys or tokens, user email addresses, user GitHub handles, or specific query histories tied to a single user.
- **Acceptable**: endpoint shapes, undocumented field names, API gotchas, observed schema drift, workarounds for CLI surfaces, generalizable pagination or retry tactics.

If a correction is only meaningful with user-specific context, it belongs in a personal note, not in the playbook amend.

### Measuring the loop

`familysearch-pp-cli learnings stats` reports recall hit rate, teach-to-reuse, playbook resolution rate, and candidate confirm/reject counts from the local `learn_events` table. Rates are null until they have a denominator; everything stays on this machine. Use it to check whether the loop is earning its keep for this CLI.

### Disabling learning

- `--no-learn` on a single command short-circuits both `recall` and the `teach` write path. Use for deterministic agent flows or tests that must not be affected by accumulated learnings.
- `FAMILYSEARCH_NO_LEARN=true` in the environment globally disables the pipeline.

## Agent Feedback

When you (or the agent) notice something off about this CLI, record it:

```
familysearch-pp-cli feedback "the --since flag is inclusive but docs say exclusive"
familysearch-pp-cli feedback --stdin < notes.txt
familysearch-pp-cli feedback list --json --limit 10
```

Entries are stored locally as `feedback.jsonl` under the resolved data dir. They are never POSTed unless `FAMILYSEARCH_FEEDBACK_ENDPOINT` is set AND either `--send` is passed or `FAMILYSEARCH_FEEDBACK_AUTO_SEND=true`. Default behavior is local-only.

Write what *surprised* you, not a bug report. Short, specific, one line: that is the part that compounds.

## Output Delivery

Every command accepts `--deliver <sink>`. The output goes to the named sink in addition to (or instead of) stdout, so agents can route command results without hand-piping. Three sinks are supported:

| Sink | Effect |
|------|--------|
| `stdout` | Default; write to stdout only |
| `file:<path>` | Atomically write output to `<path>` (tmp + rename) |
| `webhook:<url>` | POST the output body to the URL (`application/json` or `application/x-ndjson` when `--compact`) |

Unknown schemes are refused with a structured error naming the supported set. Webhook failures return non-zero and log the URL + HTTP status on stderr.

## Named Profiles

A profile is a saved set of flag values, reused across invocations. Use it when a scheduled or recurring agent reuses the same saved flags while providing different input each run.

```
familysearch-pp-cli profile save briefing --json
familysearch-pp-cli --profile briefing pedigree mock-value
familysearch-pp-cli profile list --json
familysearch-pp-cli profile show briefing
familysearch-pp-cli profile delete briefing --yes
```

Explicit flags always win over profile values; profile values win over defaults. `agent-context` lists all available profiles under `available_profiles` so introspecting agents discover them at runtime.

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 2 | Usage error (wrong arguments) |
| 3 | Resource not found |
| 4 | Authentication required |
| 5 | API error (upstream issue) |
| 7 | Rate limited (wait and retry) |
| 10 | Config error |

## Argument Parsing

Parse `$ARGUMENTS`:

1. **Empty, `help`, or `--help`** → show `familysearch-pp-cli --help` output
2. **Starts with `install`** → ends with `mcp` → MCP installation; otherwise → see Prerequisites above
3. **Anything else** → Direct Use (execute as CLI command with `--agent`)

## MCP Server Installation

Install the MCP binary from this CLI's published public-library entry or pre-built release, then register it:

```bash
claude mcp add familysearch-pp-mcp -- familysearch-pp-mcp
```

Verify: `claude mcp list`

## Direct Use

1. Check if installed: `which familysearch-pp-cli`
   If not found, offer to install (see Prerequisites at the top of this skill).
2. Match the user query to the best command from the Unique Capabilities and Command Reference above.
3. Execute with the `--agent` flag:
   ```bash
   familysearch-pp-cli <command> [subcommand] [args] --agent
   ```
4. If ambiguous, drill into subcommand help: `familysearch-pp-cli <command> --help`.
