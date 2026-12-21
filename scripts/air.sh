#!/usr/bin/env bash
set -eu
export AIRFLOW_HOME="$PWD/.local/airflow" AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False AIRFLOW__CORE__UNIT_TEST_MODE=False
export NO_PROXY='*' OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES
exec .air/bin/airflow "$@"
