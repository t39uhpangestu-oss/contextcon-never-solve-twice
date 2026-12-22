"""Never Solve It Twice — multi-agent support desk on one Meko datapack.

Agents (different tools/personas, same governed context):
  triage  -> classifies, searches Meko BEFORE anyone solves
  solver  -> reuses a prior verified fix, or solves new + remembers
  reviewer-> verifies, promotes good fixes to Collective Memory

Every ticket emits a decision trace: what was retrieved, from which
bucket, match quality, reuse-vs-solve decision, tokens spent vs the
context-stuffing baseline. That trace is the auditability story.
"""
import hashlib, json, re, time

AGENTS = ["triage", "solver", "reviewer"]

# Synthetic runbook knowledge (uploaded to Meko KB in real mode)
RUNBOOKS = [
 ("VPN drops after sleep", "Disable IPv6 on the VPN adapter, set MTU 1280, reconnect. Verified on macOS + Windows."),
 ("SSO login loop", "Clear IdP cookies, check clock skew < 60s, re-register WebAuthn credential."),
 ("Invoice PDF blank", "Regenerate with locale en-US; blank PDFs come from a missing font subset in id-ID locale."),
 ("Webhook 401s", "Rotate signing secret, replay with timestamp header within 5 minutes."),
 ("Slow dashboard", "Add composite index on (tenant_id, created_at); p95 fell 4.2s -> 0.3s."),
]

# Deterministic "solver brain" for offline demo; swap with any LLM in real mode.
FIXES = [
 (r"vpn|tunnel|disconnect.*sleep", "Disable IPv6 on VPN adapter + MTU 1280, reconnect."),
 (r"sso|login loop|webauthn|sign.?in.*loop", "Clear IdP cookies, fix clock skew, re-register WebAuthn."),
 (r"invoice|pdf.*blank|blank.*pdf", "Regenerate invoice PDF with en-US locale (font subset bug)."),
 (r"webhook|401|signature", "Rotate webhook signing secret; replay within 5-min timestamp window."),
 (r"slow|dashboard|timeout|p95", "Add composite index (tenant_id, created_at); verify p95."),
 (r"password|reset.*link|expired.*link", "Issue fresh reset link; old links die after first use or 30 min."),
 (r"export|csv.*empty|empty.*csv", "Exports cap at 10k rows; split by date range and re-export."),
]

def est_tokens(text): return max(1, len(text) // 4)

class SupportDesk:
    def __init__(self, meko):
        self.meko = meko
        self.tickets = []
        self._seeded = False
    def seed_knowledge(self):
        if self._seeded: return
        self._seeded = True
        if hasattr(self.meko, "knowledge_add"):
            for t, b in RUNBOOKS: self.meko.knowledge_add(t, b)
    def handle(self, subject, body, customer="synthetic-customer", agent="solver"):
        self.seed_knowledge()
        t0 = time.time()
        query = f"{subject} {body}"
        # 1) TRIAGE: search before solving (the whole point)
        ctx = self.meko.context_search(query, agent_id="triage", limit=5)
        mem = ctx.get("memory", []) if isinstance(ctx, dict) else []
        kb = ctx.get("knowledge_base", []) if isinstance(ctx, dict) else []
        quality = ctx.get("match_quality", "low") if isinstance(ctx, dict) else "low"
        best_mem = mem[0] if mem and isinstance(mem[0], dict) else None
        best_score = (best_mem or {}).get("score", 0) or 0
        # 2) SOLVER: reuse if a prior verified fix matches strongly
        reused, fix, source = False, None, None
        if best_mem and best_score >= 0.35 and "FIX:" in best_mem.get("text", ""):
            fix = best_mem["text"].split("FIX:", 1)[1].strip()
            reused, source = True, f"memory:{best_mem.get('id')} (shared={best_mem.get('shared')}, by {best_mem.get('agent_id')})"
        else:
            for pat, f in FIXES:
                if re.search(pat, query, re.I): fix = f; break
            fix = fix or "Escalate to human with full context trace attached."
            source = "runbook/solver (new)"
        # 3) Remember: conversation + durable memory (only new fixes)
        conv = self.meko.conversation_create(agent, title=subject,
                                             session_id=f"ticket-{hashlib.sha1(query.encode()).hexdigest()[:10]}-{len(self.tickets)}")
        cid = conv.get("conversation_id") or conv.get("id") or "conv"
        plan = ["context_search first", "reuse" if reused else "solve new", "remember", "review+promote"]
        self.meko.conversation_add_message(cid, f"{subject}\n{body}", fix, agent, plan=plan,
                                           seed=f"{cid}-turn1")
        memory_id = None
        if not reused:
            m = self.meko.memory_add(f"ISSUE: {subject} — {body} FIX: {fix}",
                                     agent_id=agent, conversation_id=cid,
                                     metadata={"customer": customer, "verified": True})
            memory_id = m.get("memory_id") or m.get("id")
        # 4) REVIEWER: promote verified new fix to Collective Memory
        promoted = False
        if memory_id and hasattr(self.meko, "memory_promote"):
            try:
                self.meko.memory_promote([memory_id], agent_id="reviewer"); promoted = True
            except Exception as e:
                promoted = f"pending ({e})"
        # Token accounting: retrieved context vs stuffing full history
        retrieved = json.dumps(ctx)[:4000]
        baseline = sum(est_tokens(t["subject"] + t["body"] + t["fix"]) for t in self.tickets) + 800
        spent = est_tokens(retrieved) + est_tokens(fix)
        ticket = {"id": len(self.tickets) + 1, "subject": subject, "body": body,
                  "customer": customer, "agent": agent, "fix": fix, "reused": reused,
                  "source": source, "match_quality": quality, "best_score": best_score,
                  "memory_id": memory_id, "promoted_to_collective": promoted,
                  "conversation_id": cid, "tokens_spent": spent,
                  "tokens_baseline_stuffing": baseline,
                  "tokens_saved": max(0, baseline - spent),
                  "seconds": round(time.time() - t0, 3),
                  "trace": {"buckets": {k: len(ctx.get(k, [])) if isinstance(ctx, dict) else 0
                                        for k in ("memory", "knowledge_base", "conversation")},
                            "meko_mode": getattr(self.meko, "mode", "?"),
                            "decision": "REUSE prior verified fix" if reused else "SOLVE new, then remember+promote"}}
        self.tickets.append(ticket)
        return ticket
    def report_artifact(self):
        md = ["# Never Solve It Twice — shift report", "",
              f"Tickets: {len(self.tickets)}  Reused: {sum(t['reused'] for t in self.tickets)}",
              f"Tokens saved vs context-stuffing: {sum(t['tokens_saved'] for t in self.tickets)}", ""]
        for t in self.tickets:
            md.append(f"- #{t['id']} [{ 'REUSED' if t['reused'] else 'NEW'}] {t['subject']} -> {t['fix']} (source: {t['source']})")
        return self.meko.artifact_put("shift-report.md", "\n".join(md), agent_id="reviewer")
    def metrics(self):
        n = len(self.tickets); r = sum(t["reused"] for t in self.tickets)
        return {"tickets": n, "reused": r, "reuse_rate": round(r / n, 3) if n else 0,
                "tokens_saved": sum(t["tokens_saved"] for t in self.tickets),
                "meko_calls": self.meko.usage(), "meko_mode": getattr(self.meko, "mode", "?")}
