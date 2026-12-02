#!/usr/bin/env python3
"""T10 - compare two pipeline runs of the same profile (e.g. a first run and a rebuild from a clean environment):
SHA-256 of every raw daily file, MapReduce data counters, label audit, Iceberg row counts and, optionally, a second
training on the same gold export (determinism of the ML stage).

Usage: verify_reproducibility.py RUN_DIR_A RUN_DIR_B [--ml-repeat DIR] --out results/T10_reproducibility.md
Exit 1 if a data-level check differs. Task-attempt counters (speculative attempts) are not data and are not compared.
"""
import argparse
import json
import math
import os
import sys


def load(d, f):
    p = os.path.join(d, f)
    return json.load(open(p)) if os.path.exists(p) else None


def same(x, y, tol=1e-9):
    """Structural equality; floats equal within a relative tolerance (parallel tree averaging may change the last bit)."""
    if isinstance(x, dict) and isinstance(y, dict):
        return x.keys() == y.keys() and all(same(x[k], y[k], tol) for k in x)
    if isinstance(x, list) and isinstance(y, list):
        return len(x) == len(y) and all(same(u, v, tol) for u, v in zip(x, y))
    if isinstance(x, float) and isinstance(y, float):
        return math.isclose(x, y, rel_tol=tol, abs_tol=0.0)
    return x == y


def groups(c):
    return {k.strip(): v for k, v in c["counters"].items()} if c else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--ml-repeat", default=None, help="results dir of a second training on B's export")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = []

    def check(name, va, vb, data=True):
        rows.append((name, va, vb, va == vb, data))

    ma, mb = load(a.a, "dataset_manifest.json"), load(a.b, "dataset_manifest.json")
    if ma and mb:
        fa = {f["file"]: f["sha256"] for f in ma["files"]}
        fb = {f["file"]: f["sha256"] for f in mb["files"]}
        check("raw daily files, SHA-256 of each file", f"{len(fa)} files", f"{len(fb)} files" + ("" if fa == fb else " (hash mismatch)"))
        rows[-1] = rows[-1][:3] + (fa == fb, True)
        check("source archive SHA-256", ma["source"].get("sha256"), mb["source"].get("sha256"))
        check("selected models", ", ".join(ma["selection"]["selected_models"]), ", ".join(mb["selection"]["selected_models"]))
        for k in ("rows", "bytes", "disks", "failure_rows", "failed_disks"):
            check(f"dataset {k}", ma["totals"][k], mb["totals"][k])
    for j, grp in (("mr1", "tn.isima.p01.mr1.Mr1Counter"), ("mr2", "tn.isima.p01.mr2.Mr2Counter")):
        ga, gb = groups(load(a.a, f"{j}_counters.json")), groups(load(a.b, f"{j}_counters.json"))
        names = [grp] + sorted(n for n in set(ga) | set(gb) if n.startswith(("MR1 ", "MR2 ")))
        for g in names:
            for k in sorted(set(ga.get(g, {})) | set(gb.get(g, {}))):
                check(f"{j.upper()} {k}" if g == grp else f"{g} / {k}", ga.get(g, {}).get(k, 0), gb.get(g, {}).get(k, 0))
    la, lb = load(a.a, "mr2_label_summary.json"), load(a.b, "mr2_label_summary.json")
    if la and lb:
        for k in sorted(set(la["label_status"]) | set(lb["label_status"])):
            check(f"label audit {k}", la["label_status"].get(k, 0), lb["label_status"].get(k, 0))
    va, vb = load(a.a, "lakehouse/vars.json"), load(a.b, "lakehouse/vars.json")
    if va and vb:
        for k in ("expected_silver_rows", "expected_gold_rows", "expected_disks", "batch2_rows", "exported_rows"):
            check(f"Iceberg {k}", str(va.get(k)), str(vb.get(k)))
    ca, cb = load(a.a, "ml/model_config.json"), load(a.b, "ml/model_config.json")
    xa, xb = load(a.a, "ml/metrics.json"), load(a.b, "ml/metrics.json")
    same_ml_cfg = bool(ca and cb and ca["numeric_features"] == cb["numeric_features"] and ca["params"] == cb["params"])
    if xa and xb:
        for k in ("pr_auc", "precision", "recall", "f1", "false_alarm_rate"):
            check(f"ML test {k}" + ("" if same_ml_cfg else " (ML configuration differs)"),
                  round(xa["random_forest"]["test"][k], 6), round(xb["random_forest"]["test"][k], 6), data=same_ml_cfg)
    rep = None
    if a.ml_repeat:
        xr = load(a.ml_repeat, "metrics.json")
        rep = xr is not None and same(xr, xb)
        exact = xr == xb
        check("ML stage repeated on the same gold export: metrics.json identical" + ("" if exact else " (floats within 1e-9 relative)"),
              "pipeline training", "second training", data=True)
        rows[-1] = rows[-1][:3] + (rep, True)

    bad = [r for r in rows if r[4] and not r[3]]
    md = [f"# T10 - reproducibility check", "", f"* A = `{a.a}`", f"* B = `{a.b}`", "",
          "| Check | A | B | Identical |", "|---|---:|---:|:---:|"]
    md += [f"| {n} | {x:,} | {y:,} | {'yes' if eq else ('**NO**' if d else 'no (expected)')} |" if isinstance(x, int) and isinstance(y, int)
           else f"| {n} | {x} | {y} | {'yes' if eq else ('**NO**' if d else 'no (expected)')} |" for n, x, y, eq, d in rows]
    md += ["", f"Data-level checks: {sum(1 for r in rows if r[4])}, differences: {len(bad)}."]
    with open(a.out, "w") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
