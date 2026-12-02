#!/usr/bin/env bash
# Verifies Hadoop availability: HDFS out of safe mode with >= 1 live DataNode, YARN with >= 1 RUNNING NodeManager.
# Usage: check_hadoop.sh [timeout_seconds]   exit 0 = available, 1 = not available before the timeout
set -uo pipefail
TIMEOUT=${1:-240}; deadline=$((SECONDS + TIMEOUT))
admin() { HADOOP_USER_NAME=root "$@"; }
wait_for() {  # description, command...
  local what=$1; shift
  until "$@" >/dev/null 2>&1; do
    if (( SECONDS > deadline )); then echo "[check] ERROR: $what not available after ${TIMEOUT}s"; return 1; fi
    sleep 3
  done
  echo "[check] OK  $what"
}
safemode_off() { admin hdfs dfsadmin -safemode get | grep -q OFF; }
live_dn() { [ "$(admin hdfs dfsadmin -report -live | grep -c '^Name:')" -ge 1 ]; }
running_nm() { yarn node -list 2>/dev/null | grep -q RUNNING; }
wait_for "HDFS NameNode (safe mode OFF)" safemode_off || exit 1
wait_for "HDFS live DataNode" live_dn || exit 1
wait_for "YARN RUNNING NodeManager" running_nm || exit 1
admin hdfs dfsadmin -report -live 2>/dev/null | grep -E '^(Configured Capacity|DFS Remaining|Live datanodes)' | sed 's/^/[check]   /'
yarn node -list 2>/dev/null | grep RUNNING | sed 's/^/[check]   /'
