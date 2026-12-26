"""Iterasi 2 - Transform: dbt staging. Terpicu setelah raw selesai dimuat."""
from __future__ import annotations

from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import Asset, dag

from include.config import POOL_NAME

DBT = "/opt/airflow/dbt_venv/bin/dbt"
DBT_DIR = "/opt/airflow/dbt"


def dbt_task(task_id: str, command: str) -> BashOperator:
    return BashOperator(
        task_id=task_id,
        bash_command=(f"{DBT} {command} --select staging "
                      f"--project-dir {DBT_DIR} --profiles-dir {DBT_DIR}"),
        env={"DBT_TARGET_PATH": "/tmp/dbt_target", "DBT_LOG_PATH": "/tmp/dbt_logs",
             "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"},
        append_env=True,  # DUCKDB_PATH diwarisi dari container
        pool=POOL_NAME,   # DuckDB hanya satu writer
    )


@dag(
    dag_id="transform_dbt_marketing",
    schedule=[Asset("duckdb://marketing/raw")],
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=15)},
    tags=["etl", "dbt", "duckdb", "iterasi-2"],
)
def transform_dbt_marketing():
    dbt_task("dbt_run_staging", "run") >> dbt_task("dbt_test_staging", "test")


transform_dbt_marketing()
