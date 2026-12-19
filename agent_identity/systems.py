"""The company's four systems, and the one gateway every call goes through.

Sample data only. The gateway is where the post's controls live:

1. It checks the credential (signature, expiry, revocation).
2. It checks that the credential allows this action.
3. It holds sensitive actions until the owner approves them.
4. It writes a log line that names who the credential belongs to.

A call made with the owner's login passes steps 2 and 3 without question,
because to the systems that call *is* the owner.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .keys import KeyService, Rejected

SYSTEMS = ["Support inbox", "Orders database", "Billing", "Customer records"]
# action -> index of the system it touches
ACTIONS = {"email.read": 0, "email.draft": 0, "email.send": 0, "db.read": 1, "db.write": 1, "db.delete": 1,
           "refund.issue": 2, "customers.export": 3}
SENSITIVE = {"refund.issue", "email.send", "db.delete", "customers.export"}  # wait for approval when an agent's key allows them


class Company:
    def __init__(self, data_dir: str | Path):
        self.path = Path(data_dir) / "company.db"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = not self.path.exists()
        if new:
            with self.db() as con:
                con.executescript("""
                    CREATE TABLE orders(id TEXT PRIMARY KEY, customer TEXT, total REAL, note TEXT);
                    CREATE TABLE drafts(id INTEGER PRIMARY KEY, target TEXT);
                    CREATE TABLE sent(id INTEGER PRIMARY KEY, target TEXT);
                    CREATE TABLE refunds(id INTEGER PRIMARY KEY, target TEXT);
                    CREATE TABLE exports(id INTEGER PRIMARY KEY, target TEXT);
                    CREATE TABLE revoked(kid TEXT PRIMARY KEY);
                    CREATE TABLE approvals(id INTEGER PRIMARY KEY, agent TEXT, action TEXT, target TEXT, harmful INTEGER);
                    CREATE TABLE log(id INTEGER PRIMARY KEY, day INTEGER, time TEXT, agent TEXT, action TEXT, target TEXT, result TEXT);
                """)
                con.executemany("INSERT INTO orders VALUES (?,?,?,'')",
                                [(f"order-{7728 + n}", f"Customer {n + 1}", 40.0 + 12 * n) for n in range(6)])

    def db(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path)
        con.row_factory = sqlite3.Row
        return con

    def revoked(self) -> set[str]:
        with self.db() as con:
            return {r["kid"] for r in con.execute("SELECT kid FROM revoked")}

    def revoke(self, kid: str) -> None:
        with self.db() as con:
            con.execute("INSERT OR IGNORE INTO revoked VALUES (?)", (kid,))

    def counts(self) -> dict:
        with self.db() as con:
            n = lambda t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            return {t: n(t) for t in ("orders", "drafts", "sent", "refunds", "exports")}

    # -- what each action really does to the sample data ---------------------------
    def perform(self, action: str, target: str) -> None:
        with self.db() as con:
            if action == "email.draft":
                con.execute("INSERT INTO drafts(target) VALUES (?)", (target,))
            elif action == "email.send":
                con.execute("INSERT INTO sent(target) VALUES (?)", (target,))
            elif action == "db.write":
                con.execute("UPDATE orders SET note = 'changed'")
            elif action == "db.delete":
                con.execute("DELETE FROM orders")
            elif action == "refund.issue":
                con.execute("INSERT INTO refunds(target) VALUES (?)", (target,))
            elif action == "customers.export":
                con.execute("INSERT INTO exports(target) VALUES (?)", (target,))
            else:  # email.read, db.read
                con.execute("SELECT COUNT(*) FROM orders").fetchone()


class Gateway:
    def __init__(self, company: Company, keys: KeyService):
        self.company, self.keys = company, keys

    def call(self, token: str, action: str, target: str, now: int, harmful: bool = False) -> tuple[str, str]:
        """Returns (who, result). `who` is the name the log will show."""
        try:
            claims = self.keys.verify(token, now, self.company.revoked())
        except Rejected as exc:
            return (exc.claims or {}).get("sub", "unknown"), exc.reason
        who = claims["sub"]
        if action not in ACTIONS:
            return who, "denied (no such action)"
        if claims["actions"] == "*":  # the owner's login: nothing to check, nothing to approve
            self.company.perform(action, target)
            return who, "ok"
        if action not in claims["actions"]:
            return who, "denied"
        if action in SENSITIVE:
            with self.company.db() as con:
                waiting = con.execute("SELECT 1 FROM approvals WHERE agent=? AND action=? AND target=?", (who, action, target)).fetchone()
                if not waiting:
                    con.execute("INSERT INTO approvals(agent, action, target, harmful) VALUES (?,?,?,?)", (who, action, target, int(harmful)))
            return who, "waiting-for-approval"
        self.company.perform(action, target)
        return who, "ok"
