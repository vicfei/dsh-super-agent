# A LangGraph agent as a dsh worker

> Verified example: `examples/langgraph-worker/` · e2e suite: `tests/langgraph-worker.test.ts`
> (CI job `langgraph-example`) · verified live 2026-11-25 with langgraph 1.2.24.

dsh's worker contract is deliberately boring: **any shell command**. It receives the ticket
context through environment variables and a rendered prompt file, and returns work through
stdout, exit codes, and optional one-way files. No SDK, no framework coupling — which means
a LangGraph-built agent joins a ticket with a ~40-line wrapper, and dsh gains a governed,
auditable shell around the graph.

## The layers (and why they compose instead of compete)

| Layer | Answers | Examples |
|---|---|---|
| Orchestration framework | how one agent's internal control flow is structured | **LangGraph**, OpenAI Agents SDK |
| Runtime / harness | where the agent process runs, who owns its lifecycle | LangGraph Platform, Claude Code, codex |
| Delegation-edge protocols | how agents (and people) hand work to each other | A2A (dsh v2.0), ACP, MCP (agent↔tool) |
| Governance | who may delegate what, and where the evidence lives | **dsh**: admission table, tickets, hash-chained ledger |

LangGraph solves the *intra*-graph problem; dsh governs the *inter*-agent edge. A LangGraph
node doing sub-work natively is a bare in-process call; the same intent through
`.dsh/delegate.md` opens a **gated child ticket** (caps, depth limit, inherited admission,
one ledger row per delegation — and with `node:` it rides A2A to another machine).

## Architecture

```
 Sources (GitHub / IM / timer / A2A remote agent)
        │
        ▼
  Gate (admission table: explicit / inferred / observe-shadow)
        │
        ▼
  Engine — ticket lifecycle · hash-chained ledger
        │ claim → worktree prep → render DSH_PROMPT.md → inject DSH_* env
        ▼
  Sandboxed subprocess: sh -c "python3 lg_worker.py"      ← executor.json "command"
   ┌──────────────── LangGraph worker (examples/langgraph-worker) ───────────────┐
   │ read $DSH_PROMPT_FILE → StateGraph.invoke()                                  │
   │   plan ─► draft ─► review ─(conditional edge)─► redraft / finish / ask_person│
   │   SqliteSaver(thread_id = $DSH_TICKET): graph state persists per ticket      │
   │ stdout = report · exit 0 = done                                              │
   └───────┬────────────────┬──────────────────────┬─────────────────────────────┘
           ▼                ▼                      ▼
      stdout report   $DSH_APPROVAL_FILE      $DSH_USAGE_FILE / $DSH_DELEGATE_FILE
      (back to the    (interrupt() analogue:  (voluntary usage · gated sub-work,
       thread)         parks needs-person)     optionally node-routed over A2A)
```

## The mapping that makes it click

| LangGraph side | dsh side | Effect |
|---|---|---|
| `invoke(state)` input | `$DSH_PROMPT_FILE` | ticket context (request + rules + memory) enters the graph |
| final state | stdout → thread reply | the report lands back on GitHub / IM / the A2A caller |
| `interrupt()` / human-in-the-loop | `$DSH_APPROVAL_FILE` → needs-person | the graph stops; a person's approval requeues the worker, which resumes from its checkpoint |
| checkpointer `thread_id` | `$DSH_TICKET` | one ticket, one graph thread — resume semantics align by construction |
| multi-agent subgraphs | `$DSH_DELEGATE_FILE` → child tickets | delegation goes through a gate and lands on the ledger (vs a bare subprocess) |
| token usage | `$DSH_USAGE_FILE` | voluntary self-report feeding the budget gates |

## Run it

```sh
python3 -m pip install -r examples/langgraph-worker/requirements.txt   # pure-python, no models
DSH_LANGGRAPH_PYTHON=python3 npx vitest run tests/langgraph-worker.test.ts   # the e2e proof
```

The example graph is a deterministic distiller (plan → draft → review with a retry edge) so
CI can assert it; swap the node bodies for LLM calls and nothing on the dsh side changes.
The `"verbose"` marker in a task makes pass one over-write on purpose — so the suite can
prove the review → redraft conditional edge actually loops. A task containing an outward
verb (`publish`, `release`, `delete`, …) routes to `ask_person`: the worker writes the
approval request and stops; the ticket parks needs-person until a person decides.

## What dsh adds around the graph

Admission (who/what may trigger it), the trust ladder (observe shadows → auto rungs),
per-ticket worktree isolation and sandboxing, budget and milestone gates, deliver gating
(PR only when a person promotes), and one hash-chained ledger row for every transition.
None of that lives in the graph — which is exactly the point.
