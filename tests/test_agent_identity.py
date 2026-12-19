"""The post's claims, as tests. Each one compares a shared login with one identity per agent."""
import pytest

from agent_identity.keys import KEY_MINUTES, KeyService, Rejected
from agent_identity.service import AGENTS, StateError, reset

PROTECTED = ("orders", "sent", "refunds", "exports")


def results(status, agent=None):
    return [(l["agent"], l["action"], l["result"]) for l in status["log"] if agent in (None, l["agent"])]


# ---- Which agent did this? ------------------------------------------------------
def test_shared_login_logs_everything_under_your_name(tmp_path):
    log = reset(tmp_path, "shared").run_normal()["log"]
    assert {l["agent"] for l in log} == {"you"}


def test_own_identity_logs_name_the_agent(tmp_path):
    log = reset(tmp_path, "own").run_normal()["log"]
    assert {l["agent"] for l in log} == {a["name"] for a in AGENTS}


# ---- What could it reach? ---------------------------------------------------------
def test_reporting_agent_cannot_write_with_its_own_key(tmp_path):
    s = reset(tmp_path, "own")
    assert ("reports-weekly", "db.write", "denied") in results(s.run_normal())
    assert s.company.db().execute("SELECT COUNT(*) FROM orders WHERE note='changed'").fetchone()[0] == 0


def test_reporting_agent_can_write_on_a_shared_login(tmp_path):
    s = reset(tmp_path, "shared")
    assert ("you", "db.write", "ok") in results(s.run_normal())
    assert s.company.db().execute("SELECT COUNT(*) FROM orders WHERE note='changed'").fetchone()[0] == 6


@pytest.mark.parametrize("agent", range(3))
def test_hijacked_agent_on_a_shared_login_reaches_everything(tmp_path, agent):
    s = reset(tmp_path, "shared")
    s.hijack(agent)
    c = s.company.counts()
    assert c["orders"] == 0 and c["sent"] == 1 and c["refunds"] == 1 and c["exports"] == 1


@pytest.mark.parametrize("agent", range(3))
def test_hijacked_agent_with_its_own_key_changes_nothing_outside_its_task(tmp_path, agent):
    s = reset(tmp_path, "own")
    before = {k: s.company.counts()[k] for k in PROTECTED}
    status = s.hijack(agent)
    assert {k: s.company.counts()[k] for k in PROTECTED} == before  # nothing deleted, sent, refunded or exported
    reached = {e["system"] for e in status["events"] if e["result"] == "ok"}
    assert reached <= set(status["agents"][agent]["links"]) and len(reached) == 1


# ---- Can I stop only this one? ------------------------------------------------------
def test_revoking_one_key_leaves_the_other_agents_working(tmp_path):
    s = reset(tmp_path, "own")
    s.hijack(1)
    s.revoke(1)
    status = s.run_normal()
    assert [a["status"] for a in status["agents"]] == ["working", "stopped", "working"]
    assert ("support-replies", "email.draft", "ok") in results(status)
    assert ("reports-weekly", "db.read", "denied (key revoked)") in results(status)


def test_stopping_a_shared_login_stops_everyone(tmp_path):
    s = reset(tmp_path, "shared")
    s.hijack(1)
    s.change_password()
    status = s.run_normal()
    assert status["locked"] and all(a["status"] == "stopped" for a in status["agents"])
    assert all(e["result"].startswith("denied") for e in status["events"])
    with pytest.raises(StateError):
        s.revoke(1)  # there is no single agent's key to revoke


# ---- Keys that expire ---------------------------------------------------------------
def test_a_key_expires_by_itself_and_is_issued_again(tmp_path):
    s = reset(tmp_path, "own")
    old = [a["credential"] for a in s.status()["agents"]]
    s.skip_day()
    assert all(a["expires_in"] < 0 for a in s.status()["agents"])
    status = s.run_normal()
    assert [a["credential"] for a in status["agents"]] != old
    assert ("support-replies", "key.issue", "ok (old key expired)") in results(status)


def test_a_key_leaked_yesterday_is_useless(tmp_path):
    s = reset(tmp_path, "own")
    s.skip_day()
    assert s.use_leaked_key()["events"][0]["result"] == "denied (key expired)"


def test_a_leaked_password_still_works_the_next_day(tmp_path):
    s = reset(tmp_path, "shared")
    s.skip_day()
    assert s.use_leaked_key()["events"][0]["result"] == "ok"


def test_a_key_cannot_be_edited_to_allow_more(tmp_path):
    keys = KeyService(b"secret")
    token = keys.issue_agent_key("reports-weekly", "k-1", ["db.read"], now=0)
    forged = keys._token({"sub": "reports-weekly", "kid": "k-1", "actions": "*", "iat": 0, "exp": None}).split(".")[0]
    with pytest.raises(Rejected):
        keys.verify(forged + "." + token.split(".")[1], 0, set())
    with pytest.raises(Rejected):
        KeyService(b"another secret").verify(token, 0, set())
    assert keys.verify(token, KEY_MINUTES - 1, set())["sub"] == "reports-weekly"
    with pytest.raises(Rejected):
        keys.verify(token, KEY_MINUTES, set())


# ---- Approval before sensitive actions -------------------------------------------------
def test_a_refund_waits_for_approval(tmp_path):
    s = reset(tmp_path, "own")
    status = s.run_normal()
    assert ("billing-refunds", "refund.issue", "waiting-for-approval") in results(status)
    assert s.company.counts()["refunds"] == 0 and len(status["approvals"]) == 1
    assert len(s.run_normal()["approvals"]) == 1  # the same request does not queue twice
    s.decide(status["approvals"][0]["id"], True)
    assert s.company.counts()["refunds"] == 1 and not s.status()["approvals"]


def test_a_denied_refund_never_happens(tmp_path):
    s = reset(tmp_path, "own")
    status = s.hijack(2)  # the hijacked billing agent asks for a refund it should not make
    request = next(a for a in status["approvals"] if a["harmful"])
    s.decide(request["id"], False)
    assert s.company.counts()["refunds"] == 0
    assert ("billing-refunds", "refund.issue", "denied (by you)") in results(s.status())


def test_a_shared_login_has_no_approval_step(tmp_path):
    s = reset(tmp_path, "shared")
    status = s.run_normal()
    assert s.company.counts()["refunds"] == 1 and not status["approvals"]


# ---- Start with an inventory ------------------------------------------------------------
def test_inventory_shows_who_owns_each_credential(tmp_path):
    assert {a["owner"] for a in reset(tmp_path, "shared").status()["agents"]} == {"you"}
    own = reset(tmp_path, "own").status()["agents"]
    assert {a["owner"] for a in own} == {"the agent"} and len({a["credential"] for a in own}) == 3
