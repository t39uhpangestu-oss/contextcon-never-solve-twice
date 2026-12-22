"""Meko context layer client.

Two modes:
- Real: MEKO_API_KEY set -> talks MCP (streamable HTTP, JSON-RPC) to
  https://mcp.mekodata.ai/mcp with Bearer key (mko_tkn_... from
  Meko portal Settings > API Keys). Tools used: context_search,
  conversation_create, conversation_add_message, memory_add,
  memory_search, knowledgebase_search, artifact_put, datapack_search.
- Local simulator (default, no key): an in-process store with the same
  method surface so the demo runs offline and free. It is clearly
  labelled in every trace; it never pretends to be Meko Cloud.
"""
import json, os, re, time, urllib.request, uuid
from collections import Counter

MCP_URL = os.environ.get("MEKO_MCP_URL", "https://mcp.mekodata.ai/mcp")

def _tokens(text):
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))

class LocalMeko:
    """Offline simulator with Meko-shaped semantics (datapack, memories,
    conversations, knowledge, artifacts, promote-to-shared)."""
    mode = "local-simulator"
    def __init__(self, datapack_id="local-datapack", state_path=None):
        self.datapack_id = datapack_id
        self.state_path = state_path or os.environ.get("MEKO_LOCAL_STATE") or None
        self.memories = []        # {id,text,agent_id,shared,meta}
        self.conversations = {}   # id -> {agent_id,title,messages[]}
        self.knowledge = []       # {id,title,text}
        self.artifacts = {}       # hash -> {filename,content}
        self.calls = Counter()
        self._load()
    def _load(self):
        if self.state_path and os.path.exists(self.state_path):
            try:
                d = json.load(open(self.state_path))
                self.memories = d.get("memories", []); self.conversations = d.get("conversations", {})
                self.knowledge = d.get("knowledge", []); self.artifacts = d.get("artifacts", {})
                self.calls = Counter(d.get("calls", {}))
            except Exception:
                pass  # corrupt local state must never block the demo
    def _save(self):
        if not self.state_path: return
        os.makedirs(os.path.dirname(os.path.abspath(self.state_path)), exist_ok=True)
        tmp = self.state_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"memories": self.memories, "conversations": self.conversations,
                       "knowledge": self.knowledge, "artifacts": self.artifacts,
                       "calls": dict(self.calls)}, f)
        os.replace(tmp, self.state_path)
    # --- search ---
    def _score(self, q, text):
        qt, tt = _tokens(q), _tokens(text)
        if not qt or not tt: return 0.0
        return len(qt & tt) / len(qt)
    def context_search(self, query, agent_id="agent", limit=5):
        self.calls["context_search"] += 1
        mem = sorted(({"id": m["id"], "text": m["text"], "score": round(self._score(query, m["text"]),3),
                       "shared": m["shared"], "agent_id": m["agent_id"], "meta": m.get("meta",{})}
                      for m in self.memories), key=lambda x: -x["score"])
        kb = sorted(({"id": k["id"], "title": k["title"], "text": k["text"],
                      "score": round(self._score(query, k["title"]+" "+k["text"]),3)}
                     for k in self.knowledge), key=lambda x: -x["score"])
        conv = []
        for cid, c in self.conversations.items():
            blob = " ".join(m["input"]+" "+m["output"] for m in c["messages"])
            conv.append({"id": cid, "title": c["title"], "score": round(self._score(query, blob),3),
                         "agent_id": c["agent_id"]})
        conv.sort(key=lambda x: -x["score"])
        top = max([mem[0]["score"] if mem else 0, kb[0]["score"] if kb else 0])
        band = "strong" if top >= 0.35 else "mid" if top >= 0.18 else "low"
        return {"memory": [m for m in mem if m["score"] > 0][:limit],
                "knowledge_base": [k for k in kb if k["score"] > 0][:limit],
                "conversation": [c for c in conv if c["score"] > 0][:limit],
                "match_quality": band,
                "agent_hint": "reuse prior fix" if band == "strong" else "no confident prior fix; solve and remember"}
    def memory_search(self, query, agent_id="agent", limit=5):
        self.calls["memory_search"] += 1
        return self.context_search(query, agent_id, limit)["memory"]
    def knowledgebase_search(self, query, agent_id="agent", limit=5):
        self.calls["knowledgebase_search"] += 1
        return self.context_search(query, agent_id, limit)["knowledge_base"]
    # --- write ---
    def conversation_create(self, agent_id, title="", session_id=None):
        self.calls["conversation_create"] += 1
        cid = session_id or f"conv-{uuid.uuid4().hex[:8]}"
        self.conversations.setdefault(cid, {"agent_id": agent_id, "title": title, "messages": []})
        return {"conversation_id": cid}
    def conversation_add_message(self, conversation_id, input, output, agent_id, plan=None, seed=None):
        self.calls["conversation_add_message"] += 1
        c = self.conversations.setdefault(conversation_id, {"agent_id": agent_id, "title": "", "messages": []})
        if seed and any(m.get("seed") == seed for m in c["messages"]):
            return {"message_id": seed, "deduplicated": True}
        c["messages"].append({"input": input, "output": output, "plan": plan or [], "seed": seed})
        self._save()
        return {"message_id": seed or uuid.uuid4().hex[:8]}
    def memory_add(self, text, agent_id, conversation_id=None, metadata=None):
        self.calls["memory_add"] += 1
        mid = f"mem-{uuid.uuid4().hex[:8]}"
        self.memories.append({"id": mid, "text": text, "agent_id": agent_id,
                              "shared": False, "meta": metadata or {}})
        self._save()
        return {"memory_id": mid}
    def memory_promote(self, memory_ids, agent_id):
        self.calls["memory_promote"] += 1
        n = 0
        for m in self.memories:
            if m["id"] in memory_ids and not m["shared"]:
                m["shared"] = True; n += 1
        self._save()
        return {"promoted": n, "note": "now Collective Memory, visible to every datapack member"}
    def knowledge_add(self, title, text):
        kid = f"kb-{uuid.uuid4().hex[:8]}"
        self.knowledge.append({"id": kid, "title": title, "text": text})
        self._save()
        return {"document_id": kid}
    def artifact_put(self, filename, content, agent_id="agent"):
        self.calls["artifact_put"] += 1
        import hashlib
        h = hashlib.sha256(content.encode()).hexdigest()
        self.artifacts[h] = {"filename": filename, "content": content}
        self._save()
        return {"content_hash": h, "filename": filename}
    def usage(self):
        return dict(self.calls)

class MekoMCP:
    """Real Meko Cloud via MCP streamable HTTP (JSON-RPC 2.0)."""
    mode = "meko-cloud-mcp"
    def __init__(self, api_key, datapack_id=None, auth_kind="api-key"):
        self.key, self.datapack_id, self.auth_kind = api_key, datapack_id, auth_kind
        self._id = 0; self._session = None; self.calls = Counter()
        self._rpc("initialize", {"protocolVersion": "2025-03-26",
            "capabilities": {}, "clientInfo": {"name": "never-solve-it-twice", "version": "1.0"}})
        self._notify("notifications/initialized", {})
    def _post(self, payload):
        req = urllib.request.Request(MCP_URL, data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json",
                     "Accept": "application/json, text/event-stream",
                     "Authorization": f"Bearer {self.key}",
                     "User-Agent": "never-solve-it-twice/1.0",
                     **({"Mcp-Session-Id": self._session} if self._session else {})})
        with urllib.request.urlopen(req, timeout=60) as r:
            sid = r.headers.get("Mcp-Session-Id")
            if sid: self._session = sid
            body = r.read().decode()
        # streamable HTTP may answer as SSE
        for line in body.splitlines():
            if line.startswith("data:"):
                return json.loads(line[5:].strip())
        return json.loads(body) if body.strip() else {}
    def _rpc(self, method, params):
        self._id += 1
        out = self._post({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params})
        if "error" in out: raise RuntimeError(f"Meko MCP {method}: {out['error']}")
        return out.get("result", {})
    def _notify(self, method, params):
        self._post({"jsonrpc": "2.0", "method": method, "params": params})
    def _tool(self, name, args):
        self.calls[name] += 1
        if self.datapack_id: args.setdefault("datapack_id", self.datapack_id)
        res = self._rpc("tools/call", {"name": name, "arguments": args})
        texts = [c.get("text", "") for c in res.get("content", []) if c.get("type") == "text"]
        joined = "\n".join(texts)
        try: return json.loads(joined)
        except Exception: return {"raw": joined}
    def context_search(self, query, agent_id="agent", limit=5):
        return self._tool("context_search", {"query": query, "agent_id": agent_id, "limit": limit})
    def memory_search(self, query, agent_id="agent", limit=5):
        return self._tool("memory_search", {"query": query, "agent_id": agent_id, "limit": limit})
    def knowledgebase_search(self, query, agent_id="agent", limit=5):
        return self._tool("knowledgebase_search", {"query": query, "agent_id": agent_id, "limit": limit})
    def conversation_create(self, agent_id, title="", session_id=None):
        a = {"agent_id": agent_id, "title": title}
        if session_id: a["session_id"] = session_id
        return self._tool("conversation_create", a)
    def conversation_add_message(self, conversation_id, input, output, agent_id, plan=None, seed=None):
        a = {"conversation_id": conversation_id, "input": input, "output": output,
             "agent_id": agent_id, "plan": plan or []}
        if seed: a["seed"] = seed
        return self._tool("conversation_add_message", a)
    def memory_add(self, text, agent_id, conversation_id=None, metadata=None):
        a = {"text": text, "agent_id": agent_id}
        if conversation_id: a["conversation_id"] = conversation_id
        if metadata: a["metadata"] = metadata
        return self._tool("memory_add", a)
    def memory_promote(self, memory_ids, agent_id):
        return self._tool("memory_promote", {"memory_ids": memory_ids, "agent_id": agent_id})
    def artifact_put(self, filename, content, agent_id="agent"):
        import base64
        return self._tool("artifact_put", {"filename": filename, "agent_id": agent_id,
            "content_base64": base64.b64encode(content.encode()).decode(),
            "content_type": "text/markdown"})
    def usage(self): return dict(self.calls)

def auth_status():
    """Which plug-in credential is configured — never the value itself."""
    for var, kind in (("MEKO_OAUTH_TOKEN", "oauth"), ("MEKO_ACCESS_TOKEN", "oauth"),
                      ("MEKO_API_KEY", "api-key")):
        if os.environ.get(var, "").strip():
            return {"mode": "meko-cloud-mcp", "auth": kind, "configured": True,
                    "datapack_id_set": bool(os.environ.get("MEKO_DATAPACK_ID"))}
    return {"mode": "local-simulator", "auth": "none", "configured": False,
            "datapack_id_set": bool(os.environ.get("MEKO_DATAPACK_ID")),
            "local_state": os.environ.get("MEKO_LOCAL_STATE") or "in-memory"}

def get_client():
    st = auth_status()
    if st["configured"]:
        var = "MEKO_OAUTH_TOKEN" if os.environ.get("MEKO_OAUTH_TOKEN", "").strip() else \
              "MEKO_ACCESS_TOKEN" if os.environ.get("MEKO_ACCESS_TOKEN", "").strip() else "MEKO_API_KEY"
        return MekoMCP(os.environ[var].strip(),
                       os.environ.get("MEKO_DATAPACK_ID") or None, auth_kind=st["auth"])
    return LocalMeko()
