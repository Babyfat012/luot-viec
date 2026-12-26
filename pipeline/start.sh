#!/usr/bin/env bash
# Mở Airflow ở http://127.0.0.1:8080. Cài lần đầu: xem README.
# Không tham số thì chạy cả bộ; có tham số thì gọi lệnh airflow, ví dụ: pipeline/start.sh dags list
set -euo pipefail
cd "$(dirname "$0")"
export AIRFLOW_HOME="$PWD/home"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__API__HOST=127.0.0.1
export PATH="$PWD/.venv/bin:$PATH"
if (( $# )); then exec airflow "$@"; fi
exec airflow standalone
