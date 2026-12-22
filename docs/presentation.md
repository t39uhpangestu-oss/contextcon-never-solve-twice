# ♻ Never Solve It Twice — Presentation (ContextCon, Theme 02)
> Agentic support. If one agent fixed it yesterday, every agent knows it today.
> Local demo runs free/offline, no API key. Real Meko Cloud = optional env plug-in.

---
## 1. Problem
Support agents re-solve the same ticket forever. Yesterday's fix is trapped in yesterday's chat, on yesterday's tool. Duplicates are the #1 support cost — paid in agent time and in tokens stuffed into every prompt.

## 2. Idea: search-before-solve gate
Triage **searches Meko first**. Strong match → reuse the verified fix instantly. No match → solve once, remember, review, promote. Never solve it twice.

## 3. Architecture
```
ticket ─▶ triage ──context_search──▶ Meko datapack (memory+KB+conversation)
              │ strong match? ──yes─▶ REUSE verified fix ─▶ decision trace
              │ no
              ▼
           solver ──▶ conversation + memory_add (ISSUE/FIX)
              ▼
          reviewer ──▶ memory_promote → Collective Memory (all agents)
              ▼
          artifact_put shift report + metrics
```
Three agents, one governed datapack. Swap the rule-based solver for any LLM/MCP client — memory flow unchanged.

## 4. Live numbers (measured, not claimed)
7 tickets · **3/3 duplicates reused · reuse rate 42.9% · ~5,100 tokens saved** vs context-stuffing. Per-ticket trace: buckets searched, match quality, reuse-vs-solve, tokens spent/saved.

## 5. Use of Meko (30%)
context_search (buckets+match_quality) · conversation+plan per ticket · memory_add durable fix · memory_promote to Collective Memory · KB runbooks · artifact_put shift report · datapack isolation/sharing · self-learning replay = roadmap.

## 6. Governance & audit
Reviewer gate before promotion (no unverified fix goes collective). Decision trace answers "why did the agent do that?" Synthetic data only; secrets only via env, never printed (`status` proves auth mode without leaking).

## 7. Impact math & roadmap
Savings = reuse rate × ticket volume × cost/ticket. Roadmap: self-learning replay of weak searches, runbook seeding, real-Meko run on free tier (demo ≈ 7 searches/7 turns/4 adds — far under conservative free limits).

## 8. Ask
Judge the gate, not the chatbot: memory that makes every agent smarter than the last ticket. Repo + <5-min video + working demo. MIT.
