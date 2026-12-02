#!/usr/bin/env bash
# Creates the P01 storage zones in HDFS (idempotent). Admin operations run as the HDFS superuser (root);
# data zones belong to the pipeline user p01.
set -euo pipefail
admin() { HADOOP_USER_NAME=root "$@"; }
admin hdfs dfs -mkdir -p /tmp /tmp/logs /user/p01 /p01/raw /p01/staging/mr1 /p01/staging/mr2 /p01/warehouse
admin hdfs dfs -chmod 1777 /tmp /tmp/logs
admin hdfs dfs -chown -R p01:supergroup /user/p01 /p01
admin hdfs dfsadmin -allowSnapshot /p01/raw >/dev/null
echo "[hdfs] zones ready:"; hdfs dfs -ls /p01 /p01/staging | sed 's/^/[hdfs]   /'
