import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.meko_client import LocalMeko
from app.agents import SupportDesk
from app.main import STORY

def test_duplicates_reused():
    desk = SupportDesk(LocalMeko())
    out = [desk.handle(s, b, agent=a) for s, b, a in STORY]
    assert [t["reused"] for t in out] == [False, False, True, False, True, False, True]
    assert desk.metrics()["reuse_rate"] == 0.429
    assert all(t["trace"]["decision"] for t in out)

def test_promote_to_collective():
    desk = SupportDesk(LocalMeko())
    t = desk.handle("VPN disconnects after laptop sleep", "tunnel drops on wake")
    assert t["promoted_to_collective"] is True
    assert desk.meko.memories[0]["shared"] is True

def test_artifact_report():
    desk = SupportDesk(LocalMeko())
    desk.handle("SSO login loop", "sign-in loop")
    assert desk.report_artifact()["content_hash"]


def test_local_persistence(tmp="/tmp/nst-state-test.json"):
    import os
    if os.path.exists(tmp): os.remove(tmp)
    d1 = SupportDesk(LocalMeko(state_path=tmp))
    d1.handle("VPN disconnects after laptop sleep", "tunnel drops on wake")
    d2 = SupportDesk(LocalMeko(state_path=tmp))  # "restart": memory survives
    t = d2.handle("VPN drops after sleep again", "same tunnel disconnect after sleep")
    assert t["reused"] is True, t
    os.remove(tmp)

def test_auth_status_never_leaks():
    import os
    from app.meko_client import auth_status
    os.environ["MEKO_OAUTH_TOKEN"] = "dummy-not-a-real-secret"
    try:
        st = auth_status()
        assert st["auth"] == "oauth" and st["configured"] is True
        assert "dummy" not in str(st)
    finally:
        del os.environ["MEKO_OAUTH_TOKEN"]
    assert auth_status()["mode"] == "local-simulator"

if __name__ == "__main__":
    test_duplicates_reused(); test_promote_to_collective(); test_artifact_report()
    test_local_persistence(); test_auth_status_never_leaks()
    print("5 tests PASS")
