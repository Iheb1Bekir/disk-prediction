#!/usr/bin/env python3
"""Re-reads every raw file of a dataset from HDFS (WebHDFS) and compares size + SHA-256 with its manifest.
Usage: hdfs_verify_raw.py <manifest.json> <hdfs_dir>     exit 0 = identical, 2 = mismatch."""
import hashlib, json, os, sys, urllib.request

man, hdir = json.load(open(sys.argv[1])), sys.argv[2]
nn = os.environ.get("WEBHDFS", "http://namenode:9870")
user = os.environ.get("HADOOP_USER_NAME", "p01")
bad = 0
for f in man["files"]:
    url = f"{nn}/webhdfs/v1{hdir}/{f['file']}?op=OPEN&user.name={user}"
    h, size = hashlib.sha256(), 0
    with urllib.request.urlopen(url, timeout=300) as r:
        for block in iter(lambda: r.read(1 << 20), b""):
            h.update(block)
            size += len(block)
    if h.hexdigest() != f["sha256"] or size != f["bytes"]:
        bad += 1
        print(f"[raw] MISMATCH {f['file']} size={size} sha256={h.hexdigest()}")
print(f"[raw] integrity: {len(man['files']) - bad}/{len(man['files'])} HDFS files identical to the manifest (SHA-256)")
sys.exit(2 if bad else 0)
