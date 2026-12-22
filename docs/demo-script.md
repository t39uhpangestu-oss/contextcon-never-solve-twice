# Demo video script (<5:00) — recordable TODAY, no API key needed
Record the local demo (labelled simulator on screen); swap in real-Meko
footage later only if a key is plugged in. Never show a secret on video.

0:00 Problem: "Support agents solve the same ticket forever. Yesterday's
     fix is trapped in yesterday's chat." Show 3 duplicate tickets.
0:30 Dashboard (127.0.0.1:8765): three agents — triage / solver /
     reviewer — one governed Meko datapack. `status` = local-simulator.
1:00 Ticket 1 VPN-after-sleep: triage `context_search` first → no strong
     memory match → solver fixes → `memory_add` → reviewer
     `memory_promote` to Collective Memory. Show decision trace.
2:00 Ticket 3, same issue, different user: `context_search` strong match
     → REUSED instantly, source memory id + shared=true shown.
     "Never solved twice."
2:45 Full story: 7 tickets, 3/3 duplicates reused, reuse rate 42.9%,
     ~5,100 tokens saved vs stuffing full history into every prompt.
     Show /metrics JSON.
3:30 Shift-report artifact + trace answering "why did the agent do that?"
     (buckets searched, match quality, reuse-vs-solve decision).
4:00 Plug-in path: `MEKO_OAUTH_TOKEN` or `MEKO_API_KEY` env var → same
     commands hit real Meko MCP; `status` confirms auth without ever
     printing the secret. Free-tier usage table (7/7/4/4/1 calls).
4:30 Close: impact math (reuse rate × ticket volume × cost/ticket),
     roadmap: self-learning replay of weak searches, KB runbook seeding.

# Presentation outline (slides)
1. Problem + cost of duplicates · 2. Search-before-solve gate ·
3. Architecture (agents → Meko datapack → Collective Memory) ·
4. Live demo numbers (42.9% reuse, tokens saved) · 5. Meko features map ·
6. Governance/audit trace · 7. Roadmap + ask.

# Submission checklist (do NOT submit without teguh go-ahead)
- [x] Local demo runs free/offline, 5 tests PASS, dashboard + /metrics + /status
- [x] README + demo script + this checklist; LICENSE (MIT); .env.example (no secrets)
- [ ] (Optional, teguh only) Meko OAuth/API key plugged in via env, real-mode
      run recorded, usage checked in Settings > Usage — key never in chat/git/video
- [ ] Public GitHub repo pushed (this folder), README renders, no .env/state files
- [ ] Demo video <5 min hosted + working demo link (dashboard or recording)
- [ ] HackerEarth submission: theme 02, presentation, repo, video — publish
      before deadline **18 Jan 2027 00:30 WIB** (verify on official page:
      hackerearth.com/community/challenges/hackathon/contextcon-remember-everything)
- [ ] Prize payout method/tax terms confirmed on official page (not stated
      in sections checked so far)
