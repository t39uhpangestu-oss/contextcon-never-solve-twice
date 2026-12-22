"""Demo server + CLI. Stdlib only.
  python3 -m app.main demo     # scripted duplicate-ticket story
  python3 -m app.main serve    # http://127.0.0.1:8765 dashboard
Real Meko: MEKO_API_KEY=mko_tkn_... [MEKO_DATAPACK_ID=...] python3 -m app.main demo
"""
import html, json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from .meko_client import auth_status, get_client
from .agents import SupportDesk

STORY = [
 ("VPN disconnects after laptop sleep", "Tunnel drops every time I wake the laptop, must reconnect manually.", "solver"),
 ("SSO login loop", "Sign-in redirects back to login, WebAuthn prompt never appears.", "solver"),
 ("VPN drops after sleep again", "Same tunnel disconnect after sleep for a different user on Windows.", "solver"),  # duplicate -> reuse
 ("Invoice PDF is blank", "Downloaded invoice PDF renders blank pages.", "solver"),
 ("Login loop with SSO", "Another teammate stuck in SSO sign-in loop this morning.", "solver"),  # duplicate -> reuse
 ("Dashboard very slow", "Tenant dashboard p95 timeout over 4 seconds.", "solver"),
 ("Blank invoice PDF", "Finance reports blank PDF invoices again.", "solver"),  # duplicate -> reuse
]

def status():
    print(json.dumps(auth_status(), indent=2))

def demo(as_json=False):
    desk = SupportDesk(get_client())
    if not as_json: print(f"Meko mode: {desk.meko.mode}\n")
    for subj, body, agent in STORY:
        t = desk.handle(subj, body, agent=agent)
        if not as_json:
            print(f"#{t['id']} {'REUSED ♻' if t['reused'] else 'NEW   '} {subj}")
            print(f"    fix: {t['fix']}")
            print(f"    source: {t['source']} | match={t['match_quality']} score={t['best_score']} "
                  f"| tokens spent={t['tokens_spent']} saved={t['tokens_saved']}")
    art = desk.report_artifact()
    if as_json:
        print(json.dumps({"mode": desk.meko.mode, "tickets": desk.tickets,
                          "artifact": art, "metrics": desk.metrics()}, indent=2))
    else:
        print("\nShift report artifact:", art)
        print("Metrics:", json.dumps(desk.metrics(), indent=2))
    return desk

HTML = """<!doctype html><title>Never Solve It Twice</title>
<style>body{font-family:system-ui;margin:2rem;max-width:900px} .r{color:#0a7} .n{color:#b60}
code{background:#eee;padding:.1rem .3rem} li{margin:.6rem 0}</style>
<h1>♻ Never Solve It Twice</h1>
<p>Multi-agent support desk on one governed <b>Meko datapack</b>. Triage searches
Meko <i>before</i> solving; verified fixes are remembered and promoted to
Collective Memory, so the next agent reuses instead of re-solving.</p>
<form method=POST action=/ticket>
<input name=subject size=50 placeholder="Ticket subject" required>
<input name=body size=50 placeholder="Details">
<button>Handle ticket</button></form>
<p><a href=/demo>Run scripted duplicate-ticket demo</a> · <a href=/metrics>Metrics JSON</a> · <a href=/status>Auth status (no secrets)</a></p>
<div id=out></div>"""

def serve(port=8765):
    desk = SupportDesk(get_client())
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _send(self, body, ctype="text/html"):
            b = body.encode(); self.send_response(200)
            self.send_header("Content-Type", ctype); self.send_header("Content-Length", len(b))
            self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            if self.path == "/status":
                return self._send(json.dumps(auth_status(), indent=2), "application/json")
            if self.path == "/metrics":
                return self._send(json.dumps(desk.metrics(), indent=2), "application/json")
            if self.path == "/demo":
                rows = []
                for s, b, a in STORY:
                    t = desk.handle(s, b, agent=a)
                    cls = "r" if t["reused"] else "n"
                    rows.append(f"<li class={cls}><b>{'REUSED' if t['reused'] else 'NEW'}</b> {html.escape(s)} → {html.escape(t['fix'])}"
                                f"<br><small>source {html.escape(str(t['source']))} · saved {t['tokens_saved']} tokens</small></li>")
                return self._send(HTML + "<ul>" + "".join(rows) + "</ul>"
                                  f"<pre>{json.dumps(desk.metrics(), indent=2)}</pre>")
            self._send(HTML)
        def do_POST(self):
            from urllib.parse import parse_qs
            n = int(self.headers.get("Content-Length", 0))
            form = parse_qs(self.rfile.read(n).decode())
            t = desk.handle(form.get("subject", [""])[0], form.get("body", [""])[0])
            self._send(HTML + f"<pre>{html.escape(json.dumps(t, indent=2))}</pre>")
    print(f"http://127.0.0.1:{port}  (Meko mode: {desk.meko.mode})")
    HTTPServer(("127.0.0.1", port), H).serve_forever()

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "demo"
    if cmd == "status": status()
    elif cmd == "serve": serve()
    else: demo(as_json="--json" in sys.argv)
