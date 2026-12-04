# RSI-REP-2 — representation at matched library size

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED**

Sealed 2026-12-04. Preregistered with a **private, SHA-256-committed salt**, revealed after
the run. **34,560 sealed evaluations**, 1,080 rows, 40 seeds, 3 capacities, 9 arms. 0 model
calls.

## What was asked

The line's previous record (RSI-SEL-1) concluded that selection is a real lever but the
oracle gap (~4.85 tasks) is larger, and recommended enriching the macro grammar. RSI-REP-2
tests that recommendation at **matched library size**.

## Result — the recommendation was wrong in direction

At matched library size a **depth-2 pair** representation beats a **depth-3 chunk**
representation:

| cap | PAIR_HELDOUT | CHUNK_HELDOUT | ORACLE |
|---|---|---|---|
| 12 | 0.88 | 1.70 | 11.30 |
| 24 | **8.22** | **5.30** | 20.40 |
| 36 (exploratory) | **22.38** | **8.18** | 26.05 |

Why: two-item composition multiplies **breadth**. Pair+pair spans a far larger product set
than chunk+primitive. Shallow-and-composable beats deep-and-rigid.

Gated verdict: **REPRESENTATION_AT_MATCHED_SIZE_NOT_SUPPORTED** (H1 and H5 are decisive
reversals; H2/H3/H4 are underpowered at SESOI 1.0; the oracle bound holds). The cap-36
contrast is reported as **exploratory**, not as the preregistered result.

## The blocker this identifies

The ceiling is **composable capacity**, not macro depth. The oracle sits ~12 tasks above the
best arm at cap 24. The next experiment should increase the number of **flexibly composable**
items (or the number of composition slots), not make individual items deeper.

## Prior-study defects corrected before data existed

RSI-REP-1 was frozen but **never run**. Two hard defects were found in its engine:

1. `PAIR_RANDOM` could not terminate at cap 48 — only 36 distinct two-step macros exist.
2. `solve()` composed only library items, so the six primitives were never used: chunk
   libraries and even the ORACLE ceiling were computed under a broken restriction.

RSI-REP-1 is preserved unchanged at `artifacts/rsi_rep/`. RSI-REP-2 is the corrected,
powered study.

## Tool record (honest)

- **FALSEWORK**: grade **REAL**, 0 CRITICAL/HIGH/MEDIUM findings, 20 LOW `rng_fabrication`
  review notes — the seeded generators *are* the declared substrate.
- **KEYSTONE**: an independent reference test failed on the pre-fix analyzer and passed on
  the fixed one inside the bubblewrap sandbox. The defect: a one-sided sign test labelled a
  significant reversal `UNDERPOWERED`. The signed-ledger `record` path was **not** used
  because it requires a FALSEWORK fabrication finding, which this code does not have.
- **PROOFLOOP**: live status read: 416 all-time runs, 366 confirmed, 13 fixes (6 holding,
  3 failing, 4 unproven). An on-demand `--no-ai` round returned **HTTP 503**; no new round
  was recorded. A 503 is not a pass.

## Verify

```bash
python3 verify_rsi_rep2_offline.py .
```

Re-derives the substrate, rebuilds every library from the revealed salt, recomputes all
34,560 evaluations, re-runs every decision and the verdict, and checks the manifest and
Merkle root. Tamper suite: 5/5 mutations rejected.

## Limits

Constructed permutation substrate; deterministic; the ORACLE is an upper bound only inside
the declared pair/chunk grammar; one host; same team wrote engine and verifier; **0 external
attestations**. Reachability of depth-4 targets is not general intelligence.
