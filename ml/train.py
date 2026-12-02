#!/usr/bin/env python3
"""P01 - classical ML on the controlled export of the gold Iceberg table.

Baseline: DummyClassifier(most_frequent). Model: RandomForestClassifier (zero-inflated, heavy-tailed SMART counters,
threshold effects, no scaling needed). Chronological split train | purge | validation | purge | test on labeled
observation dates (purge >= 7-day horizon). Imputation (+ missing indicators) and one-hot encoding are fitted on the
training period only (sklearn Pipeline); negative under-sampling is applied to the training period only.
Censored rows (label NULL) are never used as negatives.
"""
import argparse
import hashlib
import json
import os
import platform
import sys
import time
from datetime import timedelta

import joblib
import matplotlib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (average_precision_score, confusion_matrix, f1_score, precision_recall_curve,
                             precision_score, recall_score, roc_auc_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

cat_cols = ["model"]
NON_FEATURES = {"serial_number", "obs_date", "model", "label", "label_status", "dataset_id", "mr2_run_id", "ingested_at"}
FORBIDDEN = {"failure", "label", "label_status", "serial_number", "days_to_failure"}


def log(msg):
    print(f"[ml] {msg}", flush=True)


def split_periods(dates, fractions, purge):
    d0, d1 = dates.min(), dates.max()
    usable = (d1 - d0).days + 1 - 2 * purge
    if usable < 3:
        raise SystemExit(f"[ml] ERROR {usable + 2 * purge} labeled days: too few for train/validation/test with {purge}-day purges")
    n_train = int(round(fractions[0] * usable))
    n_val = max(1, int(round(fractions[1] * usable)))
    train = (d0, d0 + timedelta(days=n_train - 1))
    val = (train[1] + timedelta(days=purge + 1), train[1] + timedelta(days=purge + n_val))
    test = (val[1] + timedelta(days=purge + 1), d1)
    return {"train": train, "validation": val, "test": test}


def evaluate(y, score, thr):
    y = np.asarray(y)
    pred = (score >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    both = len(np.unique(y)) == 2
    order = np.argsort(-score, kind="stable")
    return {
        "n": int(len(y)), "positives": int(y.sum()), "prevalence": float(y.mean()) if len(y) else None,
        "threshold": float(thr),
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "f1": float(f1_score(y, pred, zero_division=0)),
        "false_alarm_rate": float(fp / (fp + tn)) if fp + tn else None,
        "pr_auc": float(average_precision_score(y, score)) if both else None,
        "roc_auc": float(roc_auc_score(y, score)) if both else None,
        "precision_at_100": float(y[order[:100]].mean()) if len(y) else None,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def bootstrap_pr_auc(df, score, n, seed):
    """95% interval of PR-AUC by resampling disks (rows of a disk are dependent)."""
    if df["label"].nunique() < 2:
        return None
    rng = np.random.default_rng(seed)
    groups = list(df.reset_index(drop=True).groupby("serial_number").indices.values())
    y = df["label"].to_numpy()
    vals = []
    for _ in range(n):
        idx = np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])
        if y[idx].min() != y[idx].max():
            vals.append(average_precision_score(y[idx], score[idx]))
    return {"resamples": len(vals), "pr_auc_p2_5": float(np.percentile(vals, 2.5)), "pr_auc_p97_5": float(np.percentile(vals, 97.5))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="ml/config.json")
    ap.add_argument("--export", required=True, help="Parquet export of the gold Iceberg table")
    ap.add_argument("--lakehouse-vars", default=None)
    ap.add_argument("--out", required=True, help="model artifacts directory")
    ap.add_argument("--results", required=True, help="small results directory (metrics, figures, rankings)")
    a = ap.parse_args()
    cfg = json.load(open(a.config))
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(a.results, exist_ok=True)
    lh = json.load(open(a.lakehouse_vars)) if a.lakehouse_vars and os.path.exists(a.lakehouse_vars) else {}

    df = pd.read_parquet(a.export)
    log(f"loaded gold export {a.export}: {len(df):,} rows x {df.shape[1]} columns (gold snapshot {lh.get('gold_snapshot')})")
    if "failure" in df.columns:
        raise SystemExit("[ml] ERROR the failure column must never reach the model input")
    df["obs_date"] = pd.to_datetime(df["obs_date"])
    df = df.sort_values(["obs_date", "serial_number"], kind="stable").reset_index(drop=True)
    excluded = cfg.get("exclude_features", [])
    num = [c for c in df.columns if c not in NON_FEATURES and c not in excluded and pd.api.types.is_numeric_dtype(df[c])]
    log(f"model inputs: {len(num)} numeric + {cat_cols}; excluded by configuration: {excluded}")
    cat = cat_cols
    assert not (set(num + cat) & FORBIDDEN), "leakage: forbidden column among features"
    lab = df[df["label"].notna()].copy()
    lab["label"] = lab["label"].astype(int)
    censored = int(df["label"].isna().sum())
    log(f"labeled rows {len(lab):,} (positives {int(lab['label'].sum()):,}); censored rows excluded from training/evaluation: {censored:,}")

    P = split_periods(lab["obs_date"], cfg["split_fractions"], cfg["purge_days"])
    assert cfg["purge_days"] >= cfg["horizon_days"], "purge must cover the label horizon"
    assert (P["validation"][0] - P["train"][1]).days > cfg["purge_days"] and (P["test"][0] - P["validation"][1]).days > cfg["purge_days"]
    parts = {k: lab[(lab["obs_date"] >= s) & (lab["obs_date"] <= e)] for k, (s, e) in P.items()}
    for k, (s, e) in P.items():
        log(f"  {k:<10} {s.date()} .. {e.date()}  rows {len(parts[k]):>9,}  positives {int(parts[k]['label'].sum()):>5}  "
            f"disks {parts[k]['serial_number'].nunique():>6,}")
    log(f"  purge gaps: {(P['validation'][0] - P['train'][1]).days - 1} and {(P['test'][0] - P['validation'][1]).days - 1} days "
        f"(label horizon {cfg['horizon_days']} days)")
    shared = len(set(parts["train"]["serial_number"]) & set(parts["test"]["serial_number"]))
    log(f"  disks present in both train and test periods: {shared:,} (same-disk optimism risk, see disk-disjoint check)")

    tr = parts["train"]
    rng = np.random.default_rng(cfg["seed"])
    keep = (tr["label"] == 1).to_numpy() | (rng.random(len(tr)) < cfg["negative_sample_rate_train"])
    tr_s = tr[keep]
    log(f"training sample: all {int(tr['label'].sum())} positives + {cfg['negative_sample_rate_train']:.0%} of negatives "
        f"-> {len(tr_s):,} rows (train period only)")

    pre = ColumnTransformer([("num", SimpleImputer(strategy="median", add_indicator=True), num),
                             ("cat", OneHotEncoder(handle_unknown="ignore"), cat)], remainder="drop")
    rf = Pipeline([("pre", pre), ("clf", RandomForestClassifier(**cfg["random_forest"]))])
    base = Pipeline([("pre", clone(pre)), ("clf", DummyClassifier(strategy="most_frequent"))])
    t0 = time.time()
    rf.fit(tr_s[num + cat], tr_s["label"])
    fit_s = time.time() - t0
    base.fit(tr_s[num + cat], tr_s["label"])
    log(f"RandomForest fitted in {fit_s:.1f}s; baseline fitted (always predicts class {base.named_steps['clf'].classes_[np.argmax(base.named_steps['clf'].class_prior_)]})")

    scores = {k: rf.predict_proba(parts[k][num + cat])[:, 1] for k in ("validation", "test")}
    yv = parts["validation"]["label"].to_numpy()
    thr = 0.5
    if yv.sum() > 0:
        p, r, t = precision_recall_curve(yv, scores["validation"])
        f1 = 2 * p[:-1] * r[:-1] / np.clip(p[:-1] + r[:-1], 1e-12, None)
        thr = float(t[int(np.nanargmax(f1))])
    log(f"decision threshold (max F1 on validation): {thr:.4f}")

    res = {"random_forest": {}, "baseline_majority": {}}
    for k in ("validation", "test"):
        y = parts[k]["label"].to_numpy()
        res["random_forest"][k] = evaluate(y, scores[k], thr)
        res["baseline_majority"][k] = evaluate(y, base.predict_proba(parts[k][num + cat])[:, 1], 0.5)
    te = parts["test"].assign(score=scores["test"])
    res["random_forest"]["test_bootstrap_by_disk"] = bootstrap_pr_auc(te, scores["test"], cfg["bootstrap_resamples"], cfg["seed"])
    res["test_by_model"] = {m: evaluate(g["label"].to_numpy(), g["score"].to_numpy(), thr) for m, g in te.groupby("model")}
    te["history_bucket"] = pd.cut(te["history_days"], [-1, 6, 29, 10_000], labels=["<7d", "7-29d", ">=30d"])
    res["test_by_history"] = {str(b): evaluate(g["label"].to_numpy(), g["score"].to_numpy(), thr)
                              for b, g in te.groupby("history_bucket", observed=True)}

    # complementary disk-disjoint evaluation (train on 70% of disks, test on the other 30%, same periods)
    share = cfg["disk_disjoint_train_share"]
    grp = lambda s: int(hashlib.sha256(f"{cfg['seed']}:{s}".encode()).hexdigest()[:8], 16) / 2 ** 32 < share
    in_a = tr_s["serial_number"].map(grp)
    te_b = parts["test"][~parts["test"]["serial_number"].map(grp)]
    rf_dd = clone(rf).fit(tr_s[in_a][num + cat], tr_s[in_a]["label"])
    res["disk_disjoint"] = {"train_disks_share": share, "test": evaluate(te_b["label"].to_numpy(),
                                                                        rf_dd.predict_proba(te_b[num + cat])[:, 1], thr)}

    for name, r in (("RandomForest", res["random_forest"]), ("Baseline", res["baseline_majority"])):
        for k in ("validation", "test"):
            m = r[k]
            log(f"{name:<12} {k:<10} n={m['n']:>8,} pos={m['positives']:>4} P={m['precision']:.3f} R={m['recall']:.3f} "
                f"F1={m['f1']:.3f} FAR={m['false_alarm_rate'] if m['false_alarm_rate'] is None else round(m['false_alarm_rate'], 5)} "
                f"PR-AUC={m['pr_auc'] if m['pr_auc'] is None else round(m['pr_auc'], 4)} CM={m['confusion_matrix']}")
    dd = res["disk_disjoint"]["test"]
    log(f"disk-disjoint test: n={dd['n']:,} pos={dd['positives']} PR-AUC={dd['pr_auc']} R={dd['recall']:.3f} P={dd['precision']:.3f}")
    notes = []
    tp_ = res["random_forest"]["test"]["positives"]
    if tp_ < 30:
        notes.append(f"Only {tp_} positive test rows: precision/recall/PR-AUC have a high variance (see bootstrap interval).")
    notes.append("Rows of one failing disk are dependent (up to 7 positive days per failure): row-level metrics overstate the number of independent events.")
    notes.append("Training negatives were under-sampled: scores rank risk but are not calibrated probabilities.")
    res["notes"] = notes

    # ---------------------------------------------------------------- artifacts
    imp_names = rf.named_steps["pre"].get_feature_names_out()
    importances = sorted(zip(imp_names, rf.named_steps["clf"].feature_importances_), key=lambda x: -x[1])
    joblib.dump(rf, os.path.join(a.out, "model.joblib"))
    joblib.dump(rf.named_steps["pre"], os.path.join(a.out, "preprocessor.joblib"))
    joblib.dump(base, os.path.join(a.out, "baseline.joblib"))
    model_cfg = {
        "model": "RandomForestClassifier", "params": cfg["random_forest"], "baseline": "DummyClassifier(most_frequent)",
        "numeric_features": num, "categorical_features": cat, "excluded_features": excluded,
        "exclusion_reason": cfg.get("exclude_reason"), "threshold": thr, "threshold_rule": cfg["threshold_rule"],
        "horizon_days": cfg["horizon_days"], "purge_days": cfg["purge_days"],
        "split": {k: [str(s.date()), str(e.date())] for k, (s, e) in P.items()},
        "rows": {k: int(len(v)) for k, v in parts.items()}, "train_rows_after_sampling": int(len(tr_s)),
        "negative_sample_rate_train": cfg["negative_sample_rate_train"], "seed": cfg["seed"],
        "censored_rows_excluded": censored, "fit_seconds": round(fit_s, 2),
        "lineage": {"export": a.export, "gold_snapshot": lh.get("gold_snapshot"), "run_id": lh.get("run_id"),
                    "dataset_id": lh.get("dataset_id"), "exported_rows": lh.get("exported_rows")},
        "versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__, "pandas": pd.__version__,
                     "numpy": np.__version__},
        "top_feature_importances": [[n, round(float(v), 5)] for n, v in importances[:15]],
        "warning": cfg["warning"],
    }
    for d in (a.out, a.results):
        json.dump(model_cfg, open(os.path.join(d, "model_config.json"), "w"), indent=1)
        json.dump(res, open(os.path.join(d, "metrics.json"), "w"), indent=1)
    cm = res["random_forest"]["test"]["confusion_matrix"]
    pd.DataFrame([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]], index=["actual_0", "actual_1"],
                 columns=["pred_0", "pred_1"]).to_csv(os.path.join(a.results, "confusion_matrix_test.csv"))
    te_out = te[["serial_number", "obs_date", "model", "label", "score"]].assign(pred=(te["score"] >= thr).astype(int))
    te_out.to_csv(os.path.join(a.out, "test_predictions.csv.gz"), index=False, float_format="%.6f")
    last = te[te["obs_date"] == te["obs_date"].max()].sort_values("score", ascending=False).head(cfg["top_n"])
    last_cols = ["serial_number", "obs_date", "model", "score", "label"] + [c for c in num if c.endswith("_last")]
    last[last_cols].assign(obs_date=last["obs_date"].dt.date, warning="EXPERIMENTAL").to_csv(
        os.path.join(a.results, "risk_ranking_test_lastday.csv"), index=False, float_format="%.4f")
    log(f"last test day {te['obs_date'].max().date()}: top-{cfg['top_n']} contains {int(last['label'].sum())} disks that fail within 7 days")

    # ---------------------------------------------------------------- figures
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    for i, k in enumerate(("validation", "test")):
        y = parts[k]["label"].to_numpy()
        if y.sum() > 0:
            p, r, _ = precision_recall_curve(y, scores[k])
            ax[i].plot(r, p, label=f"RandomForest (AP={res['random_forest'][k]['pr_auc']:.3f})")
        ax[i].axhline(y.mean(), color="gray", ls="--", label=f"baseline / prevalence ({y.mean():.4f})")
        ax[i].set(title=f"Precision-recall - {k}", xlabel="recall", ylabel="precision", xlim=(0, 1), ylim=(0, 1.02))
        ax[i].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(a.results, "pr_curves.png"), dpi=110)
    fig, ax = plt.subplots(figsize=(4.2, 3.6))
    ax.imshow([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]], cmap="Blues")
    for (i, j), v in np.ndenumerate([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]]):
        ax.text(j, i, f"{v:,}", ha="center", va="center", color="black")
    ax.set(xticks=[0, 1], yticks=[0, 1], xticklabels=["pred 0", "pred 1"], yticklabels=["actual 0", "actual 1"],
           title=f"Test confusion matrix (thr={thr:.3f})")
    fig.tight_layout()
    fig.savefig(os.path.join(a.results, "confusion_matrix_test.png"), dpi=110)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    top = importances[:15][::-1]
    ax.barh([n.replace("num__", "").replace("cat__", "") for n, _ in top], [v for _, v in top], color="#4c72b0")
    ax.set(title="RandomForest impurity importance (top 15, not causal)", xlabel="importance")
    fig.tight_layout()
    fig.savefig(os.path.join(a.results, "feature_importance.png"), dpi=110)
    log(f"saved model, preprocessor, config and metrics to {a.out} and {a.results}")


if __name__ == "__main__":
    sys.exit(main())
