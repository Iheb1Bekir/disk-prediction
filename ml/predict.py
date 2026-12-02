#!/usr/bin/env python3
"""P01 - reload the saved model and score new eligible processed observations (gold rows), producing a Top-N
disk risk ranking with the available SMART measurements and an explicit experimental-score warning.

Usage: predict.py --model-dir artifacts/ml/<run> --input <gold export parquet dir | csv> [--date YYYY-MM-DD]
                  [--top-n 25] --out <dir>        exit 2 if the input lacks the model's feature columns.
"""
import argparse
import hashlib
import json
import os
import sys

import joblib
import pandas as pd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", required=True)
    ap.add_argument("--input", required=True)
    ap.add_argument("--date", default=None, help="scoring date (default: latest date in the input)")
    ap.add_argument("--top-n", type=int, default=25)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(a.model_dir, "model_config.json")))
    model = joblib.load(os.path.join(a.model_dir, "model.joblib"))
    feats = cfg["numeric_features"] + cfg["categorical_features"]
    print(f"[predict] model {type(model.named_steps['clf']).__name__} reloaded from {a.model_dir} "
          f"({len(feats)} input columns, threshold {cfg['threshold']:.4f})", flush=True)
    df = pd.read_csv(a.input) if a.input.endswith(".csv") else pd.read_parquet(a.input)
    missing = sorted(set(feats + ["serial_number", "obs_date"]) - set(df.columns))
    if missing:
        print(f"[predict] ERROR input lacks required columns: {missing}", file=sys.stderr)
        return 2
    df["obs_date"] = pd.to_datetime(df["obs_date"])
    day = pd.Timestamp(a.date) if a.date else df["obs_date"].max()
    cand = df[df["obs_date"] == day].copy()
    if cand.empty:
        print(f"[predict] ERROR no observation on {day.date()}", file=sys.stderr)
        return 2
    cand["risk_score"] = model.predict_proba(cand[feats])[:, 1]
    cand = cand.sort_values(["risk_score", "serial_number"], ascending=[False, True]).head(a.top_n)
    smart = [c for c in cfg["numeric_features"] if c.endswith("_last")]
    out = pd.DataFrame({
        "rank": range(1, len(cand) + 1),
        "serial_number": cand["serial_number"].to_numpy(),
        "disk_pseudo": [hashlib.sha256(s.encode()).hexdigest()[:12] for s in cand["serial_number"]],
        "obs_date": cand["obs_date"].dt.date.to_numpy(),
        "model": cand["model"].to_numpy(),
        "risk_score": cand["risk_score"].round(4).to_numpy(),
        "above_threshold": (cand["risk_score"] >= cfg["threshold"]).to_numpy(),
    })
    for c in smart:
        out[c] = cand[c].to_numpy()
    out["outcome_status"] = cand["label_status"].to_numpy() if "label_status" in cand else "unknown"
    out["warning"] = "EXPERIMENTAL"
    os.makedirs(a.out, exist_ok=True)
    stem = f"risk_ranking_top{a.top_n}_{day.date()}"
    out.to_csv(os.path.join(a.out, stem + ".csv"), index=False)
    with open(os.path.join(a.out, stem + ".md"), "w") as f:
        f.write(f"# Top-{a.top_n} disk risk ranking - {day.date()}\n\n> **{cfg['warning']}**\n\n")
        f.write(f"Scored {int((df['obs_date'] == day).sum()):,} eligible observations of {day.date()} with the model reloaded "
                f"from `{a.model_dir}` (gold snapshot {cfg['lineage'].get('gold_snapshot')}).\n\n")
        show = out.drop(columns=["serial_number"])
        f.write("| " + " | ".join(show.columns) + " |\n|" + "---|" * len(show.columns) + "\n")
        for r in show.itertuples(index=False):
            f.write("| " + " | ".join("" if pd.isna(x) else str(x) for x in r) + " |\n")
    print(f"[predict] scored {int((df['obs_date'] == day).sum()):,} observations of {day.date()}; top-{a.top_n} written to "
          f"{os.path.join(a.out, stem + '.csv')}", flush=True)
    print(out.head(10).drop(columns=["warning"]).to_string(index=False), flush=True)
    print(f"[predict] WARNING: {cfg['warning']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
