#!/usr/bin/env python3
"""P01 Spark SQL runner - Spark is used ONLY for Iceberg integration (DDL, loading MapReduce outputs,
queries, metadata checks). It executes .sql files statement by statement with ${var} substitution.

Directives (SQL comments placed before a statement):
  -- @name <title>          label printed in the log / evidence
  -- @show [n]              print up to n rows (default 20) and keep them in the evidence file
  -- @capture <var>         store the first column of the first row in ${var} (also written to vars.json)
  -- @assert <expression>   Python expression over `row` (first row as dict) and `v` (variables); failure -> exit 1

Usage: spark-submit lakehouse/run_sql.py --evidence DIR --var k=v ... file1.sql file2.sql
"""
import argparse
import json
import os
import re
import sys
import time

from pyspark.sql import SparkSession


def parse_statements(text):
    """Yields (directives, sql) for each ';'-terminated statement."""
    directives, buf = [], []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("-- @"):
            directives.append(s[4:].strip())
            continue
        if s.startswith("--") or (not s and not buf):
            continue
        buf.append(line)
        if s.endswith(";"):
            sql = "\n".join(buf).strip().rstrip(";")
            yield directives, sql
            directives, buf = [], []
    if "".join(buf).strip():
        yield directives, "\n".join(buf).strip()


def substitute(sql, v):
    def rep(m):
        if m.group(1) not in v:
            raise KeyError(f"undefined SQL variable ${{{m.group(1)}}}")
        return str(v[m.group(1)])
    return re.sub(r"\$\{(\w+)\}", rep, sql)


def fmt_rows(cols, rows):
    data = [[("NULL" if x is None else str(x)) for x in r] for r in rows]
    widths = [min(60, max([len(c)] + [len(r[i]) for r in data])) for i, c in enumerate(cols)]
    line = lambda vals: " | ".join(str(x)[:60].ljust(w) for x, w in zip(vals, widths))
    return "\n".join([line(cols), "-+-".join("-" * w for w in widths)] + [line(r) for r in data])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence", required=True)
    ap.add_argument("--var", action="append", default=[])
    ap.add_argument("files", nargs="+")
    args = ap.parse_args()
    v = dict(kv.split("=", 1) for kv in args.var)
    os.makedirs(args.evidence, exist_ok=True)
    spark = SparkSession.builder.appName("p01-lakehouse").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    print(f"[sql] Spark {spark.version}, catalog lakehouse = {spark.conf.get('spark.sql.catalog.lakehouse.type')} @ "
          f"{spark.conf.get('spark.sql.catalog.lakehouse.warehouse')}", flush=True)
    for path in args.files:
        name = os.path.splitext(os.path.basename(path))[0]
        with open(path) as f, open(os.path.join(args.evidence, name + ".txt"), "w") as ev:
            print(f"\n[sql] ===== {path}", flush=True)
            for directives, raw_sql in parse_statements(f.read()):
                sql = substitute(raw_sql, v)
                title = next((d[5:].strip() for d in directives if d.startswith("name ")), sql.split("\n")[0][:90])
                t0 = time.time()
                df = spark.sql(sql)
                need_rows = any(d.startswith(("show", "capture", "assert")) for d in directives)
                rows = df.collect() if need_rows else []
                if not need_rows and df.columns:
                    df.collect()
                dt = time.time() - t0
                print(f"[sql] {title}  ({dt:.1f}s)", flush=True)
                ev.write(f"-- {title} ({dt:.1f}s)\n{sql};\n")
                for d in directives:
                    if d.startswith("show"):
                        n = int(d.split()[1]) if len(d.split()) > 1 else 20
                        table = fmt_rows(df.columns, rows[:n])
                        print(table, flush=True)
                        ev.write(table + "\n")
                    elif d.startswith("capture"):
                        var = d.split()[1]
                        v[var] = rows[0][0] if rows else None
                        print(f"[sql]   captured {var} = {v[var]}", flush=True)
                        ev.write(f"-- captured {var} = {v[var]}\n")
                    elif d.startswith("assert"):
                        expr = d[len("assert"):].strip()
                        row = rows[0].asDict() if rows else {}
                        ok = bool(eval(expr, {}, {"row": row, "v": v, "int": int}))
                        print(f"[sql]   ASSERT {'OK  ' if ok else 'FAIL'} {expr}  row={row}", flush=True)
                        ev.write(f"-- assert {'OK' if ok else 'FAIL'}: {expr} row={row}\n")
                        if not ok:
                            raise SystemExit(f"[sql] assertion failed in {path}: {expr}")
                ev.write("\n")
    with open(os.path.join(args.evidence, "vars.json"), "w") as f:
        json.dump(v, f, indent=1, default=str)
    spark.stop()


if __name__ == "__main__":
    sys.exit(main())
