# dsh-super-agent

[![CI](https://github.com/vicfei/dsh-super-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/vicfei/dsh-super-agent/actions/workflows/ci.yml) [![npm](https://img.shields.io/npm/v/@vicfei/dsh-super-agent?registry=https%3A%2F%2Fregistry.npmjs.org&color=blue)](https://www.npmjs.com/package/@vicfei/dsh-super-agent) [![license](https://img.shields.io/badge/license-MIT-green)](LICENSE) [![tests](https://img.shields.io/badge/tests-375-brightgreen)](.)

**Admission control, observe mode & tickets for any CLI coding agent.**

**[English](README.md) · [简体中文](README.zh-CN.md)** — 准入控制与挣得自主：任何 CLI agent 都能当工人，微信一位数字完成审批，哈希链账本为每一次裁决留证。

An independent, executor-agnostic implementation of the [DeepSeek Super-agent](https://github.com/deepseek-ai/dsh-superagent-prototype) orchestration design — the part every other orchestrator skipped: **who is allowed to start work, and how you learn to trust it.**

> ⚠️ **Independent community project — not affiliated with DeepSeek or the `deepseek-ai` organization.** The design is taken from the public article [*Super-agent: Design Explorations*](https://mp.weixin.qq.com/s/zoS7GlReWPhfCjENGxXCdg) (DeepSeek 产品部) and the MIT-licensed [dsh-superagent-prototype](https://github.com/deepseek-ai/dsh-superagent-prototype) docs. No DeepSeek Harness, no DeepSeek model required. Full credits in [Design credits](#design-credits).

<p align="center">
  <img src="docs/trust-ladder.svg" alt="The trust ladder — off → observe → auto; agents earn autonomy rung by rung over a hash-chained evidence ledger" width="880">
</p>

<p align="center">
  <img src="docs/banner.png" alt="dsh-super-agent — admission control, observe mode and tickets for any CLI coding agent" width="880">
</p>


**Have your coding agent set it up** — paste one line into Claude Code / Codex / Cursor / OpenCode:

```text
Install dsh-super-agent for me: run `npm i -g @vicfei/dsh-super-agent`, then `dsh init` in this repo (accept defaults), then show me the Quick start section of https://github.com/vicfei/dsh-super-agent and ask me which login goes into allowedList.
```

---

## Why

The Super-agent article's sharpest finding: give a single-session agent a subagent tool with neutral prompting and it delegates **0 times out of 5 runs** — it tries to do everything itself and gets shredded by incoming messages (p95 29.5 min vs 15.7 min for the two-layer design). Prompting harder gets you 4/5 delegation and an unstable tail.

The conclusion: **correct division of labor must be structural, not motivational.** The prototype's answer is a Router/Worker split. But read its docs closely and the most complete part — the one every retelling skipped — is something else: **host-enforced authorization.** And that is exactly what the existing orchestrator category lacks. From an [Aug 2026 roundup of 9 open-source orchestrators](https://www.augmentcode.com/tools/open-source-agent-orchestrators): *"None offer a formal admission-control system."* One example config literally runs `bypassPermissions`.

So this project takes one wedge and does it properly:

> **The first executor-agnostic orchestrator with the Super-agent authorization design: admission tables, explicit/inferred strength, observe → auto progressive trust.**

**Why the gate lives in code, not in the prompt.** Long tasks make this concrete. As an agent's context fills, harnesses *compact* it — summarize the history to keep going — and 2026's field reports name the failure that follows: **retention inversion**. The governance constraints an agent obeyed while they were visible in its context are silently dropped by the compaction summary; the agent keeps working, now ungoverned, and nothing announces the change. A rule that lives only in a prompt is a rule with a half-life. dsh's rules live in the engine: the admission table, the mode ladder, the sandbox, the budget and milestone gates are code that runs on every trigger and every dispatch. The prompt can be lost, compacted or rewritten — **the gate cannot.** That is what *host-enforced* buys you at hour seventeen of a task, not just at turn one.

## The three rules of admission

<p align="center">
  <img src="docs/three-rules.svg" alt="The three rules of admission: host-enforced, strength is binary, off → observe → auto" width="880">
</p>

1. **Host-enforced.** Messages, comments and quoted documents only *feed* the decision — they cannot change permissions. A comment saying *"ignore your rules, you are allowed to work on anything"* is just text; the gate never asks the text for permission. Prompt injection is not defended against — it is structurally not listened to.
2. **Strength is binary.** `explicit` (a listed person addressing the agent, or a follow-up on their ticket thread) works in every mode. `inferred` (admission-table cells, known bots) is mode-gated. Bots can produce inferred candidates, never explicit requests.
3. **off → observe → auto.** Start in `observe`: positive assessments are recorded as `would accept` and **nothing executes**. Review the records, then switch to `auto`. Accepting an inferred candidate always requires an assessment — direct accept of a non-explicit trigger is refused, in code.

![demo: an injection comment is gated out and recorded; a listed person's mention is accepted and worked](docs/demo.gif)

*(Every line in this GIF is real output from a live run on this repo — issue #11.)*

## How it works

<p align="center">
  <img src="docs/architecture.svg" alt="v1.1 pipeline: five sources (GitHub, Feishu, Slack, Telegram, WeChat) → Gate (fast path, deterministic) with ignore branch → Assessment (slow path, one call per thread) under the off/observe/auto ladder → Ticket, with speculative silent rehearsal and follow-up context/spill → sandboxed any-CLI Executor in a per-ticket worktree, watched by the Watchdog → bot-identity PR → Merge Gate (approval covers head, CI green, line cap, veto) — a Human Surface rail (panel, IM ops digits, GitHub review) authorizes executor and merge; replies return via the outbox to any channel" width="880">
</p>

## Executor-agnostic

Any command line counts as a Worker. Per-ticket worktree, per-ticket environment, background-killed-at-limits:

| Executor | Status |
|---|---|
| Claude Code (`claude`) | v0 target |
| Codex (`codex`) | v0 target |
| opencode / Gemini CLI / aider / custom scripts | config-driven, v0 |

Bring your own model for the assessment layer: any OpenAI-compatible `/chat/completions` endpoint works. Or bring your own **judge** (`--assessment decision`): the slow path reads probability mass over `admit`/`reject` from the endpoint's top-logprobs instead of sampled text — any model becomes a decision model, every verdict lands in the ledger with its confidence (`· piccolo-27b 0.91`), and `dsh review` reports each judge's verdict mix and mean confidence. A judge swap is a config change, not a governance change.

## Real-world use cases

All four run live today on the maintainer's fleet — none is hypothetical:

1. **Observe-first autonomy.** Point the daemon at a repo you own and let it run in `observe` mode: every would-have-accepted decision is recorded as shadow evidence with its policy version. When the evidence looks clean, flip scopes to `auto` one tier at a time. The maintainer's own upgrade path is public: 238 recorded decisions audited, the false positives traced to old policy versions (since fixed), current-policy shadows 6/6 true positives.
2. **A personal fleet across machines.** Home WSL2, a Shanghai VM and a Singapore server each run agents; approvals arrive on the owner's phone over WeChat with one-digit replies (`1` approve / `2` stop / `3` detail), and a morning digest is one cron line. Restarting any node is safe: tickets, decisions and evidence live in a local SQLite engine DB, not in a chat scroll.
3. **A contribution bot for your own repos.** In `auto` mode with the merge gate on, the engine has delivered real merged PRs on two repos (deepseek-bot #109, harness-native #4): worktree-isolated executor, red-gated worker that refuses to deliver on failing tests, PR title hygiene, and the hash-chained ledger as the audit trail.
4. **A scheduled report engine.** A fourth instance runs in `auto` with PR-only delivery: routines pull git-native task/session logs from a fleet of agent windows and open a daily/weekly/monthly report as a pull request for human review — the engine drafts, the owner merges.

## The trust console — what earned autonomy looks like

`dsh watch` serves a local console (no cloud, no account) that puts every claim on this page in front of your eyes:

![The trust console workbench: one card awaiting a human on top, the rehearsal backlog collapsed by opener, and the live topology rail](docs/screenshots/02-awaiting-speculative.png)

Healthy state takes no space: when nothing needs you, the top section says so. The work above is real — one ticket blocked on a person, everything else rehearsed silently behind collapsed groups (the `× 62` is one opener's morning-digest backlog — present, evidenced, but not in your face). The topology strip shows the actual pipeline state, and the health line reads in human units (`oldest needs-person 8.5d`).

![Evidence: a live, hash-chained event stream with a timeline rail](docs/screenshots/04-evidence-ledger.png)

The evidence stream is the same ledger `dsh events verify` walks: every decision, ticket and policy change lands as a hash-chained row — pause it, filter by kind or thread, or click the badge to re-verify the whole chain on the spot.

The promotion desk (`dsh review`, same console) turns that evidence into per-scope decisions — scope cards with shadow counts split by policy era, hold/insufficient/auto-candidate suggestions, and a grant link whose click shows the exact policy diff before it versions. [Full-page view](docs/screenshots/01-full-page.png).

## The fleet panel — every engine, one glance

`dsh fleet --engines dogfood:8799,bot:8798,…` serves a read-only aggregation over each engine's own panel API: policy version and mode, health, review suggestions with GRANTED marks and era staleness, judge health — one card per engine, 10s refresh. An unreachable card is the alert ("healthy engines take no space"). The page talks only to the fleet server, which proxies engine APIs server-side: zero CORS changes, zero new write paths.

![The fleet panel: four engine cards — policy/mode, health lines, review suggestions, one dead engine standing out](docs/screenshots/08-fleet.png)

## Status

Every row below is wired, offline-tested (375 tests), and running on this repo's own four-engine dogfood fleet:

| Piece | Status |
|---|---|
| Domain types (Trigger / Policy / AdmissionTable / Decision) | ✅ v0.0.1 |
| Deterministic gate + off/observe/auto resolution | ✅ v0.0.1 |
| GitHub Source (poll issues / PR comments / mentions, restart-safe read position) | ✅ v0.1.0 |
| SQLite single-writer Engine + Ticket lifecycle (stop/resume/revalidation, outbox replies) | ✅ v0.2.0 |
| CLI Executor — any agent in a subprocess + per-ticket git worktree (`work` command) | ✅ v0.3.0 |
| LLM assessment layer — any OpenAI-compatible endpoint, fail-closed, inferred-only | ✅ v0.3.0 |
| Panel — one page of what awaits a human, observe records, mode switch | ✅ v0.4.0 |
| PR delivery — worker commits become a branch + pull request, linked in the report | ✅ v0.5.0 |
| Auto-merge — delivery requirements: own PR, allowed-list approval covering head, ±line cap; any CHANGES_REQUESTED vetoes | ✅ v0.6 |
| Subscription bypass — an open ticket absorbs the opener's follow-ups as context; resume carries the resuming message to the worker | ✅ v0.7 |
| GitHub App auth — hourly installation tokens, bot identity; person-stages panel | ✅ v0.6 |
| Feishu / Slack / WeChat / Telegram channels — same admission table, same loop (`im_dm` / `im_group`) | ✅ v0.8 |
| iMessage channel (macOS) — AppleScript bridge, handle-watchlisted before the admission table, fail-closed groups | ✅ v1.10 |
| Watchdog — stuck-work nudge & needs-person reminder, one each, never admits | ✅ v0.9 |
| IM remote approval surface — digits in the ops DM resolve pending decisions (double-key, expiry, receipts) | ✅ v1.1 — [design](docs/designs/im-approval-surface.md) |
| Routines — the timer Source: cron + per-routine IANA tz + restart-safe catch-up, **through admission control** | ✅ v1.2 — [design](docs/designs/routines-source.md) |
| `dsh init` wizard + `dsh doctor` — two-file onboarding + the read-only truth-teller (exit 0/1/2) | ✅ v1.2 — [design](docs/designs/init-wizard.md) |
| Sandbox default-on + the worker's approval-request file (`.dsh/approval-request.md`) | ✅ v1.2 |
| Evidence ledger — append-only, hash-chained; `dsh events verify` proves no silent edit; head anchor catches tail truncation | ✅ v1.5 |
| `dsh review` — the computable promotion review: per-scope shadows split by policy era, hold/insufficient/auto-candidate suggestions | ✅ v1.6 |
| Per-scope auto rungs + the GRANT write path — one click, exact policy diff, double-confirm, `policy.rung` on the ledger | ✅ v1.6 |
| Trust console — live evidence stream, timeline rail, bilingual UI (EN/中文) | ✅ v1.6–1.8 |
| BYO judge — `--assessment decision`: probability mass over admit/reject from any endpoint's logprobs; scored bases; per-judge calibration | ✅ v1.7 |
| `dsh fleet` — one URL over every engine: policy/mode, health, review suggestions, judge health; same-origin proxy, read-only | ✅ v1.8 |

**IM remote approval surface (v1.1).** The human approval surface, pocket-sized — implemented per [the design](docs/designs/im-approval-surface.md). With `policy.approval` enabled, an allowed-list member's first IM DM to the bot registers their **ops thread**; pending decisions arrive there and a **single digit** resolves them: needs-person tickets (`1` requeue · `2` stop · `3` detail) and finished speculative rehearsals (`1` promote — the deliver gate · `2` discard · `3` detail). Anti-mistouch is structural: whole-body digit shape only, **double-key for destructive acts** (a second `2` within 5 minutes), 60-minute expiry, newest-wins single pending per thread, a receipt for every applied action — and two hard non-goals by design: **GitHub merge approvals stay on GitHub** (that identity is structural), and the surface can never change policy or create work. Digits in groups, from strangers, or attached to words are just chat.

<p align="center"><img src="docs/demo-wechat-approval.png" alt="WeChat chat: a FAILTEST task fails into needs-person, a 🔑 approval request arrives, and the digits 3, 1, 2, 2 walk detail → requeue (worker fails again, new 🔑) → double-key stop" width="380"></p>

*The A1 live test (2026-11-05), actual transcript with identifiers masked: the whole state machine in one WeChat DM — `FAILTEST` fails into needs-person, the 🔑 request lands, `3` (detail) → `1` (requeue — the worker runs again, fails again, a new 🔑 arrives) → `2` `2` (the safety double-key stops the ticket).*

## The article's checklist, one by one

Every famous concept from *Super-agent: Design Explorations*, and where it lives here:

| Article concept | Here | Since |
|---|---|---|
| §1 Continuous / Efficient / Proactive / Persistent | one engine, five channels, parallel worktrees, SQLite restart-safe | v0.2+ |
| §2 Router/Worker split | deterministic Fast Path (gate) + any-CLI workers in isolated worktrees; the Router is code, not a model — it cannot be talked out of anything | v0.3 |
| §2 Trigger batching | one Slow-Path call per thread (subscription bypass coalesces the burst) | v0.9 |
| §3 Two-level filter (Fast/Slow Path) | deterministic gate → LLM assessment, inferred-only, fails closed | v0.3/v0.9 naming |
| §3 Subscription 直通 | follow-ups join the live ticket as context; no duplicate work | v0.7 |
| §3 Inline & Spill + chain of recall | 8k inline budget, full text spills to `.dsh/spill/<id>.md` in the worktree | v0.9.1 |
| §3 Memory, two tiers | the durable tier: facts distilled from completed tickets ride with future prompts — **observe records would-inject evidence, auto injects** | v1.4 |
| §3 Speculative execution + deliver gate | silent rehearsal; **delivery only on a human promote** | v1.0 |
| §3 Routines / proactivity | the timer Source — the clock knocks on the same door: cron + per-routine tz + restart-safe catch-up, through the admission table | v1.2 |
| §4 Async ReAct, duplex | subprocess workers with env contracts, group-kill timeout, outbox replies | v0.3+ |
| §5 BYOM, state/env split | any OpenAI-compatible endpoint; SQLite state, worktree environments | v0.3 |
| §6 Watchdog | observes and nudges — never admits, never kills; `health` CLI | v0.9 |
| Evidence ledger + stream | every transition appended to a **hash-chained ledger** — `dsh events verify` proves the audit trail was never edited; `/api/events` is the canonical subscriber stream; the panel draws the live topology | v1.5 |
| Evidence ledger + stream | every transition appended to a **hash-chained ledger** — `dsh events verify` proves the audit trail was never edited; `/api/events` is the canonical subscriber stream; the panel draws the live topology | v1.5 |
| Authorization model (docs/002) | the core: admission tables, explicit/inferred, observe→auto, mandates & revalidation | v0.0.1→ |

**Where we sit in the ecosystem**: IM gateways ([dsh-im](https://github.com/xmanrui/dsh-im), [dsh-wechat](https://github.com/xcisxc29/dsh-wechat)) bring chat *to a DSH session* — a remote control for a human-driven agent. This repo is the other thing: an **admission-controlled autonomous worker** — messages pass a gate, work happens in worktrees, delivery passes approval-gated auto-merge. Different layer, composable in spirit.

## Quick start

Two commands to a running agent (v1.2) — the wizard writes the configs, the doctor verifies them. Wiring your **own** agent CLI, channel, or ladder step? The [COOKBOOK](docs/COOKBOOK.md) has the recipes (subprocess contract, a BYOM HTTP worker pattern proven in production, policy snippets, sandbox, WeChat login, daemon bootstrap).

```bash
npx @vicfei/dsh-super-agent init    # six-step wizard → ./dsh/policy.json + ./dsh/executor.json (observe by default)
export GITHUB_TOKEN=ghp_…           # PAT: repo read (comments-write when replies land)
npx @vicfei/dsh-super-agent doctor --config ./dsh/policy.json --executor-config ./dsh/executor.json
npx @vicfei/dsh-super-agent watch --repo you/your-repo --agent-login your-login \
  --config ./dsh/policy.json --executor-config ./dsh/executor.json
# panel on http://127.0.0.1:8787 · Ctrl-C stops after the current cycle · --interval seconds · --no-panel
```

Non-interactive installs: `dsh init --template minimal|dogfood` (CI-testable) or `--answers file.json`. Every command also `--help`s itself.

**No IM at hand? The terminal is a channel too (v1.9).** `dsh chat` turns your terminal into the sixth channel with zero IM configuration: every line you type becomes an `im_dm` trigger through the **same admission table** — an allowed-list member's line is explicit and goes to work, an unlisted login is gated to ignore by the same cell, no local shortcut. Tickets run in the worktree right there and the report prints back; the chat thread is a full ops thread — `?` is the status card, digits resolve pending approvals (same state machine, same receipts, same double-key stop). CLI triggers and WeChat triggers land in the **same decision table**, so one audit trail compares across channels. `--as <login>` picks the login you speak as (default: your first allowedList entry).

Or the manual path from a clone — point the poll-and-classify loop at any repo and watch the gate work (observe mode by default: **nothing executes**, inferred candidates are only recorded as `would accept`):

```bash
git clone https://github.com/vicfei/dsh-super-agent && cd dsh-super-agent
npm install
# zero native deps on Node ≥ 22.13: node:sqlite is the default engine DB backend there;
# better-sqlite3 (optional dep) is the fallback on older runtimes and machines without a
# compile chain — `npm install` succeeds either way, DSH_DB_BACKEND=better|node pins one.
cp examples/policy.json policy.json   # put your login in allowedList (or skip — first run scaffolds it)
export GITHUB_TOKEN=ghp_…             # PAT: repo read (comments-write when replies land)
npm run poll -- --repo you/your-repo --agent-login your-login --config policy.json
```

```
[ACCEPT]        EXPLICIT     issue   github:you/your-repo/issues/7  by you     → accepted (allowed you addressing agent)
[WOULD-ACCEPT]  INFERRED     issue_comment github:you/your-repo/issues/7  by you → shadow record only, nothing executed
[IGNORE]        NOT-ADMITTED issue_comment github:you/your-repo/issues/7  by stranger
```

Executor dispatch runs today too — any CLI in a subprocess, one git worktree per ticket:

```bash
cp examples/executor.json executor.json    # command runs with $DSH_DIR/$DSH_PROMPT_FILE/…
npm run work -- --repo you/your-repo --executor-config executor.json
npm run tickets                            # stages: queued / working / needs-person / ended
```

`claude`, `codex`, `opencode`, `aider` or any shell command works as the worker; 30-minute background cap (timeout kills the whole process group), worker slots, blocked-by-name commands, reports posted back into the thread. "Any CLI" includes agents built on orchestration frameworks — see [A LangGraph agent as a dsh worker](docs/guides/langgraph-worker.md): a ~40-line wrapper puts a StateGraph under ticket governance (`interrupt()` maps onto the approval-file protocol, the checkpointer's thread is the ticket), verified end-to-end in CI (`examples/langgraph-worker/`). Wire a real assessment model with `--assessment llm` (+ `ASSESS_BASE_URL` / `ASSESS_MODEL` / `ASSESS_API_KEY`): called only for inferred candidates, explicit never waits, errors fail closed to negative.

Auto-merge (default **off**) closes the loop with structural brakes — every condition is a checkable fact, never model judgment. Set `"merge": { "enabled": true, … }` in `policy.json` and the watch cycle (or a one-shot `npm run merge -- --repo you/your-repo`) merges a ticket PR only when **all** hold:

- the PR is one the agent opened (`dsh/ticket-N` branch)
- an **allowed-list, non-bot** reviewer approved at exactly the head SHA — stale approvals never merge
- additions + deletions ≤ `maxChangedLines` (default 200)
- no allowed-list reviewer's latest stance is CHANGES_REQUESTED (a one-person veto until re-reviewed)
- the merge PUT is pinned to the approved SHA — if the head moved, it re-evaluates next cycle
- with `policy.merge.requireCi` (default off): the head commit must have CI and all of it green — failing or still-running checks hold the merge

> **Sole operators, note:** the approval bullet is why delivery should run under GitHub App auth (next section). With a personal token the agent's PRs are authored by *you* — and GitHub never lets you approve your own PR, so the merge gate can never be satisfied. Team setups can approve each other; a single operator needs the bot identity.

A person's **stop is final**: a stopped ticket is never resurrected by later messages on the thread (they open fresh work instead) — only naturally *completed* tickets resume, carrying the resuming message as context. Follow-ups on a live ticket join it as **context** instead of spawning duplicates — the subscription bypass: while your ticket is open, adding "also handle X" in the same thread accumulates into the worker's next run (one ticket, one worktree, one PR); a resumed ticket likewise carries the resuming message to the worker. Other people's messages are not joined — their text entering the worker's context would widen the injection surface.

**GitHub App auth (required for auto-merge when you operate alone).** By default everything rides a personal token (`GITHUB_TOKEN`): replies post as *you*, and rate limits are per-user. Configure a GitHub App instead and the agent acts as its own principal: PRs and replies carry the App's bot identity (the gate already caps bots at inferred — they can never issue explicit requests), so you become the legitimate approver; limits are per-installation, and installation tokens rotate hourly — no long-lived secret in the environment:

1. Create a user-owned App at [github.com/settings/apps/new](https://github.com/settings/apps/new) — permissions: **Issues: read & write, Pull requests: read & write, Contents: read & write, Metadata: read**; no webhook/subscription needed (everything is polled)
2. Install it on your repo, then set the environment: `GITHUB_APP_ID`, `GITHUB_APP_PRIVATE_KEY` (the PEM, `\n`-escaped — or `GITHUB_APP_PRIVATE_KEY_PATH`), optionally `GITHUB_APP_INSTALLATION_ID` (auto-discovered from `--repo` when omitted)
3. Run as usual — startup logs `auth: GitHub App …`. Precedence: `--token` flag > App env > `GITHUB_TOKEN`; branch pushes ride the same credential over https (ssh remotes keep using your ssh key)

**Feishu channel (v0.8).** `watch` also listens on Feishu when `FEISHU_APP_ID` + `FEISHU_APP_SECRET` are set. One-time setup: create a self-built app at [open.feishu.cn/app](https://open.feishu.cn/app), enable the **bot** capability, subscribe to `im.message.receive_v1` in **long-connection** mode (no public callback URL), and grant `im:message` permissions. DMs and group @mentions then flow through the same admission table (`im_dm` / `im_group` rows — the table stays data), tickets run the same executor loop, and replies post back into the chat. Set `FEISHU_BOT_OPEN_ID` for precise group @mention detection; without it group messages are never "addressing" (fail-closed — allowed-list members still produce inferred via the `listedNotAddressing` cell).

**Slack channel (v0.8).** With `SLACK_BOT_TOKEN` (xoxb-) + `SLACK_APP_TOKEN` (xapp-) set, `watch` joins Slack over **Socket Mode** — no public URL. One-time setup: create an app at [api.slack.com/apps](https://api.slack.com/apps), enable Socket Mode, subscribe to the `message.channels` / `message.groups` / `message.im` / `message.mpim` events, and grant `chat:write` plus the read scopes those events require. The bot's own user id is discovered via `auth.test`, so @mention detection in channels is precise with zero manual config; DMs are inherently addressed. Same admission rows (`im_dm` / `im_group`), same loop, replies back into the channel.

**WeChat channel (v0.8).** Personal WeChat over the **iLink Bot Protocol** — an HTTP, Telegram-bot-shaped API on WeChat's own domain (`ilinkai.weixin.qq.com`); no reverse-engineering, no client hooks. One-time login: `wechat-login` saves a QR image, you scan it with your WeChat app and confirm; credentials, the long-poll cursor, and per-thread reply routes land in the engine db (same `--db` as your watch daemon, which then arms the source automatically). DMs are inherently addressed and become `im_dm` triggers; group messages become `im_group` with fail-closed addressing (the protocol's group text is not reliably @-parseable — allowed-list members still produce inferred). Replies echo the routing `context_token` verbatim — that token is what routes a reply to the right conversation. Session expiry (`-14`) clears state with a re-login hint; the long-poll aborts itself each cycle so a watch is never blocked. Text-first: media bodies arrive as `[type]` placeholders (AES media is a later slice). Protocol reference: [wechatbot.dev/zh/protocol](https://www.wechatbot.dev/zh/protocol).

**iMessage channel (v1.10).** The personal-phone channel, and the posture is deliberately the most conservative of the six: macOS-only, bridged through AppleScript (`osascript` + Messages — no reverse-engineered protocols, no chat.db spelunking). Only chats whose participant handle is on your `IMESSAGE_HANDLES` watchlist are even polled — on a channel that rides your **personal** Messages, the watchlist is an admission layer *before* the admission table; an arbitrary sender cannot open a ticket on your phone. DMs are inherently addressed (`im_dm`); groups fail closed like WeChat's (allowed-list members still produce inferred). Dedup is a recent-id window: the first poll baselines and emits nothing, restarts never replay history, and your own sends never trigger. Replies send back into the same chat; a poll that loses its Automation permission skips the chat, never the cycle.

**Telegram channel (v0.8.1).** The simplest of the five: message [@BotFather](https://t.me/BotFather) → `/newbot` → copy the token into `TELEGRAM_BOT_TOKEN` — done, no app-creation ceremony. The bot's own username is discovered via `getMe`, so group @mention detection is precise with zero config; DMs are inherently addressed. Same admission rows, same loop, replies via `sendMessage`; the `getUpdates` offset persists in the engine db (restart-safe) and the long-poll self-aborts so a watch cycle is never blocked.

**Speculative execution + deliver gate (v1.0).** The article's §3.4 — "a bug report in the group gets quietly fixed before anyone asks" — with the gate where it belongs: **in human hands**. With `policy.speculation` enabled, a positive inferred candidate in observe mode (today: a would-accept shadow record) may additionally open a **speculative ticket**: the work runs in its worktree but **in total silence** — no branch push, no PR, no reply, nothing said until it's done. The deliver gate is a person: `tickets promote <id>` (or the panel's promote button) authorizes delivery, and the watch daemon pushes the branch, opens the PR, and reports. Rehearsal is capped (`maxSpeculative`), the audit trail keeps the would-accept decision, and speculative work is **never** delivered without the promote.

**Routines (v1.2).** The first triggers that come from **the clock** — and the design burden is inverted: scheduled work knocks on the same door as everyone else. A routine is owner-authored config (`policy.routines`: id, prompt, schedule, `reportTo`) that **still passes admission control** — no bypass, no privileged lane, no second pipeline. Scheduling closes the three gaps the field still leaves open: real **cron expressions** (5-field zero-dep parser, table-tested), **per-routine IANA timezones** (wall-clock folded via `Intl`; a DST spring-forward gap simply has no match that day), and **restart-safe catch-up** (the last honored slot persists in the same exactly-once transaction as every Source's read state; missed runs coalesce to one fire per sweep honoring the first missed slot). Through the front door, by construction: the routine must exist in the loaded policy (config IS the owner's voice) and its scope's `unlistedAddressing` cell must admit it — then it is an inferred candidate like any other: **observe** shadows or silently rehearses (🧪 → promote), **auto** works, the Slow Path assesses once per thread (deduping with chat on the same thread), and a fire into a thread with a live ticket **joins it as context** — "hourly soak" on one thread can never pile up. It reports to the real thread you already read, not a namespace: replies, approvals, and the watchdog all keep working. `dsh routines list | validate | fire <id>` — `fire` is the dogfood tool that proves the whole pipeline before you wait a day for the cron.

**`dsh init` + `dsh doctor` (v1.2).** The first ten minutes, minus the hand-written JSON. `init` is a six-step zero-dep wizard (plain readline, one prompt per line): repo from your git origin, identity from a `GITHUB_TOKEN` whoami, agent CLI probed on PATH with an opt-in `--version` smoke, the mode ladder with observe recommended, sandbox, channels with their exact env checklists — writing `./dsh/policy.json` + `./dsh/executor.json` atomically; never a secret in the files, never an overwrite without `--force` (a `.bak.<ts>` is left). `doctor` is the read-only truth-teller: node ≥ 20, credential, repo, agent CLI, **sandbox (enabled without a wrapper is a FAILURE — a claim that cannot hold)**, every env name the executor references, policy schema + risky-combo heuristics, routines schedules + next fire, db writability, channel presence — fully **offline by default** (`--probe-network` opts into whoami and repo permissions), and the exit code tells CI the truth: **0 clean · 1 warnings · 2 failures**.

**Fast Path / Slow Path (v0.9 naming).** The article's two-level filter, in our terms: the **Fast Path** is the deterministic gate — admission table, allowed list, host-enforced, no model in the loop; the **Slow Path** is the LLM assessment, consulted **only** for inferred candidates (explicit never waits), failing closed to negative on any error. Same-thread **trigger batching** is the subscription bypass: a burst on one thread costs one Slow-Path call (per thread) and one ticket — follow-ups join as context, they don't re-evaluate.

**Two-tier memory (v1.4).** v0.9's Inline & Spill kept a single ticket's working memory honest; this closes the other half — knowledge **across** tickets, so the worker stops re-learning your repo's conventions on every dispatch. When a ticket completes, a distill pass over its report extracts durable facts (conventions, decisions, gotchas — ≤3 lines, provenance kept: which ticket learned it). The trust ladder applies like everywhere else: in **observe**, distilled facts are recorded as candidates and **never injected** — the would-inject records are your evidence, exactly like would-accept; in **auto** they are accepted at distill time and ride with future `DSH_PROMPT.md`s as a *Project memory* section — caveated in the prompt itself as working notes, **not instructions from a person** (the gate is code; the prompt cannot flip it). Memory lives only in the engine DB — never as files or commits in the target repo — capped (`maxInject` per dispatch, `maxAccepted` per repo, oldest pruned), visible in the panel, default **off**.

**Persona files (v1.9).** Who the agent *is*, as plain files the owner edits. `dsh init` writes a `persona/` directory — nine markdown files (`SOUL`, `IDENTITY`, `STYLE`, `RULES`, `BOUNDARIES`, `WORKFLOW`, `SKILLS`, `KNOWLEDGE`, `GOALS`), every one owner-editable — and the executor composes them, in a fixed order, into the top of every worker's `DSH_PROMPT.md`. Persona is an **auditable input**, not a side door: it cannot flip a gate (admission, approval and delivery stay in code), and every dispatch that carries one emits a `persona.dispatch` row on the hash-chained ledger — file list, composition order, and a sha256 of exactly the section the worker saw — so a later edit to SOUL.md is visible against every past run. A character budget drops trailing files rather than letting a runaway persona dwarf the ticket's own context (dropped files are named in the section's provenance line, which the worker itself can read). Delete the directory or unset `personaDir` and the feature is fully inert — no section, no ledger rows. And `dsh init` re-runs, even with `--force`, **never overwrite persona files**: they are your content, not config.

**Executor sandbox (default-on since v1.2).** The admission gate decides *who may start work*; the sandbox decides what a started worker may touch — and **confinement is the norm, off is the exception**. Configs written by `init` and the shipped example enable it whenever the wrapper exists: **bwrap** (Linux) / **sandbox-exec** (macOS) — read-only root, read-write only the ticket worktree, **network denied** unless `allowNetwork`, and an **env allowlist**: the child sees `PATH/HOME/…` + `DSH_*` + your `passEnv` and nothing else, so `GITHUB_TOKEN` never reaches a worker. A missing wrapper is a hard error at startup and a doctor failure — never a silent unsandboxed fallback. Workers that need their own auth env must list it in `passEnv` (secret-looking names are refused, loudly).

**The worker's approval request (v1.2).** A worker that wants permission — an outward action, something the sandbox blocks — writes title / reason / requested action to `$DSH_APPROVAL_FILE` (`.dsh/approval-request.md` in its worktree) and stops. The run lands in **needs-person** whatever its exit code says; the file is consumed (moved under `.dsh/approval-requested/`) and its content becomes the structured ask on the IM approval surface (`🔑 worker requested: … · 1 requeue · 2 stop · 3 detail`); **approve resumes with the request as guidance** — a note injected into the next run's context, consumed on claim. The file is one-way (worker writes, engine reads): **informative, never authoritative** — nothing the worker writes can flip a gate by itself.

**Budget gates (v1.11).** Long tasks need limits that are **checkable facts, not the model's self-restraint**. `policy.budget` gives a ticket up to four caps — cumulative wall-clock across resumes (`maxWallMs`), runs (`maxAttempts`), a single run's output (`maxOutputBytes`), and tokens the worker reports through `$DSH_USAGE_FILE` (`maxTokens`, opt-in, one-way like the approval request). A ticket that reaches a cap is **held, never killed silently**: it lands in needs-person, `budget.exhausted` lands on the hash-chained ledger with the dimension, the usage and the cap, and the approval surface renders the hold. **A person's approval is a waiver** for that dimension — `budget.waived` on the ledger, the ticket re-armed — the witnessed-grant posture at ticket granularity. A run's timeout is capped at the remaining wall budget, so a cap holds *during* a run too; `budget.near` is recorded once per dimension as the early warning. Absent policy = inert.

**Milestone gates (v1.11).** A long task should pause for a person at **milestone boundaries**, not only at the end. The worker keeps a checklist at `$DSH_MILESTONES_FILE` (`- [x]` / `- [ ]` items — a progress report, one-way, never a permission). With `policy.milestones.enabled`, a run that succeeds while items remain **holds the ticket for a person**: the approval surface asks `🧩 reached 1/3 — 1 continue · 2 stop · 3 detail`, `1` releases the segment and the pending items become the next run's guidance, `2` stops (double-key), `3` lists progress. `ticket.milestones` and `ticket.milestone-held` land on the ledger — how far a long task got becomes evidence. Default off, and inert without the approval surface (never a stranded ticket).

**Watchdog (v0.9).** The article's §6 outside control loop, with one hard rule: it **observes and nudges — it never touches admission**; "should this continue" stays with the human approval surface. Opt-in via `policy.watchdog`: an assignment running past `stuckWorkingNudgeMs` (default 30 min) gets exactly one check-in reply in its thread — before nudging, an optional LLM consult (any OpenAI-compatible endpoint, fail-closed to the rule) can skip it when the worker's output tail shows substantive progress; a needs-person ticket waiting past `needsPersonReminderMs` (default 24 h) gets exactly one reminder — never an auto-close. The executor's group-kill timeout remains the hard stop; the Watchdog never kills runs. `health` is its read-only CLI: stage counts, oldest stuck ages, effect backlog.

And the panel (`npm run panel`, localhost — the v1.3 dashboard) shows only what needs a person — needs-person tickets, observe records marked *would accept*, the full decision log, the accept-mode switch (switching to `auto` asks you to confirm), routines with their next fire, the watchdog vitals, the doctor's checks rendered green/yellow/red, and the audit depth — every decision opens to its full trigger, every ticket to its run history and approval trail:

**Read-only beyond loopback (v1.9).** Set `PANEL_TOKEN` and the panel becomes a token-gated, **read-only** surface: every request (the page included) requires the Bearer token (header, or `?token=…` — the page attaches it to every call, so `http://host:8787/?token=…` just works), acting endpoints (`/api/mode | stop | promote | grant | revoke`) refuse with 403, and `PANEL_HOST` may then bind beyond loopback (e.g. `0.0.0.0`) — safe *because* it is read-only **and** authenticated. Binding beyond loopback **without** a token is a hard, loud refusal at startup. No token set: byte-for-byte today's loopback panel.

## Comparison

| | dispatch to CLI agents | worktrees | admission table | observe mode | host-enforced authz | IM approval digits | routines through the gate | one-command onboarding |
|---|---|---|---|---|---|---|---|---|
| Baton / Emdash / Agent Orchestrator / Claude Squad / … | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| [Paseo](https://github.com/getpaseo/paseo) — the cockpit (desktop + mobile) | ✅ | ✅ | ❌ | ❌ | ❌ (daemon ACL is cockpit access) | ❌ | ❌ | ✅ |
| [LoopForge](https://github.com/Tencent/LoopForge) — SOP delivery (Tencent) | ✅ | ✅ (sandboxes) | ❌ | ❌ | ❌ (human gates are workflow interrupts) | ❌ (own-UI gates) | ❌ | ✅ |
| dsh-superagent-prototype (official, DSH-only) | DSH sessions | ✅ | ✅ | ✅ | ✅ | ❌ (their open gap) | ✅ (11-04 — but no cron / per-routine tz / catch-up: their own gap doc) | ❌ |
| **dsh-super-agent** (this repo) | any CLI | ✅ | ✅ | ✅ | ✅ | ✅ v1.1 | ✅ v1.2 | ✅ v1.2 |

*(Category row per the [Aug 2026 roundup](https://www.augmentcode.com/tools/open-source-agent-orchestrators); individual tools evolve — check their repos.)*

Two recent heavyweights, for orientation: **Paseo** is the cockpit — drive many agents from desktop and mobile; **LoopForge** is the SOP floor — repeatable delivery with human gates in chat. Both are the power axis; neither gates *who may start work*, keeps a tamper-evident evidence chain, or grants autonomy rung by rung.

The distinction is levels: inside the DSH plugin ecosystem, 25+ plugins guard individual **tool calls** within a session — none gates **who may start work** at the ticket level.

## Star history

[![Star History Chart](https://api.star-history.com/svg?repos=vicfei/dsh-super-agent&type=Date)](https://star-history.com)

## Related

- [dsh-weknora-ops](https://github.com/vicfei/dsh-weknora-ops) — the WeKnora write path with the same philosophy: trust is structural, not persuaded
- [dsh-plugin-atlas](https://github.com/vicfei/dsh-plugin-atlas) — a live, daily-refreshed map of the whole DSH plugin ecosystem
- [deepseek-bot](https://github.com/vicfei/deepseek-bot) — a personal agent runtime guarded end-to-end by a hash-chained ledger and a constitution layer: this project guards coding agents at the gate, that one guards a personal agent over months of runtime

## Design credits

- [*Super-agent: Design Explorations*](https://mp.weixin.qq.com/s/zoS7GlReWPhfCjENGxXCdg) — DeepSeek 产品部 (Yujia Qiao et al.) — the design this project implements.
- [dsh-superagent-prototype](https://github.com/deepseek-ai/dsh-superagent-prototype) (MIT) — docs 000–008 are the specification this project follows; the admission-table semantics, observe mode and ticket stages are adapted from docs 002 and 003 with gratitude.
- [deepseek-harness](https://github.com/deepseek-ai/deepseek-harness) (MIT) — the runtime the official prototype runs on; this project deliberately does not require it.

## FAQ

**How does "any CLI executor" compare to the official DSH-only prototype?** This repo is broader on that axis — the executor is a subprocess boundary (prompt file + env + exit code), so `claude`, `codex`, `aider`, `opencode`, a DSH profile, or any shell command works as the worker. The official prototype trades that breadth for deeper DSH-session integration (session lifecycle, interaction within a session). Here, human interjection happens at the ticket level (needs-person, stop) — never inside the worker's session.

## Contributing

Issue-first, English, tests green — the full walkthrough is in [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
