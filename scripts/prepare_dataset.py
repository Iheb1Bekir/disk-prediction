#!/usr/bin/env python3
"""P01 - deterministic Backblaze subset preparation (standard library only).

Steps: download (resumable) -> size + SHA-256 -> audit of every daily CSV streamed from the zip
(header, encoding, schema signature, per-model drives/failures/attribute availability; the zip
CRC-32 of each member is verified by reading it completely) -> deterministic model/disk rule ->
byte-for-byte extraction of the selected original lines (one CSV per day) -> manifests.
The source archive is never modified or decompressed to disk.

Usage: prepare_dataset.py --config config/selection.json --profile dev|full [--workdir .]
Exit codes: 0 ok, 2 integrity/config error, 3 download error.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date, datetime, timezone
from multiprocessing import Pool

MEMBER_RE = re.compile(r"(?:^|/)(\d{4}-\d{2}-\d{2})\.csv$")


def log(msg):
    print(f"[dataset] {msg}", flush=True)


def sha256_file(path, chunk=8 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def download(url, dest, expected_size):
    """Resumable download with HTTP Range; returns response metadata."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    pos = os.path.getsize(dest) if os.path.exists(dest) else 0
    if pos == expected_size:
        log(f"archive already present ({pos} bytes), no download")
        return {"downloaded": False}
    if pos > expected_size:
        raise SystemExit(f"[dataset] ERROR {dest} is larger than expected ({pos} > {expected_size})")
    headers = {"User-Agent": "p01-dataset-prep/1.0"}
    if pos:
        headers["Range"] = f"bytes={pos}-"
    log(f"downloading {url} from byte {pos}")
    req = urllib.request.Request(url, headers=headers)
    meta = {}
    with urllib.request.urlopen(req, timeout=120) as r:
        if pos and r.status != 206:
            raise SystemExit("[dataset] ERROR server ignored Range request; delete the partial file and retry")
        meta = {k: r.headers.get(k) for k in ("Last-Modified", "ETag", "Content-Length")}
        done, t0, last = pos, time.time(), 0.0
        with open(dest, "ab") as f:
            for block in iter(lambda: r.read(1 << 20), b""):
                f.write(block)
                done += len(block)
                if time.time() - last > 15:
                    last = time.time()
                    log(f"  {done / 1e6:,.0f} / {expected_size / 1e6:,.0f} MB ({(done - pos) / 1e6 / max(time.time() - t0, 1e-6):.2f} MB/s)")
    meta["downloaded"] = True
    return meta


def list_members(zf, start, end):
    out = []
    for info in zf.infolist():
        if info.filename.startswith("__MACOSX") or info.is_dir():
            continue
        m = MEMBER_RE.search(info.filename)
        if m and start <= m.group(1) <= end:
            out.append((m.group(1), info.filename, info.CRC, info.file_size, info.compress_size))
    return sorted(out)


def parse_header(raw):
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw[3:] if bom else raw
    cols = text.decode("utf-8").rstrip("\r\n").split(",")
    return cols, bom


# --------------------------------------------------------------------------- pass 1: audit
def audit_member(args):
    zip_path, day, name, attrs, required = args
    res = {"day": day, "member": name, "rows": 0, "bad_field_count": 0, "quoted_lines": 0,
           "non_utf8_lines": 0, "date_mismatch": 0, "models": {}}
    with zipfile.ZipFile(zip_path) as zf, zf.open(name) as fh:
        cols, bom = parse_header(fh.readline())
        res.update(bom=bom, ncols=len(cols), schema=hashlib.sha1(",".join(cols).encode()).hexdigest()[:12],
                   columns=cols, missing_required=[c for c in required if c not in cols],
                   missing_attributes=[a for a in attrs if a not in cols])
        idx = {c: i for i, c in enumerate(cols)}
        i_date, i_model, i_fail, i_ser = idx["date"], idx["model"], idx["failure"], idx["serial_number"]
        a_idx = [(a, idx[a]) for a in attrs if a in idx]
        ncols, bday = len(cols), day.encode()
        models = defaultdict(lambda: {"rows": 0, "failures": 0, "nonnull": defaultdict(int), "serials": 0})
        for line in fh:  # reading to EOF makes zipfile verify the member CRC-32
            res["rows"] += 1
            if b'"' in line:
                res["quoted_lines"] += 1
            p = line.rstrip(b"\r\n").split(b",")
            if len(p) != ncols:
                res["bad_field_count"] += 1
                continue
            try:
                p[i_model].decode("utf-8")
            except UnicodeDecodeError:
                res["non_utf8_lines"] += 1
            if p[i_date] != bday:
                res["date_mismatch"] += 1
            st = models[p[i_model]]
            st["rows"] += 1
            if p[i_fail] == b"1":
                st["failures"] += 1
            nn = st["nonnull"]
            for a, i in a_idx:
                if p[i]:
                    nn[a] += 1
    res["models"] = {m.decode("utf-8", "replace"): {"rows": v["rows"], "failures": v["failures"],
                                                     "nonnull": dict(v["nonnull"])} for m, v in models.items()}
    return res


# --------------------------------------------------------------------------- pass 2: extract
def keep_serial(serial, seed, rate):
    if rate >= 1.0:
        return True
    h = hashlib.sha256(seed.encode() + b":" + serial).digest()
    return int.from_bytes(h[:8], "big") / 2 ** 64 < rate


def extract_member(args):
    zip_path, day, name, out_dir, models, seed, rate = args
    models = {m.encode() for m in models}
    out_path = os.path.join(out_dir, f"{day}.csv")
    tmp = out_path + ".tmp"
    h, rows, failures, serials, kept = hashlib.sha256(), 0, [], set(), {}
    with zipfile.ZipFile(zip_path) as zf, zf.open(name) as fh, open(tmp, "wb") as out:
        header = fh.readline()
        out.write(header)
        h.update(header)
        idx = {c: i for i, c in enumerate(parse_header(header)[0])}
        i_model, i_ser, i_fail = idx["model"], idx["serial_number"], idx["failure"]
        for line in fh:
            p = line.split(b",", max(i_model, i_ser, i_fail) + 1)
            if len(p) <= max(i_model, i_ser, i_fail) or p[i_model] not in models:
                continue
            s = p[i_ser]
            k = kept.get(s)
            if k is None:
                k = kept[s] = keep_serial(s, seed, rate)
            if not k:
                continue
            out.write(line)  # original bytes, unmodified
            h.update(line)
            rows += 1
            serials.add(s.decode())
            if p[i_fail] == b"1":
                failures.append(s.decode())
    os.replace(tmp, out_path)
    return {"day": day, "file": f"{day}.csv", "member": name, "rows": rows, "bytes": os.path.getsize(out_path),
            "sha256": h.hexdigest(), "serials": serials, "failures": failures}


def select_models(audit, cfg):
    rule, attrs = cfg["model_rule"], cfg["attributes"]
    first_day = audit[0]["day"]
    agg = defaultdict(lambda: {"rows": 0, "failures": 0, "nonnull": defaultdict(int), "drives_first_day": 0,
                               "drives_last_day": 0})
    for r in audit:
        for m, v in r["models"].items():
            a = agg[m]
            a["rows"] += v["rows"]
            a["failures"] += v["failures"]
            for k, n in v["nonnull"].items():
                a["nonnull"][k] += n
            if r["day"] == first_day:
                a["drives_first_day"] = v["rows"]
            if r is audit[-1]:
                a["drives_last_day"] = v["rows"]
    table = []
    for m, a in agg.items():
        avail = {k: round(a["nonnull"].get(k, 0) / a["rows"], 6) for k in attrs}
        eligible = a["drives_first_day"] >= rule["min_drives_first_day"] and min(avail.values()) >= rule["min_attr_availability"]
        table.append({"model": m, "rows": a["rows"], "failures": a["failures"], "drives_first_day": a["drives_first_day"],
                      "drives_last_day": a["drives_last_day"], "min_attr_availability": min(avail.values()),
                      "availability": avail, "eligible": eligible})
    table.sort(key=lambda t: (-t["failures"], t["model"]))
    selected = [t["model"] for t in table if t["eligible"]][: rule["max_models"]]
    return table, selected


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/selection.json")
    ap.add_argument("--profile", default="full")
    ap.add_argument("--workdir", default=".")
    ap.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 2))
    args = ap.parse_args()
    os.chdir(args.workdir)
    cfg_bytes = open(args.config, "rb").read()
    cfg = json.loads(cfg_bytes)
    if args.profile not in cfg["profiles"]:
        sys.exit(f"[dataset] ERROR unknown profile {args.profile}")
    prof, src = cfg["profiles"][args.profile], cfg["source"]
    start, end = cfg["period"]["start"], prof["period_end"]
    dataset_id = f"bb{src['quarter'].lower()}_{args.profile}"
    out_dir = os.path.join("data", "raw", dataset_id)
    man_dir = os.path.join("data", "manifests")
    os.makedirs(man_dir, exist_ok=True)
    t0 = time.time()

    # 1. download + integrity --------------------------------------------------------------
    try:
        dl_meta = download(src["url"], src["file"], src["expected_size_bytes"])
    except OSError as e:
        log(f"ERROR download failed: {e}")
        return 3
    size = os.path.getsize(src["file"])
    if size != src["expected_size_bytes"]:
        log(f"ERROR size {size} != expected {src['expected_size_bytes']}")
        return 2
    sha_path = src["file"] + ".sha256"
    log("computing SHA-256 of the source archive ...")
    zip_sha = sha256_file(src["file"])
    if os.path.exists(sha_path):
        recorded = open(sha_path).read().split()[0]
        if recorded != zip_sha:
            log(f"ERROR source archive changed: recorded {recorded}, now {zip_sha}")
            return 2
        log(f"source SHA-256 matches the recorded value {zip_sha}")
    else:
        with open(sha_path, "w") as f:
            f.write(f"{zip_sha}  {os.path.basename(src['file'])}\n")
        log(f"source SHA-256 recorded: {zip_sha}")
    cfg_sha = hashlib.sha256(cfg_bytes).hexdigest()
    script_sha = sha256_file(os.path.abspath(__file__))

    # cached result? ----------------------------------------------------------------------------
    man_path = os.path.join(out_dir, "_MANIFEST.json")
    if os.path.exists(man_path):
        man = json.load(open(man_path))
        if (man["source"]["sha256"] == zip_sha and man["selection"]["config_sha256"] == cfg_sha
                and man["selection"]["script_sha256"] == script_sha
                and all(os.path.exists(os.path.join(out_dir, f["file"])) and sha256_file(os.path.join(out_dir, f["file"])) == f["sha256"]
                        for f in man["files"])):
            log(f"subset {dataset_id} already prepared and verified ({man['totals']['rows']:,} rows) -> reuse")
            print(json.dumps({"dataset_id": dataset_id, "out_dir": out_dir, **man["totals"]}))
            return 0
        log("existing manifest does not match the current source/config/script -> rebuilding subset")

    with zipfile.ZipFile(src["file"]) as zf:
        all_members = list_members(zf, "0000", "9999")
    members = [m for m in all_members if cfg["period"]["start"] <= m[0] <= cfg["period"]["end"]]
    log(f"zip contains {len(all_members)} daily CSV members; {len(members)} in the quarter period")

    # 2. audit (cached by source sha + attributes) ------------------------------------------
    audit_path = os.path.join(man_dir, f"audit_{src['quarter']}.json")
    audit_key = hashlib.sha256((zip_sha + json.dumps(cfg["attributes"]) + json.dumps(cfg["required_columns"])).encode()).hexdigest()
    audit = None
    if os.path.exists(audit_path):
        cached = json.load(open(audit_path))
        if cached.get("key") == audit_key:
            audit = cached["files"]
            log(f"schema/model audit reused from {audit_path}")
    if audit is None:
        log(f"auditing {len(members)} files with {args.workers} workers (CRC-32 checked on full read) ...")
        ta = time.time()
        with Pool(args.workers) as pool:
            audit = pool.map(audit_member, [(src["file"], d, n, cfg["attributes"], cfg["required_columns"]) for d, n, *_ in members])
        log(f"audit done in {time.time() - ta:.0f}s")
        json.dump({"key": audit_key, "files": audit}, open(audit_path, "w"))
    bad = [a for a in audit if a["missing_required"]]
    if bad:
        log(f"ERROR required columns missing in {[a['day'] for a in bad]}")
        return 2
    schemas = sorted({a["schema"] for a in audit})
    table, selected = select_models(audit, cfg)
    if not selected:
        log("ERROR no model satisfies the selection rule")
        return 2
    schema_audit = {
        "files": len(audit), "rows": sum(a["rows"] for a in audit), "distinct_schemas": len(schemas),
        "schema_signatures": schemas, "columns_first_file": audit[0]["ncols"],
        "files_with_bom": sum(a["bom"] for a in audit), "lines_with_quotes": sum(a["quoted_lines"] for a in audit),
        "rows_bad_field_count": sum(a["bad_field_count"] for a in audit),
        "rows_non_utf8_model": sum(a["non_utf8_lines"] for a in audit),
        "rows_date_not_matching_file": sum(a["date_mismatch"] for a in audit),
        "files_missing_attribute_columns": {a["day"]: a["missing_attributes"] for a in audit if a["missing_attributes"]},
        "distinct_models": len(table),
    }
    log(f"audit: {schema_audit['files']} files, {schema_audit['rows']:,} rows, {len(schemas)} schema(s), "
        f"{schema_audit['distinct_models']} models, bad rows {schema_audit['rows_bad_field_count']}")
    log("top models by failures (eligible = rule satisfied):")
    for t in table[:12]:
        log(f"  {t['model']:<24} drives_d1={t['drives_first_day']:>6} rows={t['rows']:>9,} failures={t['failures']:>4} "
            f"min_avail={t['min_attr_availability']:.3f} eligible={t['eligible']}")
    log(f"selected models: {selected}")

    # 3. extraction ---------------------------------------------------------------------------
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(out_dir):
        os.remove(os.path.join(out_dir, f))
    sel_members = [m for m in members if start <= m[0] <= end]
    log(f"extracting {len(sel_members)} daily files ({start}..{end}), disk sample rate {prof['disk_sample_rate']} seed '{prof['seed']}' ...")
    te = time.time()
    with Pool(args.workers) as pool:
        files = pool.map(extract_member, [(src["file"], d, n, out_dir, selected, prof["seed"], prof["disk_sample_rate"])
                                          for d, n, *_ in sel_members])
    log(f"extraction done in {time.time() - te:.0f}s")
    disks, failed, fail_rows = set(), {}, 0
    for f in files:
        disks |= f.pop("serials")
        fl = f.pop("failures")
        fail_rows += len(fl)
        for s in fl:
            failed.setdefault(s, f["day"])
    rows = sum(f["rows"] for f in files)
    totals = {"files": len(files), "rows": rows, "bytes": sum(f["bytes"] for f in files), "disks": len(disks),
              "failure_rows": fail_rows, "failed_disks": len(failed),
              "failure_row_proportion": round(fail_rows / rows, 8) if rows else None,
              "failed_disk_proportion": round(len(failed) / len(disks), 6) if disks else None}
    manifest = {
        "dataset_id": dataset_id, "profile": args.profile, "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": {"name": src["name"], "page": src["page"], "url": src["url"], "file": src["file"], "size_bytes": size,
                   "sha256": zip_sha, "http": dl_meta, "members_total": len(all_members), "zip_crc_verified": True,
                   "reference_figures_from_pdf": "90 daily CSV files, ~1.02 GB compressed, ~10.89 GB decompressed (published by Backblaze)"},
        "period": {"start": start, "end": end},
        "schema_audit": schema_audit,
        "selection": {"config_sha256": cfg_sha, "script_sha256": script_sha, "attributes": cfg["attributes"],
                      "model_rule": cfg["model_rule"], "selected_models": selected,
                      "disk_rule": {"sample_rate": prof["disk_sample_rate"], "seed": prof["seed"],
                                    "method": "keep serial if int(sha256(seed + ':' + serial)[:8]) / 2^64 < rate (rate 1.0 = all disks)"},
                      "model_audit": [t for t in table if t["eligible"] or t["failures"] >= 5][:30]},
        "totals": totals,
        "failed_disks": dict(sorted(failed.items())),
        "files": files,
    }
    with open(man_path, "w") as f:
        json.dump(manifest, f, indent=1)
    log(f"subset {dataset_id}: {totals['files']} files, {rows:,} rows, {totals['bytes'] / 1e6:,.1f} MB, {len(disks):,} disks, "
        f"{len(failed)} failed disks (failure rows {fail_rows}) in {time.time() - t0:.0f}s")
    print(json.dumps({"dataset_id": dataset_id, "out_dir": out_dir, **totals}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
