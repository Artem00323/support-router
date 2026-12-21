from datetime import datetime, timezone
from pathlib import Path
import shlex

from airflow import DAG
from airflow.models.param import Param
from airflow.operators.bash import BashOperator

root = shlex.quote(str(Path(__file__).resolve().parents[1]))
with DAG("support_release", schedule=None, catchup=False, max_active_runs=1,
         start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
         params={"version": Param("v2", enum=["baseline", "v1", "v2"])}) as dag:
    previous = None
    for stage in ("prepare", "evaluate", "validate", "publish"):
        task = BashOperator(task_id=stage, append_env=True,
                            env={"VARIANT": "{{ params.version }}", "EXECUTION": "{{ run_id }}"},
                            bash_command=f'cd {root} && .venv/bin/python -m pipeline.run "$VARIANT" {stage} --execution "$EXECUTION"')
        if previous:
            previous >> task
        previous = task
