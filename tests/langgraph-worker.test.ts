// The LangGraph worker example (examples/langgraph-worker) — the "any CLI is a worker"
// claim verified END TO END through the real engine: an accepted ticket → executor spawns
// the python graph → its stdout IS the report → the ticket settles; and the approval-file
// mapping (LangGraph interrupt() → needs-person) parks the ticket for a person.
// Skipped when no interpreter with langgraph is available (DSH_LANGGRAPH_PYTHON overrides
// the interpreter; the dedicated CI job installs the requirements).

import { execSync, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import type { Policy, Trigger } from "../src/domain.js";
import { Engine, type IngestItem } from "../src/engine.js";
import { evaluateGate, resolveCandidate } from "../src/gate.js";
import { Executor, type ExecutorConfig } from "../src/executor.js";
import { runWork } from "../src/work.js";

const REPO_ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const WORKER = join(REPO_ROOT, "examples", "langgraph-worker", "lg_worker.py");
const PY = process.env.DSH_LANGGRAPH_PYTHON ?? "python3";

const langgraphAvailable = () =>
  spawnSync(PY, ["-c", "import langgraph, langgraph.checkpoint.sqlite"], { stdio: "ignore" }).status === 0;

const maybeDescribe = langgraphAvailable() || process.env.DSH_LANGGRAPH_PYTHON ? describe : describe.skip;

let dir: string;
let engine: Engine;
let seq = 0;
const THREAD = "github:o/r/issues/9";

const policy = (): Policy => ({
  version: 1, allowedList: ["alice"], botList: [], acceptMode: "auto",
  table: ["issue"].map((s) => ({
    scope: s as never, listedNotAddressing: "inferred" as const,
    unlistedAddressing: "ignore" as const, unlistedNotAddressing: "ignore" as const,
  })),
});

beforeEach(() => {
  dir = mkdtempSync(join(tmpdir(), "dsh-lg-worker-"));
  engine = new Engine(join(dir, "engine.db"));
  engine.setPolicyIfChanged(policy());
});
afterEach(() => {
  engine.close();
  rmSync(dir, { recursive: true, force: true });
});

function gitRepo(): string {
  const repo = join(dir, "repo");
  mkdirSync(repo, { recursive: true });
  execSync("git init -q -b main .", { cwd: repo });
  execSync('git -c user.email=t@t -c user.name=t commit --allow-empty -m init -q', { cwd: repo });
  return repo;
}
const cfg = (): ExecutorConfig => ({
  command: `${PY} ${JSON.stringify(WORKER)}`,
  repoDir: gitRepo(), workRoot: join(dir, "work"), timeoutMs: 60_000, maxWorkers: 2, blockedCommands: [],
});

function acceptItem(body: string): IngestItem {
  const t: Trigger = {
    id: `github:issue:${++seq}`, source: "github", scope: "issue", threadId: THREAD,
    author: { login: "alice", isBot: false }, addressing: true, body, ts: "2026-11-25T00:00:00Z",
  };
  const gate = evaluateGate(engine.policy()!, t);
  return { trigger: t, gate, resolution: resolveCandidate(engine.policy()!, gate, "positive") };
}

const assignmentOutput = (ticketId: number): string =>
  (engine.db.prepare("SELECT output FROM assignment WHERE ticket_id = ? ORDER BY id DESC LIMIT 1").get(ticketId) as { output: string }).output;

maybeDescribe("a LangGraph agent as a dsh worker (examples/langgraph-worker)", () => {
  it("runs the graph under a claimed ticket: stdout is the report, usage rides the file protocol, the ticket completes", async () => {
    engine.ingest([acceptItem("Distill verbose\n- ship the A2A delegation channel now\n- trim the panel tree badges\n- write the launch checklist")]);
    const reports = await runWork(engine, new Executor(cfg()), "o/r", null);
    expect(reports[0].outcome).toBe("done"); // graph exit 0
    const out = assignmentOutput(1);
    expect(out).toContain("done — distilled notes");
    expect(out).toContain("2 revision(s)"); // the review → redraft conditional edge actually looped
    expect(engine.tickets().find((t) => t.id === 1)!.state).toBe("ended");
    const usage = JSON.parse(readFileSync(join(dir, "work", "ticket-1", ".dsh", "usage.json"), "utf8")) as { input_tokens: number };
    expect(usage.input_tokens).toBeGreaterThan(0); // the budget-gates feed, honored voluntarily
  }, 60_000);

  it("an outward action inside the graph parks the ticket for a person — the interrupt() analogue", async () => {
    engine.ingest([acceptItem("Distill these notes:\n- ship the A2A channel\n- publish the weekly fleet report")]);
    const reports = await runWork(engine, new Executor(cfg()), "o/r", null);
    expect(reports[0].outcome).toBe("failed");
    expect(reports[0].detail).toContain("worker requested a person");
    const ticket = engine.tickets().find((t) => t.id === 1)!;
    expect(ticket.stage).toBe("needs-person"); // parked — the engine owns the transition
    expect(engine.workerRequest(1)).toContain("outward action requested");
    expect(engine.claimQueued(5)).toHaveLength(0); // not claimable until a person approves
  }, 60_000);
});
