"""Screenshot the live HDFS / YARN web UIs with Edge headless (real captures of the running cluster)."""
import os, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
IMG = os.path.join(ROOT, "docs", "report", "img")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
app = sys.argv[1]
shots = [("ui_04_hdfs_overview", "http://localhost:9870/dfshealth.html#tab-overview", "1400,1100"),
         ("ui_05_hdfs_p01", "http://localhost:9870/explorer.html#/p01", "1400,650"),
         ("ui_06_hdfs_raw_full", "http://localhost:9870/explorer.html#/p01/raw/bb2025q1_full", "1400,900"),
         ("ui_09_iceberg_hdfs", "http://localhost:9870/explorer.html#/p01/warehouse/smart/gold_features/metadata", "1400,900"),
         ("ui_07_yarn_apps", "http://localhost:8088/cluster/apps", "1600,750"),
         ("ui_08_yarn_app_mr1", f"http://localhost:8088/cluster/app/{app}", "1500,1000")]
for name, url, size in shots:
    out = os.path.join(IMG, name + ".png")
    r = subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--virtual-time-budget=10000",
                        "--force-device-scale-factor=1.25", f"--window-size={size}", f"--screenshot={out}", url],
                       capture_output=True, text=True, timeout=120)
    print(name, os.path.exists(out) and os.path.getsize(out), r.returncode, r.stderr[-200:].strip())
