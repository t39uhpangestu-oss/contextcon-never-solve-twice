# ♻ Never Solve It Twice

**ContextCon: Remember Everything** (YugabyteDB / Meko, HackerEarth) —
Theme 02, *Agentic support: Never Solve It Twice*.
"If one agent fixed it yesterday, every agent knows it today."

A multi-agent support desk where **triage searches Meko before anyone
solves**. Verified fixes are remembered, reviewed, and promoted to
Collective Memory in one governed Meko datapack — so the next agent,
on any tool, reuses the fix instead of re-solving from zero. Every
ticket emits a decision trace (what was retrieved, from which bucket,
match quality, reuse-vs-solve, tokens spent vs context-stuffing).

## Run (free, offline, stdlib only)
```bash
python3 -m app.main demo     # scripted duplicate-ticket story
python3 -m app.main demo --json
python3 -m app.main serve    # dashboard http://127.0.0.1:8765
python3 -m app.main status   # auth mode only — never prints a secret
python3 tests/test_desk.py   # 5 tests
# optional: remember across restarts in local mode
MEKO_LOCAL_STATE=data/local_state.json python3 -m app.main serve
```
Demo result: 7 tickets, **3/3 duplicates reused (42.9% reuse)**,
~5,100 tokens saved vs stuffing full history into every prompt.

## Run on real Meko Cloud (optional plug-in, free tier)
No key is needed for the local demo above — it is a clearly labelled
simulator with the same method surface. To plug in real Meko Cloud,
set **one** credential in your environment (shell or secret manager,
never in git, never in chat):

```bash
export MEKO_OAUTH_TOKEN=...   # OAuth connector token, OR
export MEKO_API_KEY=...       # portal: Settings > API Keys
export MEKO_DATAPACK_ID=...   # optional; default datapack otherwise
python3 -m app.main status    # confirms mode/auth, prints no secret
python3 -m app.main demo      # same code path, real MCP calls
```

`app/meko_client.py` then talks MCP streamable-HTTP to
`https://mcp.mekodata.ai/mcp` with a Bearer header. Budget: this demo
uses 7 context searches, 7 conversation turns, 4 memory adds,
4 promotes, 1 artifact — plan against the conservative Free limits
(500 searches / 500 turns / 5,000 memory adds, non-renewing) and check
Settings > Usage after a real run. If a key was ever shown somewhere
unsafe, revoke it in the portal and generate a fresh one.

## How Meko is used (30% of judging)
| Meko feature | Where |
|---|---|
| `context_search` (memory+KB+conversation buckets, match_quality) | triage, before solving |
| `conversation_create/add_message` with plan + seed dedup | full exchange + decision plan per ticket |
| `memory_add` | durable verified fix (`ISSUE: … FIX: …`) |
| `memory_promote` | reviewer promotes to Collective Memory for all agents |
| Knowledge base (runbooks) | seeded runbooks searched alongside memory |
| `artifact_put` | shift report, content-addressed, cross-agent |
| Datapack isolation + sharing | one governed datapack per support org |
| Self-learning (`selflearning_*`) | next step: replay weak searches, add missing context |

## Architecture
```
ticket ─▶ triage ──context_search──▶ Meko datapack
              │ strong match? ──yes─▶ reuse verified fix ─▶ trace
              │ no
              ▼
           solver ──solve──▶ conversation + memory_add
              ▼
          reviewer ──verify──▶ memory_promote (Collective Memory)
              ▼
           artifact_put shift report + metrics (reuse rate, tokens saved)
```
Agents are personas/tools over one context layer; swap the rule-based
solver brain for any LLM/MCP client without changing the memory flow.

## Judging map
- **Use of Meko 30%** — table above; all context parts, sharing, traces.
- **Impact 25%** — duplicate tickets are the #1 support cost; reuse rate + tokens saved are measured, not claimed.
- **Technical 20%** — working demo, tests, real-MCP client, zero deps.
- **Innovation 15%** — search-before-solve gate + reviewer promotion + per-ticket decision trace.
- **Presentation 10%** — `docs/demo-script.md` (<5 min), dashboard.

Synthetic data only. No customer data. MIT.
