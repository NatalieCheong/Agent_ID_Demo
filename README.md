# Agent Identity: one identity for each agent

A working showcase of what changes when an AI agent stops borrowing your login and gets an identity of its own.
It is the companion project to the blog post
[Your AI agent should not be logged in as you.](https://www.nataliecheong.com/blog/agent-own-identity)

**[Try the live demo](https://nataliecheong.github.io/Agent_ID_Demo/)** in your browser. It runs as a scripted demo; the real keys, checks, approvals and log run when you start the Python server.

![Three agents in a 3D view. With its own key, a hijacked agent reaches one system and is stopped by revoking that key. On a shared login, the same hijacked agent reaches all four systems, and changing the password stops every agent.](docs/demo.gif)

The recording runs the same three moments in both setups:

1. **One identity each.** Normal work runs. One agent is hijacked and reaches only what its own key allows. Its key is revoked, and the other two agents keep working.
2. **Shared login.** Normal work runs with no checks. The same agent is hijacked and reaches all four systems. Changing the password stops every agent.

The company, its agents and all figures are sample data.

## The idea

The quickest way to get an agent working is to give it your own access. The cost comes later, when something
goes wrong and you need to answer three questions:

| Question | Shared login | One identity each |
|---|---|---|
| Which agent did this? | The log says you did | The log names the agent |
| What could it reach? | Everything you can | Only what its task needs |
| Can I stop only this one? | No. Stopping it stops everything on that login | Yes. Revoke its key and the rest keep working |

![How a call is handled. An agent makes a call with its own key, which allows only its actions and expires in eight hours. The gateway checks the key and the action, and holds sensitive actions until you approve or deny them. Allowed calls reach the company systems. Every call is written to a log that names the agent.](docs/diagram.png)

## What the system does

Three agents work for a sample company with four systems:

| Agent | Its task | What its own key allows |
|---|---|---|
| `support-replies` | Drafts replies to support tickets | Support inbox: read, draft |
| `reports-weekly` | Builds the weekly orders report | Orders database: read |
| `billing-refunds` | Prepares refunds for approved claims | Orders database: read. Billing: refund, with your approval |

No agent's task needs the fourth system, customer records, so no key reaches it.

Every call goes through one gateway, which applies the post's controls:

- **Its own key.** Each key is a signed token that names the agent and lists its actions. The gateway checks the signature on every call, so a key cannot be edited to allow more.
- **Keys that expire.** A key lasts eight hours. The agent is issued a new one the next time it works. A key that leaks after it has expired is refused.
- **Approval before sensitive actions.** A refund waits in a queue until you approve or deny it.
- **A log for each agent.** Every call is logged with the agent, the action, the target and the result:

```
09:14:17  agent=support-replies  action=email.draft   target=ticket-4821  result=ok
09:15:34  agent=reports-weekly   action=db.read       target=orders       result=ok
09:16:51  agent=billing-refunds  action=refund.issue  target=order-7730   result=waiting-for-approval
09:17:08  agent=reports-weekly   action=db.write      target=orders       result=denied
```

On the shared login, all three agents present your login instead. The gateway accepts every action, asks for no
approval, and writes `agent=you` on every line.

## The screen

![The system screen: the three moments to try, the 3D view, the approval queue, the three questions, the inventory and the log.](docs/screenshot.png)

- **How the agents sign in.** Switch between the shared login and one identity each.
- **Three moments to try.** Run normal work, skip ahead one day, and use a leaked key.
- **3D view.** Agents on the left, keys in the middle, systems on the right. Normal calls are cyan; calls from a hijacked agent or a stranger are pink. Drag to rotate.
- **Waiting for your approval.** Sensitive actions stop here until you decide.
- **Three questions.** The post's three questions, answered for the current setup.
- **Inventory.** Every agent, the credential it uses, who owns it, what it can reach and when the key expires. You can hijack an agent or revoke its key from here.
- **Log.** Every call, with a filter per agent.

## Run it

Python 3.10 or later. The server uses only the standard library, and there is nothing to install.

```bash
git clone https://github.com/NatalieCheong/Agent_ID_Demo.git
cd Agent_ID_Demo
python -m agent_identity.server
```

Open http://127.0.0.1:8000.

The `docs/` folder also works as a static site with no backend, which is how the
[live demo](https://nataliecheong.github.io/Agent_ID_Demo/) is served. In that case the page says so and follows a
script in the browser.

## Tests

```bash
pip install pytest
python -m pytest
```

The tests are the post's claims, each written for both setups:

- On a shared login the log says you did everything. With own keys it names each agent.
- The reporting agent cannot write to orders with its own key, and can on a shared login.
- A hijacked agent on a shared login deletes, sends, refunds and exports. With its own key it changes nothing outside its task.
- Revoking one key leaves the other agents working. Changing a shared password stops everyone.
- A key expires by itself and is issued again. A key leaked yesterday is useless. A leaked password still works.
- A key cannot be edited to allow more.
- A refund waits for approval, a denied refund never happens, and a shared login has no approval step.

## Where things are

| Path | What it holds |
|---|---|
| `agent_identity/keys.py` | Issuing and checking keys: signature, expiry, revocation |
| `agent_identity/systems.py` | The four sample systems and the gateway every call passes through |
| `agent_identity/service.py` | The three agents, their work, and the three moments |
| `agent_identity/server.py` | The web server and JSON API |
| `docs/` | The front end, including the 3D view in `scene.js` |
| `tests/` | The tests |

## What is real and what is simulated

- The keys, signature checks, expiry, revocation, permission checks, approval queue and log are real code that runs on every call.
- The agents are small fixed programs, not language models. The post is about what an agent may reach, so each agent only needs to make calls: its normal work, and what an attacker would try once it is hijacked.
- "Hijacked" is a switch in the demo. It makes the agent attempt a fixed list of harmful calls; it does not model how an attack happens.
- The company and its four systems are sample data in a local SQLite file.
- The clock is simulated, so "skip ahead one day" works at once.
- The signing secret is a random value created in the local `data/` folder. A production system would keep it in a secrets manager and would usually use an identity provider instead of home-made tokens.
- The 3D view is drawn on a plain canvas with a hand-written projection. It uses no 3D library.
- This is a personal showcase of one idea. It is not a product.

## Licence

Released under the [MIT License](LICENSE).
