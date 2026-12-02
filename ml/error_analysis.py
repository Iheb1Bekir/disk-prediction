#!/usr/bin/env python3
"""P01 - interpretation of the test-period errors of the saved model (no retraining).

* "signal" = at least one SMART error counter (5, 187, 197, 198) > 0 on day t; "silent" = all of them 0 or missing.
* event level: a failing disk is detected if at least one of its positive days (7 days before the failure) is alerted.
* false alarms: distinct disks, share with a signal, and disks that do fail later in the quarter (beyond 7 days).
Usage: error_analysis.py --model-dir artifacts/ml/<run> --export <gold export> --out results/runs/<run>/ml
"""
import argparse
import json
import os
import sys

import pandas as pd

ERR = ["smart_5_raw_last", "smart_187_raw_last", "smart_197_raw_last", "smart_198_raw_last"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", required=True)
    ap.add_argument("--export", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pred = pd.read_csv(os.path.join(a.model_dir, "test_predictions.csv.gz"), parse_dates=["obs_date"])
    cfg = json.load(open(os.path.join(a.model_dir, "model_config.json")))
    gold = pd.read_parquet(a.export, columns=["serial_number", "obs_date", "label"] + ERR)
    gold["obs_date"] = pd.to_datetime(gold["obs_date"])
    failing = set(gold.loc[gold["label"] == 1, "serial_number"])  # disks with a failure inside the quarter
    df = pred.merge(gold.drop(columns=["label"]), on=["serial_number", "obs_date"], how="left", validate="one_to_one")
    df["signal"] = (df[ERR].fillna(0) > 0).any(axis=1)
    df["cell"] = df["label"].map({1: "positive", 0: "negative"}) + "/" + df["pred"].map({1: "alert", 0: "no alert"})

    lines = [f"# Test-period error analysis ({cfg['split']['test'][0]} .. {cfg['split']['test'][1]}, threshold "
             f"{cfg['threshold']:.4f})", "", "Signal = at least one of SMART 5/187/197/198 > 0 on day t.", "",
             "| Cell | rows | distinct disks | rows with signal |", "|---|---:|---:|---:|"]
    for c, g in df.groupby("cell"):
        lines.append(f"| {c} | {len(g):,} | {g['serial_number'].nunique():,} | {g['signal'].mean():.1%} |")
    pos = df[df["label"] == 1]
    lines += ["", "| Positive rows | rows | recall |", "|---|---:|---:|"]
    for s, g in pos.groupby("signal"):
        lines.append(f"| {'with signal' if s else 'silent (all error counters 0)'} | {len(g):,} | {g['pred'].mean():.1%} |")
    ev = pos.groupby("serial_number").agg(detected=("pred", "max"), signal=("signal", "max"), days=("pred", "size"))
    lines += ["", f"Event level: {int(ev['detected'].sum())} of {len(ev)} failing disks of the test period received at least "
              f"one alert during their 7 days before failure ({ev['detected'].mean():.1%}); "
              f"{int((~ev['signal']).sum())} of these {len(ev)} disks never showed any error counter > 0 "
              f"(detected: {int(ev.loc[~ev['signal'], 'detected'].sum())}).", ""]
    fa = df[(df["label"] == 0) & (df["pred"] == 1)]
    fa_disks = set(fa["serial_number"])
    later = fa_disks & failing
    lines += [f"False alarms: {len(fa):,} rows on {len(fa_disks):,} distinct disks ({len(fa) / max(1, df['obs_date'].nunique()):.1f} "
              f"alerts per day over ~{df.groupby('obs_date').size().mean():,.0f} disks); {fa['signal'].mean():.1%} of the alerted "
              f"rows carry an error signal; {len(later)} of the alerted disks do fail later in the quarter (beyond the 7-day "
              f"horizon), i.e. counted as false alarms by the protocol although they are early warnings."]
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "error_analysis.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join("[errors] " + x for x in lines if x), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
