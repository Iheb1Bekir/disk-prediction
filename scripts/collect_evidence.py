#!/usr/bin/env python3
"""P01 - gather the measured evidence of one pipeline run into pipeline_summary.json + SUMMARY.md, or compare two
runs (T09: small vs enlarged dataset - time, volume and tasks, no speed-up promise).

  collect_evidence.py --run-id ID --results results/runs/ID --logs logs/ID
  collect_evidence.py --compare results/runs/A results/runs/B --out results/benchmark_T09.md
Only numbers read from files written by the run are reported; a missing file is listed, never filled in.
"""
import argparse
import json
import os
import sys

FW = ("Job Counters", "Map-Reduce Framework", "File System Counters", "File Input Format Counters")
KEEP = ["Launched map tasks", "Launched reduce tasks", "Killed map tasks", "Killed reduce tasks", "Data-local map tasks", "Rack-local map tasks", "Total time spent by all map tasks (ms)",
        "Total time spent by all reduce tasks (ms)", "Map input records", "Map output records", "Map output bytes",
        "Map output materialized bytes", "Reduce input groups", "Reduce shuffle bytes", "Reduce input records",
        "Spilled Records", "CPU time spent (ms)", "GC time elapsed (ms)", "HDFS: Number of bytes read",
        "HDFS: Number of bytes written", "Bytes Read"]


def load(path, missing):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        missing.append(path)
        return None


# Hadoop only materialises a counter when it is incremented: an absent application counter is a measured 0.
APP_KEYS = {
    "tn.isima.p01.mr1.Mr1Counter": ["INPUT_LINES", "HEADER_LINES", "VALID_RECORDS", "REJECTED_RECORDS",
                                    "FILTERED_OUT_OF_SCOPE_MODEL", "CAPACITY_UNKNOWN", "CLEANED_RECORDS",
                                    "DUPLICATE_GROUPS", "DUPLICATE_RECORDS_DROPPED", "DUPLICATE_CONFLICTS", "DISKS",
                                    "DISKS_FAILED", "DISKS_DISAPPEARED", "DISKS_ACTIVE_AT_END", "DISKS_MODEL_CHANGE",
                                    "ORDER_VIOLATIONS"],
    "tn.isima.p01.mr2.Mr2Counter": ["INPUT_RECORDS", "BAD_INPUT_LINES", "FEATURE_ROWS", "LABELED_ROWS", "DISKS",
                                    "DISKS_FAILED", "DISKS_DISAPPEARED", "DISKS_ACTIVE_AT_END", "DUPLICATE_DATES",
                                    "ORDER_VIOLATIONS"],
}


def job_block(c, app_group):
    if not c:
        return None
    g = {name.strip(): vals for name, vals in c["counters"].items()}  # Hadoop group names carry trailing spaces
    fw = {k: v for grp in FW for k, v in g.get(grp, {}).items() if k in KEEP}
    extra = {name: vals for name, vals in g.items() if name.startswith(("MR1 ", "MR2 "))}
    app = {k: g.get(app_group, {}).get(k, 0) for k in APP_KEYS[app_group]}
    return {"meta": c.get("meta", {}), "elapsed_s": round(int(c.get("meta", {}).get("elapsed_ms", 0)) / 1000, 1),
            "app": app, "framework": fw, "groups": extra}


def summarize(a):
    miss = []
    res = a.results
    times = {}
    try:
        for line in open(os.path.join(a.logs, "stage_times.tsv")):
            k, v = line.rstrip("\n").split("\t")
            times[k] = int(v)
    except OSError:
        miss.append(os.path.join(a.logs, "stage_times.tsv"))
    mr1 = job_block(load(os.path.join(res, "mr1_counters.json"), miss), "tn.isima.p01.mr1.Mr1Counter")
    mr2 = job_block(load(os.path.join(res, "mr2_counters.json"), miss), "tn.isima.p01.mr2.Mr2Counter")
    ds_id = (mr1 or {}).get("meta", {}).get("dataset_id", "")
    man = load(os.path.join("results", "dataset", f"{ds_id}_manifest.json"), miss) if ds_id else None
    lake = load(os.path.join(res, "lakehouse", "vars.json"), miss)
    labels = load(os.path.join(res, "mr2_label_summary.json"), miss)
    metrics = load(os.path.join(res, "ml", "metrics.json"), miss)
    mcfg = load(os.path.join(res, "ml", "model_config.json"), miss)
    ranking = sorted(f for f in os.listdir(os.path.join(res, "ml")) if f.startswith("risk_ranking_top") and f.endswith(".csv")) \
        if os.path.isdir(os.path.join(res, "ml")) else []
    out = {
        "run_id": a.run_id, "dataset_id": ds_id, "stage_seconds": times,
        "dataset": None if not man else {"period": man["period"], "selected_models": man["selection"]["selected_models"],
                                         "disk_rule": man["selection"]["disk_rule"], **man["totals"]},
        "mr1": mr1, "mr2": mr2, "labels": labels,
        "lakehouse": lake,
        "ml": None if not metrics else {
            "split": mcfg and mcfg["split"], "rows": mcfg and mcfg["rows"], "threshold": mcfg and mcfg["threshold"],
            "random_forest": metrics["random_forest"], "baseline_majority": metrics["baseline_majority"],
            "disk_disjoint": metrics.get("disk_disjoint"), "notes": metrics.get("notes")},
        "ranking_files": ranking, "missing_evidence": miss,
    }
    with open(os.path.join(res, "pipeline_summary.json"), "w") as f:
        json.dump(out, f, indent=1)
    md = [f"# Run {a.run_id} - measured summary", "", "| Stage | Seconds |", "|---|---:|"]
    md += [f"| {k} | {v} |" for k, v in times.items()]
    if out["dataset"]:
        d = out["dataset"]
        md += ["", f"Dataset `{ds_id}`: {d['files']} daily files, {d['rows']:,} rows, {d['bytes'] / 1e6:,.1f} MB, "
                   f"{d['disks']:,} disks, {d['failed_disks']} failed disks; models {', '.join(d['selected_models'])}."]
    for name, j in (("MR1", mr1), ("MR2", mr2)):
        if j:
            fw = j["framework"]
            md += ["", f"**{name}** {j['meta'].get('job_id')}: {j['elapsed_s']} s, {fw.get('Launched map tasks')} map / "
                       f"{fw.get('Launched reduce tasks')} reduce tasks, HDFS read {fw.get('HDFS: Number of bytes read', 0) / 1e6:,.1f} MB, "
                       f"written {fw.get('HDFS: Number of bytes written', 0) / 1e6:,.1f} MB.",
                   "", "| Counter | Value |", "|---|---:|"] + [f"| {k} | {v:,} |" for k, v in j["app"].items()]
            for g, vals in j["groups"].items():
                md += [f"| *{g}* | |"] + [f"| {k} | {v:,} |" for k, v in vals.items()]
    if lake:
        md += ["", "Iceberg: " + ", ".join(f"{k}={lake[k]}" for k in sorted(lake) if k.startswith(("snap", "rows", "batch", "gold", "exported")))]
    if out["ml"]:
        md += ["", "| Model | Split | n | positives | precision | recall | F1 | false alarm rate | PR-AUC |", "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
        for m in ("baseline_majority", "random_forest"):
            for s in ("validation", "test"):
                r = out["ml"][m][s]
                f = lambda x: "n/a" if x is None else f"{x:.4f}"
                md.append(f"| {m} | {s} | {r['n']:,} | {r['positives']} | {f(r['precision'])} | {f(r['recall'])} | {f(r['f1'])} | "
                          f"{f(r['false_alarm_rate'])} | {f(r['pr_auc'])} |")
    if miss:
        md += ["", "Missing evidence files: " + ", ".join(miss)]
    with open(os.path.join(res, "SUMMARY.md"), "w") as f:
        f.write("\n".join(md) + "\n")
    print(f"[evidence] {os.path.join(res, 'pipeline_summary.json')} and SUMMARY.md written"
          + (f"; WARNING missing: {miss}" if miss else ""), flush=True)
    return 0


def compare(a):
    runs = [json.load(open(os.path.join(r, "pipeline_summary.json"))) for r in a.compare]
    rows = [("Daily files", lambda s: s["dataset"]["files"]), ("Input rows", lambda s: s["dataset"]["rows"]),
            ("Input MB (raw CSV subset)", lambda s: round(s["dataset"]["bytes"] / 1e6, 1)),
            ("Disks", lambda s: s["dataset"]["disks"]), ("Failed disks", lambda s: s["dataset"]["failed_disks"])]
    for j in ("mr1", "mr2"):
        rows += [(f"{j.upper()} wall time (s)", lambda s, j=j: s[j]["elapsed_s"]),
                 (f"{j.upper()} map tasks", lambda s, j=j: s[j]["framework"].get("Launched map tasks")),
                 (f"{j.upper()} reduce tasks", lambda s, j=j: s[j]["framework"].get("Launched reduce tasks")),
                 (f"{j.upper()} killed attempts (speculative)", lambda s, j=j: s[j]["framework"].get("Killed map tasks", 0) + s[j]["framework"].get("Killed reduce tasks", 0)),
                 (f"{j.upper()} map time all tasks (s)", lambda s, j=j: round(s[j]["framework"].get("Total time spent by all map tasks (ms)", 0) / 1000)),
                 (f"{j.upper()} reduce time all tasks (s)", lambda s, j=j: round(s[j]["framework"].get("Total time spent by all reduce tasks (ms)", 0) / 1000)),
                 (f"{j.upper()} shuffle MB", lambda s, j=j: round(s[j]["framework"].get("Reduce shuffle bytes", 0) / 1e6, 1)),
                 (f"{j.upper()} HDFS written MB", lambda s, j=j: round(s[j]["framework"].get("HDFS: Number of bytes written", 0) / 1e6, 1))]
    rows += [("MR2 feature rows", lambda s: s["mr2"]["app"].get("FEATURE_ROWS")),
             ("MR2 labeled rows", lambda s: s["mr2"]["app"].get("LABELED_ROWS"))]
    for k in ("4/8", "5/8", "6/8", "7/8"):
        rows.append((f"Stage {k} wall time (s)", lambda s, k=k: next((v for n, v in s["stage_seconds"].items() if n.startswith(k)), None)))
    md = ["# T09 - small vs enlarged dataset (measured on the same single-host cluster)", "",
          "| Measure | " + " | ".join(r["run_id"] for r in runs) + " | ratio |", "|---|" + "---:|" * (len(runs) + 1)]
    for name, fn in rows:
        vals = []
        for r in runs:
            try:
                vals.append(fn(r))
            except (KeyError, TypeError):
                vals.append(None)
        ratio = f"{vals[-1] / vals[0]:.2f}" if len(vals) == 2 and all(isinstance(v, (int, float)) and v for v in vals) else ""
        md.append(f"| {name} | " + " | ".join("n/a" if v is None else f"{v:,}" for v in vals) + f" | {ratio} |")
    md += ["", "Ratios are reported as measured. All daemons and tasks share one Docker host, so no speed-up is claimed: "
               "a larger input mostly increases map work and shuffle volume, while fixed costs (job submission, "
               "container start-up, Spark session, Iceberg commits) dominate the small run."]
    with open(a.out, "w") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id")
    ap.add_argument("--results")
    ap.add_argument("--logs")
    ap.add_argument("--compare", nargs=2)
    ap.add_argument("--out", default="results/benchmark_T09.md")
    args = ap.parse_args()
    sys.exit(compare(args) if args.compare else summarize(args))
