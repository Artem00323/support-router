#!/usr/bin/env bash
set -euo pipefail
mkdir -p .local/proof
bash scripts/air.sh db migrate
bash scripts/air.sh tasks list support_release --tree | tee .local/proof/tree.txt
run_dag() {
  bash scripts/air.sh dags test support_release "$2" -c "{\"version\":\"$1\"}" 2>&1 | tee ".local/proof/$3.log"
}
if run_dag baseline 2025-01-01 baseline; then
  echo 'Expected a failed DAG' >&2
  exit 1
fi
grep -q 'BLOCKED baseline' .local/proof/baseline.log
run_dag v1 2025-01-02 previous
run_dag v2 2025-01-03 candidate
run_dag v2 2025-01-04 repeat
