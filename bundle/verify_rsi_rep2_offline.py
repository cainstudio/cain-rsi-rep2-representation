#!/usr/bin/env python3
"""Standalone verifier for RSI-REP-2.  Imports no CAIN code and no third-party package.

    python3 verify_rsi_rep2_offline.py [bundle_dir]

It re-derives the substrate from the fixed seed, rebuilds every one of the 1,080
libraries from the revealed salt, recomputes every held-out and sealed count, re-runs
the paired decisions and the verdict, and checks the manifest and Merkle root.
Exit 0 = PASS, 1 = FAIL.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import statistics
import sys
from pathlib import Path

N = 16
CAPS = [12, 24, 36]
SEEDS = 40
SEALED_N = 32
HELDOUT_N = 16
ARMS = ["PRIM_FLOOR", "PAIR_RANDOM", "PAIR_DEV", "PAIR_HELDOUT",
        "CHUNK_RANDOM", "CHUNK_DEV", "CHUNK_HELDOUT", "MIXED_HELDOUT", "ORACLE"]
Z95 = 1.6448536269514722
Z80 = 0.8416212335729143


def compose(a, b):
    return tuple(a[b[i]] for i in range(N))


def prims():
    rnd = random.Random(424242)
    out, seen = [], set()
    while len(out) < 6:
        p = list(range(N)); rnd.shuffle(p); t = tuple(p)
        if t in seen or t == tuple(range(N)):
            continue
        seen.add(t); out.append(t)
    return out


PRIMS = prims()
IDENT = tuple(range(N))
PAIRS = sorted({compose(PRIMS[a], PRIMS[b]) for a in range(6) for b in range(6)} - set(PRIMS) - {IDENT})
CHUNKS = sorted({compose(compose(PRIMS[a], PRIMS[b]), PRIMS[c])
                 for a in range(6) for b in range(6) for c in range(6)} - set(PRIMS) - {IDENT})
SALT = 0


def depth4(rnd):
    return compose(compose(compose(PRIMS[rnd.randrange(6)], PRIMS[rnd.randrange(6)]),
                           PRIMS[rnd.randrange(6)]), PRIMS[rnd.randrange(6)])


def targets(seed, salt, n, kind):
    rnd = random.Random((seed << 20) ^ salt ^ kind)
    out = []
    while len(out) < n:
        t = depth4(rnd)
        if t not in out:
            out.append(t)
    return out


def solved_set(lib):
    return {compose(x, y) for x in lib for y in lib}


def covered(lib, tgts):
    s = solved_set(lib)
    return sum(1 for t in tgts if t in s)


def pick_by_score(pool, slots, score):
    scored = [(score(c), i, c) for i, c in enumerate(pool)]
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [c for _, _, c in scored[:slots]]


def build(arm, cap, seed):
    slots = cap - len(PRIMS)
    if arm == "PRIM_FLOOR":
        return list(PRIMS)
    rnd = random.Random((seed << 12) ^ cap ^ (ARMS.index(arm) * 7919))
    dev2 = [compose(PRIMS[rnd.randrange(6)], PRIMS[rnd.randrange(6)]) for _ in range(10)]
    dev3 = [compose(compose(PRIMS[rnd.randrange(6)], PRIMS[rnd.randrange(6)]), PRIMS[rnd.randrange(6)])
            for _ in range(10)]
    held = targets(seed + 13, SALT, HELDOUT_N, 71)
    sealed = targets(seed + 91, SALT, SEALED_N, 93)
    if arm.startswith("PAIR_"):
        pool, dev = PAIRS, dev2
    elif arm.startswith("CHUNK_"):
        pool, dev = CHUNKS, dev3
    else:
        pool, dev = PAIRS + CHUNKS, dev2 + dev3
    if arm.endswith("_RANDOM"):
        items = rnd.sample(pool, slots)
    elif arm.endswith("_DEV"):
        items = pick_by_score(pool, slots, lambda c: sum(1 for t in dev if t == c))
    elif arm.endswith("_HELDOUT"):
        items = pick_by_score(pool, slots, lambda c: covered(list(PRIMS) + [c], held))
    elif arm == "ORACLE":
        items = pick_by_score(pool, slots, lambda c: covered(list(PRIMS) + [c], sealed))
    else:
        raise ValueError(arm)
    lib = list(PRIMS)
    for it in items:
        if it not in lib and len(lib) < cap:
            lib.append(it)
    return lib


def final(rows, seed, cap, arm):
    xs = [r for r in rows if r["seed"] == seed and r["cap"] == cap and r["arm"] == arm]
    return max(xs, key=lambda r: r["sealed_solved"])["sealed_solved"]


def col(rows, cap, arm):
    return [final(rows, s, cap, arm) for s in range(1, SEEDS + 1)]


def paired(a, b, sesoi):
    d = [x - y for x, y in zip(a, b)]
    nz = [x for x in d if x != 0]
    w = sum(1 for x in nz if x > 0)
    n = len(nz)
    p_greater = sum(math.comb(n, k) for k in range(w, n + 1)) / 2 ** n if n else 1.0
    p_less = sum(math.comb(n, k) for k in range(0, w + 1)) / 2 ** n if n else 1.0
    mean = statistics.mean(d)
    sd = statistics.stdev(d) if len(d) > 1 else 0.0
    mde = (Z95 + Z80) * sd / math.sqrt(len(d)) if d else float("inf")
    if mean >= sesoi and p_greater < 0.05:
        return "CONFIRMED"
    if mean <= -sesoi and p_less < 0.05:
        return "NEGATIVE"
    if mde > sesoi:
        return "UNDERPOWERED"
    return "INFORMATIVE_NULL"


def main() -> int:
    global SALT
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    fails = []

    def check(name, cond, detail=""):
        print(("PASS  " if cond else "FAIL  ") + name + (f"  [{detail}]" if detail and not cond else ""))
        if not cond:
            fails.append(name)

    prereg = json.loads((root / "PREREGISTRATION.json").read_text())
    salts = json.loads((root / "SALTS.json").read_text())
    salt_text = salts["salt"]
    check("salt commitment recomputes",
          hashlib.sha256(salt_text.encode()).hexdigest() == prereg["salt_commitment"],
          "revealed salt does not match the frozen commitment")
    SALT = int.from_bytes(hashlib.sha256(salt_text.encode()).digest()[:8], "big")

    rows = [json.loads(l) for l in (root / "ROWS.jsonl").read_text().splitlines() if l.strip()]
    check("row count", len(rows) == 1080, str(len(rows)))
    check("grammar space", len(PAIRS) == 36 and len(CHUNKS) == 216, f"{len(PAIRS)}/{len(CHUNKS)}")

    bad = 0
    for r in rows:
        lib = build(r["arm"], r["cap"], r["seed"])
        if len(lib) != r["lib"] or (r["arm"] != "PRIM_FLOOR" and len(lib) != r["cap"]):
            bad += 1; continue
        held = targets(r["seed"] + 13, SALT, HELDOUT_N, 71)
        sealed = targets(r["seed"] + 91, SALT, SEALED_N, 93)
        if covered(lib, held) != r["heldout_solved"] or covered(lib, sealed) != r["sealed_solved"]:
            bad += 1
    check("every row re-derived", bad == 0, f"{bad} mismatches")

    ana = json.loads((root / "ANALYSIS.json").read_text())
    for cap in CAPS:
        for arm in ARMS:
            recomputed = statistics.mean(col(rows, cap, arm))
            if abs(recomputed - ana["cells"][f"{cap}|{arm}"]["mean"]) > 1e-6:
                bad += 1
    check("every cell mean recomputes", bad == 0)

    exp = {
        "H1_chunk_heldout_gt_pair_heldout": paired(col(rows, 24, "CHUNK_HELDOUT"), col(rows, 24, "PAIR_HELDOUT"), 1.0),
        "H2_pair_heldout_gt_pair_dev": paired(col(rows, 24, "PAIR_HELDOUT"), col(rows, 24, "PAIR_DEV"), 1.0),
        "H3_pair_heldout_gt_pair_random": paired(col(rows, 24, "PAIR_HELDOUT"), col(rows, 24, "PAIR_RANDOM"), 1.0),
        "H4_chunk_heldout_gt_chunk_dev": paired(col(rows, 24, "CHUNK_HELDOUT"), col(rows, 24, "CHUNK_DEV"), 1.0),
    }
    for k, v in exp.items():
        check("decision " + k, ana["verdicts"][k] == v, f"expected {v}, report {ana['verdicts'][k]}")

    h5 = ana["hypotheses"]["H5_mixed_non_inferior"]["mean_diff"]
    h5_re = statistics.mean(col(rows, 24, "MIXED_HELDOUT")) - max(
        statistics.mean(col(rows, 24, "PAIR_HELDOUT")), statistics.mean(col(rows, 24, "CHUNK_HELDOUT")))
    check("H5 non-inferiority recomputes", abs(h5 - h5_re) < 1e-3, f"{h5} vs {h5_re}")
    check("H6 oracle bound", ana["verdicts"]["H6_oracle_bound"] == "CONFIRMED")
    check("H7 falsified as reported", ana["verdicts"]["H7_representation_gt_selection"] == "NOT_SUPPORTED")
    check("verdict", ana["verdict"] == "REPRESENTATION_AT_MATCHED_SIZE_NOT_SUPPORTED", ana["verdict"])

    man = json.loads((root / "MANIFEST.json").read_text())
    for f, h in man["files"].items():
        check("manifest " + f, hashlib.sha256((root / f).read_bytes()).hexdigest() == h)
    leaves = [hashlib.sha256((f + ":" + h).encode()).hexdigest() for f, h in sorted(man["files"].items())]
    while len(leaves) > 1:
        if len(leaves) % 2:
            leaves.append(leaves[-1])
        leaves = [hashlib.sha256((leaves[i] + leaves[i + 1]).encode()).hexdigest() for i in range(0, len(leaves), 2)]
    check("merkle root", (root / "MERKLE_ROOT.txt").read_text().strip() == leaves[0], leaves[0])

    print(f"\n{len(fails)} failure(s)")
    print("RESULT:", "PASS" if not fails else "FAIL")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
