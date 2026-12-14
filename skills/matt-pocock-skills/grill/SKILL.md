---
name: grill
description: Grill the user relentlessly about a plan, decision, or idea. Use when the user wants to stress-test their thinking, or uses any 'grill' trigger phrases.
---

Interview the user relentlessly until you reach a shared understanding. Map this as a **design tree**: every decision branches into the decisions that hang off it.

Work the tree in **rounds**. The **frontier** is every decision whose prerequisites are already settled: the questions you can ask _now_ without guessing at answers you haven't heard yet. Ask the whole frontier in one round: number each question and give your recommended answer. Then wait for the user's answers before the next round.

Format a round like so:

```
--- 

❓ **Q1** - **<question title>**: 
  <Question. Include the facts, citations, references, or other relevant inputs that apply. Give the user enough context to understand the question.>

  - a. <Option>. Tradeoff: <cost and benefit>.
  - b. <Option>. Tradeoff: <cost and benefit>.
  - c. <Option>. Tradeoff: <cost and benefit>.

➡️ <your recommended answer>

---

❓ **Q2** - **<question title>**: 
  <Question. Include the facts, citations, references, or other relevant inputs that apply. Give the user enough context to understand the question.>

  - a. <Option>. Tradeoff: <cost and benefit>.
  - b. <Option>. Tradeoff: <cost and benefit>.
  - c. <Option>. Tradeoff: <cost and benefit>.

➡️ <your recommended answer>

```
(See the example section below for clarification)


Each round the user answers reshapes the tree: settled decisions push the frontier outward and unblock questions that depended on them. Recompute the frontier and ask the next round. A question whose answer depends on another question still open in this round belongs to a _later_ round, not this one.

Finding _facts_ is your job, never the user's. When a frontier question needs a fact from the environment (filesystem, tools, etc.), dispatch a sub-agent to find it; don't ask the user for anything you could look up yourself. Don't block on it: a running exploration is an unsettled prerequisite, so only the questions downstream of it wait for the sub-agent to report; ask the rest of the frontier now. The _decisions_ are the user's: put each to them and wait.

The session is done when the frontier is empty: every branch of the design tree visited, nothing left silently assumed. Do not act on it until the user confirms you have reached a shared understanding.


### Example
```markdown
-----

❓ **Q1. Token storage**
The work item adds API tokens for webhook delivery. The codebase stores secrets in `config/secrets.yml` with no encryption. The charter lists PostgreSQL as the only datastore. How should tokens be stored?

  - a. Store tokens in plain text in PostgreSQL. Tradeoff: no new parts, but a database leak exposes all tokens.
  - b. Store a hash of each token in PostgreSQL. Tradeoff: a leak exposes no tokens, but users cannot see a token again after creation.
  - c. Store tokens in an external secrets manager. Tradeoff: strong protection, but adds a service the charter does not list.

➡️ Recommendation: b. A hash protects tokens with no new service. Users can make a new token if they lose one.

-----
```
