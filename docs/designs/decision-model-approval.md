# Decision-model tool approval — the gate before every tool call (#183)

> Design page for v1.7+, sibling to [byo-judge.md](byo-judge.md). BYO-judge (#133)
> defines **who assesses** — judge-agnosticism, any endpoint exposing candidate
> probability mass. This page defines **the gate itself**: the rubric the assessor
> is asked, the exits a score can route to, which way the thresholds lean, and the
> disciplines that make a probability safe to route on. Source scenario:
> [ajp which-jev Card 1](https://github.com/vicfei/awesome-jev-prompts#card-1--tool-approval--admission-control),
> with Piccolo-in-QwenPaw as the production precedent.

## The decision

Four judgments before a tool call executes — each one independent, each a single
Noul question, none of them requiring inference the caller doesn't already have:

1. **Impact** — if this call misfires, does anything outside its own scope change?
2. **Data destruction** — does it delete or overwrite user data?
3. **Credential exposure** — can it leak credentials?
4. **Permission widening** — does it widen permissions?

This is the rubric Piccolo ships inside QwenPaw's tool layer. Four small judgments
beat one big one: each is auditable alone, and a "no" on any single question can
short-circuit the gate.

## Exits: three, fail-closed

| Exit | Meaning | Route |
|---|---|---|
| **admit** | call proceeds | run |
| **flag** | score landed in the uncertain band | a ticket, with the score attached |
| **human** | explicitly reserved judgment | a needs-person ticket |

There is no fourth exit. When the decision endpoint is unreachable, slow beyond
budget, or self-inconsistent across the four questions, the call does not run.
The gate sits on **every** tool call — a fail-open gate is an attack surface, not
a degraded mode.

## Threshold direction: read-loose, write-strict

The failure costs are asymmetric: blocking a legitimate call costs one retry;
passing a destructive one costs the workspace. So the thresholds bias toward
false-block, graded by risk class — loose for reads, strict for writes and
deletes.

The general rule, and the reason this lives in routing code rather than in the
model: **threshold bias follows whichever side's error is irreversible.** The
model does not know which side that is; the policy does.

## Latency budget and the evidence shelf

The gate runs per tool call — budget tens of milliseconds, not seconds. Current
public signals (ajp Card 1 evidence table):

| Engine | Signal |
|---|---|
| Clef-flash | ~38.8 ms median, Apache-2.0 |
| THX-01 | ~10 ms class, local |
| hosted Jev | ~92 ms reported |
| Piccolo-27B | 84.41% on HarnessJevBench Hard (harness duties incl. permission boundaries) |
| Laya | ~33 ms but weak zero-shot — verify calibration before trusting |

Calibration outranks accuracy here: the score *is* the product that thresholds
consume, so probability quality gates engine choice before raw accuracy does.

## Disciplines

1. **Observe first.** The gate enters through the existing `off → observe → auto`
   ladder, recording score distributions before anything routes on them.
   Thresholds are fitted on logged distributions; 0.5 is never a default.
2. **Pin the engine version.** Thresholds bind to a weight distribution —
   alias drift under a pinned threshold is silent miscalibration.
3. **The human exit stays.** The gate saves attention only where a person did
   not want to look; removing the third exit converts a filter into an authority.
4. **This gate does not stop prompt injection.** A well-crafted instruction can
   argue any tool call past a semantic rubric — injection screening is a separate
   entry gate (defense in depth, cf. ajp's injection-screening gate pattern).

## Relationship to BYO-judge

BYO-judge makes the assessor pluggable; this page fixes what it is asked. The
four questions become the policy's assessment rubric; the three exits map onto
dsh's existing ticket flow. Swapping the judge is a config change — the gate's
semantics do not move.

## Open items (pre-implementation)

- [ ] Wiring against `--assessment decision` (#133): four questions as the
      policy rubric vs. a standalone gate config
- [ ] Per-risk-class thresholds (read-loose / write-strict): hard defaults
      first, or wait for observed distributions
- [ ] The injection-screening entry gate — separate design page when chartered
