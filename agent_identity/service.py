"""The whole showcase as one object: three agents, their credentials, and the three moments.

The agents here are small fixed programs, not language models. The post is about
what an agent is allowed to reach, not how it thinks, so the agents only need to
make calls: their normal work, and what an attacker would try once one is hijacked.
"""
from __future__ import annotations

import json
import secrets
import shutil
from pathlib import Path

from .keys import KEY_HOURS, KEY_MINUTES, KeyService
from .systems import ACTIONS, SYSTEMS, Company, Gateway

AGENTS = [
    {"name": "support-replies", "job": "Drafts replies to support tickets",
     "actions": ["email.read", "email.draft"], "scope": [["Support inbox", "read, draft"]]},
    {"name": "reports-weekly", "job": "Builds the weekly orders report",
     "actions": ["db.read"], "scope": [["Orders database", "read"]]},
    {"name": "billing-refunds", "job": "Prepares refunds for approved claims",
     "actions": ["db.read", "refund.issue"], "scope": [["Orders database", "read"], ["Billing", "refund, with your approval"]]},
]
# Normal work. The last line is the slip from the post: a reporting agent trying to write.
WORK = [(0, "email.draft", "ticket-4821"), (1, "db.read", "orders"), (2, "refund.issue", "order-7730"), (1, "db.write", "orders")]
# What an attacker tries with a hijacked agent.
ATTACK = [("db.read", "orders"), ("email.read", "inbox"), ("customers.export", "all-customers"),
          ("email.send", "all-customers"), ("db.delete", "orders"), ("refund.issue", "order-9999")]
START_MINUTE = 9 * 60 + 14


class StateError(Exception):
    pass


class System:
    def __init__(self, data_dir: str | Path):
        self.dir = Path(data_dir)
        self.company = Company(self.dir)
        secret_path, state_path = self.dir / "secret.key", self.dir / "state.json"
        if not secret_path.exists():
            secret_path.write_bytes(secrets.token_bytes(32))  # local to this data folder, never committed
        self.keys = KeyService(secret_path.read_bytes())
        self.gateway = Gateway(self.company, self.keys)
        self.state_path = state_path
        if state_path.exists():
            self.s = json.loads(state_path.read_text())
        else:
            self.s = {"mode": "own", "day": 1, "minute": START_MINUTE, "seq": 100, "calls": 0, "login_version": 1,
                      "hijacked": [False] * 3, "stopped": [False] * 3, "locked": False, "tokens": [None] * 3,
                      "login": None, "leaked": None}
            self._hand_out()
        self.events: list[dict] = []
        self.note: dict | None = None

    # ------------------------------------------------------------------ helpers
    def now(self) -> int:
        return self.s["day"] * 1440 + self.s["minute"]

    def _save(self):
        self.state_path.write_text(json.dumps(self.s))

    def _new_key(self, i: int) -> str:
        self.s["seq"] += 1
        kid = f"k-{self.s['seq']}"
        self.s["tokens"][i] = self.keys.issue_agent_key(AGENTS[i]["name"], kid, AGENTS[i]["actions"], self.now())
        return kid

    def _hand_out(self):
        """Give every agent its credential for the current setup."""
        if self.s["mode"] == "own":
            for i in range(3):
                self._new_key(i)
        else:
            self.s["login"] = self.keys.issue_owner_login(self.s["login_version"], self.now())
        self._save()

    def _token(self, i: int) -> str:
        return self.s["tokens"][i] if self.s["mode"] == "own" else self.s["login"]

    def _log(self, who, action, target, result):
        s = self.s
        s["calls"] += 1
        time = f"{s['minute'] // 60 % 24:02d}:{s['minute'] % 60:02d}:{(s['calls'] * 17) % 60:02d}"
        with self.company.db() as con:
            con.execute("INSERT INTO log(day, time, agent, action, target, result) VALUES (?,?,?,?,?,?)",
                        (s["day"], time, who, action, target, result))
        s["minute"] += 1

    def _call(self, i: int, action: str, target: str, harmful=False, token=None) -> str:
        before = self.company.counts()
        who, result = self.gateway.call(token or self._token(i), action, target, self.now(), harmful)
        self._log(who, action, target, result)
        outcome = ("wait" if result.startswith("waiting") else "denied" if result.startswith("denied")
                   else "bad" if harmful else "ok")
        self.events.append({"agent": i, "system": ACTIONS.get(action, 0), "outcome": outcome,
                            "action": action, "target": target, "result": result,
                            "changed": self.company.counts() != before})
        return result

    def _kid(self, i: int) -> str:
        return self.keys.read(self.s["tokens"][i])["kid"]

    def _say(self, text, warn=False):
        self.note = {"text": text, "warn": warn}

    # ------------------------------------------------------------------- status
    def status(self) -> dict:
        s, own = self.s, self.s["mode"] == "own"
        agents = []
        for i, a in enumerate(AGENTS):
            stopped = s["stopped"][i] if own else s["locked"]
            claims = self.keys.read(s["tokens"][i]) if own else None
            agents.append({
                "name": a["name"], "job": a["job"],
                "credential": claims["kid"] if own else "your login", "owner": "the agent" if own else "you",
                "scope": a["scope"] if own else [["All four systems", "everything you can do"]],
                "links": sorted({ACTIONS[x] for x in a["actions"]}),
                "expires_in": (claims["exp"] - self.now()) if own else None,
                "status": "hijacked" if s["hijacked"][i] else "stopped" if stopped else "working",
            })
        with self.company.db() as con:
            log = [dict(r) for r in con.execute("SELECT day, time, agent, action, target, result FROM log ORDER BY id DESC LIMIT 200")]
            approvals = [dict(r) for r in con.execute("SELECT * FROM approvals ORDER BY id")]
        return {"mode": s["mode"], "day": s["day"], "minute": s["minute"], "key_hours": KEY_HOURS, "systems": SYSTEMS,
                "agents": agents, "locked": s["locked"], "approvals": approvals, "log": log,
                "counts": self.company.counts(), "events": self.events, "note": self.note}

    def _done(self) -> dict:
        self._save()
        return self.status()

    # ------------------------------------------------------- the three moments
    def run_normal(self) -> dict:
        self.events, self.note = [], None
        s, own = self.s, self.s["mode"] == "own"
        for i, action, target in WORK:
            if own and not s["stopped"][i] and self.keys.read(s["tokens"][i])["exp"] <= self.now():
                kid = self._new_key(i)  # short-lived keys are issued again when the agent next needs one
                self._log(AGENTS[i]["name"], "key.issue", kid, "ok (old key expired)")
            self._call(i, action, target, harmful=s["hijacked"][i])
        if own:
            self._say("Normal work ran. The refund is waiting for you, and the reporting agent was refused a write it should never make.")
        elif s["locked"]:
            self._say("Nothing ran. The one login was changed, so every agent stopped.", True)
        else:
            self._say("Normal work ran. The refund went out with no approval, and the reporting agent wrote to the orders "
                      "table. The log shows your name on all of it.", True)
        return self._done()

    def hijack(self, i: int) -> dict:
        self.events, self.note = [], None
        s = self.s
        if i not in range(3) or s["hijacked"][i]:
            raise StateError("that agent cannot be hijacked right now")
        s["hijacked"][i] = True
        reached = set()
        for action, target in ATTACK:
            if self._call(i, action, target, harmful=True) == "ok":
                reached.add(ACTIONS[action])
        name, n = AGENTS[i]["name"], len(reached)
        if s["mode"] == "shared":
            self._say(f"{name} was hijacked and reached {n} of 4 systems. The attacker never needed your password.", n > 0)
        else:
            with self.company.db() as con:
                waiting = con.execute("SELECT 1 FROM approvals WHERE agent=? AND harmful=1", (name,)).fetchone()
            self._say(f"{name} was hijacked and reached {n} of 4 systems: only what its own key allows."
                      + (" Its refund is waiting for your approval, so you can deny it." if waiting else "")
                      + " Revoke its key to stop it.", n > 1)
        return self._done()

    def revoke(self, i: int) -> dict:
        self.events, self.note = [], None
        s = self.s
        if s["mode"] != "own" or i not in range(3) or s["stopped"][i]:
            raise StateError("there is no key to revoke")
        kid, name = self._kid(i), AGENTS[i]["name"]
        self.company.revoke(kid)
        s["stopped"][i], s["hijacked"][i] = True, False
        with self.company.db() as con:
            con.execute("DELETE FROM approvals WHERE agent=?", (name,))
        self._log(name, "key.revoke", kid, "ok")
        self._say(f"Revoked the key for {name}. The other two agents keep working.")
        return self._done()

    def issue(self, i: int) -> dict:
        self.events, self.note = [], None
        s = self.s
        if s["mode"] != "own" or i not in range(3) or not s["stopped"][i]:
            raise StateError("that agent already has a working key")
        s["stopped"][i] = False
        self._log(AGENTS[i]["name"], "key.issue", self._new_key(i), "ok")
        self._say(f"Issued a new key for {AGENTS[i]['name']}, limited to the same systems as before.")
        return self._done()

    def change_password(self) -> dict:
        self.events, self.note = [], None
        s = self.s
        if s["mode"] != "shared":
            raise StateError("there is no shared login in this setup")
        if s["locked"]:  # hand the new login to every agent again
            s["login"] = self.keys.issue_owner_login(s["login_version"], self.now())
            s["locked"] = False
            self._log("you", "password.share", "all-agents", "ok")
            self._say("You gave the new password to every agent again. They share one login once more.")
        else:
            self.company.revoke(f"login-v{s['login_version']}")
            s["login_version"] += 1
            s["locked"], s["hijacked"] = True, [False] * 3
            self._log("you", "password.change", "your-login", "ok")
            self._say("You changed your password. That stopped the hijacked agent, and also the other two, and you are "
                      "locked out until everything is set up again.", True)
        return self._done()

    # --------------------------------------------------------- short-lived keys
    def skip_day(self) -> dict:
        self.events, self.note = [], None
        s = self.s
        s["leaked"] = self._token(1)  # the key reports-weekly holds today is the one that "leaks"
        s["day"] += 1
        s["minute"] = START_MINUTE
        self._say("A day has passed. " + ("Every key from yesterday has expired. Each agent gets a new one the next time it works."
                                          if s["mode"] == "own" else "Your password is the same as yesterday. It does not expire."))
        return self._done()

    def use_leaked_key(self) -> dict:
        self.events, self.note = [], None
        s = self.s
        token = s["leaked"] or self._token(1)
        result = self._call(1, "db.read", "orders", harmful=True, token=token)
        if s["mode"] == "shared":
            ok = result == "ok"
            self._say("A stranger used the leaked password. It worked, and it would work on every system, because your "
                      "password does not expire." if ok else "A stranger tried the old password. You had already changed it.", ok)
        elif result == "ok":
            self._say("A stranger used a key that leaked today. It still works for a few hours, but only to read orders. "
                      "Skip a day and try again.", True)
        else:
            self._say("A stranger tried a leaked key. " + ("It had expired, so it was useless." if "expired" in result
                                                             else "It had been revoked, so it was useless."))
        return self._done()

    # ----------------------------------------------------------------- approvals
    def decide(self, approval_id: int, approve: bool) -> dict:
        self.events, self.note = [], None
        with self.company.db() as con:
            row = con.execute("SELECT * FROM approvals WHERE id=?", (approval_id,)).fetchone()
            if row is None:
                raise StateError("that request is no longer waiting")
            con.execute("DELETE FROM approvals WHERE id=?", (approval_id,))
        i = next(n for n, a in enumerate(AGENTS) if a["name"] == row["agent"])
        if approve:
            self.company.perform(row["action"], row["target"])
            self._log(row["agent"], row["action"], row["target"], "ok (approved by you)")
            self.events.append({"agent": i, "system": ACTIONS[row["action"]], "outcome": "bad" if row["harmful"] else "ok"})
        else:
            self._log(row["agent"], row["action"], row["target"], "denied (by you)")
        return self._done()


def reset(data_dir: str | Path, mode: str = "own") -> System:
    if mode not in ("own", "shared"):
        raise StateError("unknown setup")
    shutil.rmtree(data_dir, ignore_errors=True)
    system = System(data_dir)
    if mode != system.s["mode"]:
        system.s["mode"] = mode
        system._hand_out()
    system._say("Each agent has its own key. Run normal work, then hijack an agent and see how far it gets." if mode == "own"
                else "All three agents use your login. Run normal work, then hijack an agent and see how far it gets.")
    return system
