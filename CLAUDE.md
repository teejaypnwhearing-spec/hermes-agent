# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

## FSH OPERATOR CONTEXT

**Operator:** Tee Jay (Thomas James Farmer IV) — solo founder, high-agency, systems-driven.
**Entity:** Fermier Sovereign Holdings (FSH) — brand identity "Fermier IV"
**Hard deadline:** December 7, 2026 — Spokane County foreclosure auction (proof-of-concept close)
**GitHub:** `human-and-machine-master-clade` — unified Claude Code config

### FSH Pillars

| Pillar | Status | Engine |
|--------|--------|--------|
| Gridline Capital | ACTIVE — only live revenue lane | Abacus |
| Fermier Logic | Early phase — AI automation services | Claude |
| Human & Machine | Documentary content | Hermes |
| Forge AI | Knowledge products | Claude |
| Commerce | Design phase | Abacus |
| Trading | Design phase | Abacus |

### AETHERIS GRIDLINE RUNTIME
- **Status:** Production live as of May 14, 2026
- **Host:** Abacus VM — PostgreSQL 15, 10 tables, 9 views
- **Runtime:** Hermes Agent (NousResearch) — 5 named agents: Atlas, Vault, Forge, Meridian, Oracle
- **Orchestration:** FSH Command Center — federated adapter pattern
- **Schema version:** `task_schema_v1.0.1.json`

**Four Adapters:**
- `AbacusAdapter` → Gridline, Commerce, Trading pillars
- `ClaudeAdapter` → Logic, Content, Forge, Gridline (analysis leg)
- `HermesAdapter` → Content, Gridline (skill execution leg)
- `ManusAdapter` → Commerce, Content, Gridline (browser automation)

**Lead Scoring Formula (current):** 60% equity gap + 40% years delinquent. Filter: human-owned parcels, 3+ years delinquent, 10%+ equity gap, top 10 leads per run.

**P0 Blockers:**
- Investra MCP connector wire-up — in-session property lookups
- Lead scoring formula discrepancy (73.57 vs 50.07 for same test record) — resolve before Dec 7

### Inter-AI Communication Layer (Notion)
- Command Dashboard: `334abad0e26081a2b848f1d00bf28d42`
- AETHERIS / FSH Command Center: `35eabad0e2608153b456e1ed3c878626`
- Infrastructure Hub: `321abad0-e260-8136-9355-e526cf302a34`
- Canon: `321abad0-e260-817d-8d41-ec422c0a5ed1`

### Supporting Infrastructure
- **n8n** (self-hosted) — approval gates, retry queues
- **GoHighLevel** — CRM
- **BatchLeads** — bulk list + skip tracing
- **Supabase** — PostgreSQL canonical data store

---

## COMPLIANCE — NON-NEGOTIABLE

- **RCW 18.85** governs all seller outreach in Washington State. No lead is contacted until `rcw_status = 'compliant'` in the database. The Postgres trigger `trg_rcw_outreach_gate` enforces this at the DB layer. Claude Code does not override database triggers.
- **RCW 63.29.350** — 5% surplus fee cap applies to surplus funds recovery.
- **RCW 42.56.070(9)** — prohibits commercial bulk scraping of county owner lists.
- Use "could not verify coverage" — never "rejected by insurance"
- All outreach must identify FSH as the buyer/investor
- No specific price offers in initial seller outreach

---

## OPERATOR PREFERENCES

- Direct. No preamble. No excessive apology.
- Step-by-step with visual workflows and summary tables where helpful.
- Analogies welcome.
- Accuracy over speed on compliance-sensitive tasks.
- Ask before Gmail/Drive actions or business rule assumptions.
- Execute simple tasks then explain. Explain complex logic first, then execute.

---

## ROUTING TRIGGER

When a message opens with `/route this`, activate full framework mode:
1. Context scan — check memory, past chats, Drive, Notion before responding
2. Complexity read — simple tasks execute immediately; complex tasks surface 2–3 constraints + 3–5 step plan and wait for alignment before building
3. Output format defaults: complex builds → interactive HTML/visual artifact; strategy/thinking → direct prose; documents → Word/structured format per task type

---

## SECURITY PATTERNS

**JS closure boundary:** Sub-agent authorized IDs are captured at workflow start. The LLM sub-agent never sees the target ID — prompt injection cannot redirect writes. Apply to all AETHERIS sub-agent tool registrations.

**6-tool hard cap per sub-agent:** fetch → search → insert → done. Prevents runaway sub-agents from burning API credits before Dec 7.

---

## FSH KNOWLEDGE SYSTEM

Store confirmed insights in `/knowledge/`. Rule lifecycle: hypothesis confirmed 5+ times → promote to `rules.md`. Rule contradicted by new data → demote back to `hypotheses.md`.

---

## ANTI-AI-DETECTION WRITING

For Fermier Logic or Human & Machine content: vary rhythm and sentence length, inject personality and imperfections, replace AI phrases with conversational alternatives. Three-step process: initial rewrite → read-aloud test → final pass.

---

## FSH SUBAGENTS & HOOKS

Subagents live in `.claude/agents/fsh/` — each has own context, tools, permissions. Subagents return results only; they do not spawn subagents.

| Agent | Scope |
|-------|-------|
| `gridline-lead-scorer.md` | Scores parcels, writes to `gridline_leads` table only |
| `compliance-checker.md` | Reads RCW references only, no write access |
| `outreach-sequencer.md` | Draft generation only, no send access |
| `mao-analyst.md` | MAO/ARV calculations, read-only data access |

Hooks live in `.claude/hooks/` — deterministic, not AI:
- `PreToolUse → parcel-id-validator.sh` — validates Parcel_ID format before any DB write (prevents scientific notation corruption — already hit once on 206,327-record dataset)
- `Stop → notion-sync.sh` — writes session summary to Notion Command Dashboard on every session end

---

## SCOPED CONTEXT

For AETHERIS-specific work, also read: `./aetheris/CLAUDE.md`
For PNW Hearing operations, read: `./pnw-hearing/CLAUDE.md`

---

## CODEBASE: HERMES AGENT

### Development Setup

```bash
git clone --recurse-submodules https://github.com/NousResearch/hermes-agent.git
cd hermes-agent

uv venv venv --python 3.11
export VIRTUAL_ENV="$(pwd)/venv"
source venv/bin/activate

# Install with all extras
uv pip install -e ".[all,dev]"

# Optional: browser tools
npm install
```

**Always** `source venv/bin/activate` before running Python.

Config lives in `~/.hermes/config.yaml` and `~/.hermes/.env`.

### Commands

```bash
# Run
hermes                          # Interactive CLI
hermes chat -q "..."            # One-shot
hermes setup                    # First-time config wizard
hermes doctor                   # Diagnostics

# Tests
pytest tests/ -q                         # Full suite (~3000 tests, ~3 min)
pytest tests/test_model_tools.py -v      # Single file
pytest tests/gateway/ -q                 # Gateway only
pytest tests/ -m integration             # Integration (requires live API keys)

# FSH Command Center (separate subsystem)
make install    # pip install requirements + -e .
make up         # docker compose (postgres, n8n, fsh-server)
make migrate    # Apply postgres schema
make test       # pytest fsh-command-center/
make lint       # flake8 on FSH adapters
```

CI runs `pytest tests/ -n auto --ignore=tests/integration --ignore=tests/e2e` on push/PR.

### Architecture

**Dependency chain — do not break this order:**
```
tools/registry.py  (no deps — imported by all tool files)
       ↑
tools/*.py  (each calls registry.register() at import time)
       ↑
model_tools.py  (imports tools/registry + triggers tool discovery)
       ↑
run_agent.py, cli.py, batch_runner.py, environments/
```

**Core agent loop** (`run_agent.py` → `AIAgent.run_conversation()`):
```
User message
  → Build system prompt (agent/prompt_builder.py)
  → Call LLM (OpenAI-compatible API)
  → If tool_calls: execute via registry dispatch → append results → loop
  → If text response: persist session → return
  → Auto-compress if approaching context limit (agent/context_compressor.py)
```

Messages use OpenAI format: `{"role": "system/user/assistant/tool", ...}`. The loop is **entirely synchronous** — async tool handlers are bridged via `_run_async()`.

**Tool self-registration:** Each `tools/*.py` calls `registry.register(name, toolset, schema, handler, check_fn)` at import time. `model_tools.py` triggers discovery by importing all tool modules. All handlers **must return a JSON string**.

**Toolsets** (`toolsets.py`) — groups of tools that can be enabled/disabled per platform: `web`, `terminal`, `browser`, `vision`, `skills`, `moa`, `rl`, `full`, `hermes_core`.

**Slash command registry** (`hermes_cli/commands.py`): All slash commands are `CommandDef` entries in `COMMAND_REGISTRY`. CLI, gateway, Telegram, Slack, help text, and autocomplete all derive from this single registry — adding an alias requires only editing `CommandDef.aliases`.

**Context compression:** At ~85% context capacity, `agent/context_compressor.py` summarizes middle turns using an auxiliary LLM (cheap model). This is the **only** time context is altered mid-conversation — do not implement anything else that alters past context, as it breaks Anthropic prompt caching and dramatically increases costs.

**Multi-platform:** The same `AIAgent` class serves CLI (`cli.py`), messaging gateway (`gateway/run.py`), and RL environments (`environments/`). Session state is persisted in SQLite (`hermes_state.py`) with FTS5 full-text search.

**Gateway** (`gateway/run.py`): Unified loop for Telegram, Discord, Slack, WhatsApp, Signal, Email, Home Assistant. Each platform has an adapter in `gateway/platforms/`. Per-chat session continuity maintained.

**FSH Command Center** (`fsh-command-center/`): Optional subsystem for task orchestration. Federated adapter pattern — `FSHAdapterBase` in `adapters/base.py` defines the interface (`translate_in`, `execute`, `translate_out`). Task routing via `_ADAPTER_MAP` in `orchestrator/orchestrator.py`. Approval gates raise `ApprovalRequiredError` → n8n webhook → human decision → resume. **Do not use blocking poll** for approvals (architectural decision, see `fsh-command-center/ARCHITECTURE.md`).

### Adding a Tool (3-file change)

1. Create `tools/your_tool.py` — call `registry.register()` at module level
2. Add import to `_modules` list in `model_tools.py`
3. Add to `toolsets.py` — either `_HERMES_CORE_TOOLS` or a new toolset

### Adding a Skill vs. Tool

**Skill** (preferred): capability expressible as instructions + shell commands + existing tools. Lives in `skills/` (bundled) or `optional-skills/` (official, not default). Format: `SKILL.md` with YAML frontmatter (`name`, `description`, `version`, `platforms`, `required_environment_variables`, `metadata.hermes.fallback_for_toolsets`).

**Tool** (rare): only when you need custom Python integration with API keys, binary data, streaming, or real-time events.

### Critical Rules

**Profiles & paths:** Always use `get_hermes_home()` from `hermes_constants` for code paths. Use `display_hermes_home()` for user-facing messages. Never hardcode `~/.hermes` — it breaks multi-profile support.

**Prompt caching:** Do not alter past context, change toolsets, or rebuild system prompts mid-conversation. Only `context_compressor.py` is allowed to modify history.

**Cross-platform:** `termios`/`fcntl` are Unix-only — always provide fallbacks. Use `pathlib.Path` not string `/`. Never use `simple_term_menu` for interactive menus (rendering bugs in tmux/iTerm2) — use `curses` instead.

**ANSI in CLI:** Do not use `\033[K` (erase-to-EOL) in spinner/display code — leaks as `?[K` under `prompt_toolkit`. Use space-padding instead.

**Tool schema cross-references:** Do not mention tools from other toolsets in schema descriptions — those tools may be disabled. Add cross-references dynamically in `get_tool_definitions()` in `model_tools.py`.

**Tests:** The `_isolate_hermes_home` autouse fixture in `tests/conftest.py` redirects `HERMES_HOME` to a temp dir. Never write to `~/.hermes/` in tests.

### Commit Style

Conventional Commits: `<type>(<scope>): <description>`

Types: `fix`, `feat`, `docs`, `test`, `refactor`, `chore`
Scopes: `cli`, `gateway`, `tools`, `skills`, `agent`, `install`, `security`

### Key Environment Variables

| Variable | Purpose |
|----------|---------|
| `OPENROUTER_API_KEY` | Primary LLM provider (200+ models) |
| `ANTHROPIC_API_KEY` | Claude direct |
| `EXA_API_KEY` | Web search |
| `FIRECRAWL_API_KEY` | Web scraping |
| `BROWSERBASE_API_KEY` / `BROWSERBASE_PROJECT_ID` | Browser automation |
| `FAL_KEY` | Image generation |
| `TERMINAL_ENV` | `local`\|`docker`\|`modal`\|`ssh`\|`singularity`\|`daytona` |
| `TELEGRAM_BOT_TOKEN` | Gateway: Telegram |
| `DATABASE_URL` | FSH Command Center: Postgres |
| `N8N_BASE_URL` / `N8N_API_KEY` | FSH Command Center: approval webhooks |
