#!/usr/bin/env python3
# A LangGraph-built agent as a dsh worker CLI — the "any CLI is a worker" contract, proven.
#
# The graph is a deterministic distiller (no LLM, no network): plan → draft → review with a
# conditional retry edge — enough StateGraph to be honestly "a LangGraph agent", runnable in
# CI. Swap the node bodies for LLM calls and nothing about the dsh side changes.
#
# The dsh contract (executor README section + examples/policy.json):
#   reads   $DSH_PROMPT_FILE   the rendered ticket context (request + rules + memory)
#   writes  stdout             the report — posted back to the ticket's thread
#           $DSH_APPROVAL_FILE ask a person (the interrupt() analogue: stop, park, wait)
#           $DSH_USAGE_FILE    self-reported usage (feeds budget gates; never checked for truth)
#   exits   0 done · non-zero failed/not-done
# Graph state persists per ticket via SqliteSaver(thread_id=$DSH_TICKET) — one ticket, one
# graph thread; a person-approved requeue is the natural place to resume from checkpoints.

import json
import os
import re
import sys
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

D = os.environ.get("DSH_DIR") or os.getcwd()
PROMPT_FILE = os.environ.get("DSH_PROMPT_FILE") or os.path.join(D, "DSH_PROMPT.md")
TICKET = os.environ.get("DSH_TICKET") or "0"

# Phrases that mean "this step needs a person's permission" — the approval-file mapping of
# LangGraph's interrupt(): informative, never authoritative; the engine owns the transition.
NEEDS_PERSON = ("publish", "release", "delete", "drop", "发布", "删除")
BULLET_CAP = 72


class DistillState(TypedDict, total=False):
    task: str
    topic: str
    blocked: str
    draft: list
    revisions: int
    review_ok: bool
    answer: str


def read_task() -> str:
    text = open(PROMPT_FILE, encoding="utf-8", errors="replace").read()
    m = re.search(r"^## Request\s*\n+(.*)", text, re.S | re.M)  # the section renderPrompt writes
    return (m.group(1) if m else text).strip()


def plan(state: DistillState) -> DistillState:
    task = state["task"]
    hit = next((w for w in NEEDS_PERSON if w in task.lower()), None)
    if hit:
        return {**state, "blocked": hit}
    topic = next((ln.strip() for ln in task.splitlines() if ln.strip()), task[:60])
    return {**state, "topic": topic}


def draft(state: DistillState) -> DistillState:
    # The FIRST pass deliberately over-writes when the task says "verbose" — it makes the
    # review → redraft loop observable in a deterministic, CI-checkable way. Pass two drafts
    # tight bullets, so the loop always converges.
    verbose = state.get("revisions", 0) == 0 and "verbose" in state["task"].lower()
    lines = [ln.strip(" -*") for ln in state["task"].splitlines() if ln.strip(" -*")][:3]
    if not lines:
        lines = [state.get("topic", "the request")]
    if verbose:
        lines = [f"{ln} — with supporting context appended to exercise the reviewer" for ln in lines]
    else:
        lines = [ln[: BULLET_CAP - 1] + "…" if len(ln) > BULLET_CAP else ln for ln in lines]
    return {**state, "draft": lines, "revisions": state.get("revisions", 0) + 1}


def review(state: DistillState) -> DistillState:
    ok = bool(state.get("draft")) and all(len(b) <= BULLET_CAP for b in state["draft"])
    return {**state, "review_ok": ok}


def gate(state: DistillState) -> str:
    if state.get("blocked"):
        return "ask_person"
    if state.get("review_ok"):
        return "finish"
    return "redraft" if state.get("revisions", 0) < 2 else "finish"  # safety cap: report as-is


def finish(state: DistillState) -> DistillState:
    bullets = "\n".join(f"- {b}" for b in state.get("draft", []))
    answer = f"done — distilled notes for: {state.get('topic', '?')}\n{bullets}\nSUMMARY: {len(state.get('draft', []))} bullet(s), {state.get('revisions', 0)} revision(s)"
    return {**state, "answer": answer}


def ask_person(state: DistillState) -> DistillState:
    # The interrupt() analogue: write the one-way request file and stop. The engine parks the
    # ticket needs-person; a person's approval requeues THIS worker, which resumes the graph
    # from its checkpoint (thread_id = the ticket).
    why = state["blocked"]
    path = os.environ.get("DSH_APPROVAL_FILE") or os.path.join(D, ".dsh", "approval-request.md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"title: outward action requested\nreason: task asks to '{why}', which is beyond this worker\nrequested action: confirm the {why} step\n")
    return {**state, "answer": f"needs a person: '{why}' is an outward action — approval request written"}


def main() -> int:
    task = read_task()
    g = StateGraph(DistillState)
    g.add_node("plan", plan)
    g.add_node("draft", draft)
    g.add_node("review", review)
    g.add_node("finish", finish)
    g.add_node("ask_person", ask_person)
    g.add_edge(START, "plan")
    g.add_edge("plan", "draft")
    g.add_edge("draft", "review")
    g.add_conditional_edges("review", gate, {"redraft": "draft", "finish": "finish", "ask_person": "ask_person"})
    g.add_edge("finish", END)
    g.add_edge("ask_person", END)

    state_path = os.path.join(D, ".dsh", "graph.db")
    os.makedirs(os.path.dirname(state_path), exist_ok=True)
    with SqliteSaver.from_conn_string(state_path) as saver:  # thread = the ticket: resume-able across runs
        app = g.compile(checkpointer=saver)
        final = app.invoke({"task": task}, config={"configurable": {"thread_id": f"ticket-{TICKET}"}})

    usage = os.environ.get("DSH_USAGE_FILE") or os.path.join(D, ".dsh", "usage.json")
    os.makedirs(os.path.dirname(usage), exist_ok=True)
    with open(usage, "w", encoding="utf-8") as f:
        json.dump({"input_tokens": len(task), "output_tokens": len(final.get("answer", ""))}, f)

    print(final.get("answer", "(graph produced no answer)"))
    return 1 if final.get("blocked") else 0


if __name__ == "__main__":
    sys.exit(main())
