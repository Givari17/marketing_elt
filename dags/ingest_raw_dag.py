"""Iterasi 1 - Extract & Load: CSV -> DuckDB (schema raw).

Trigger manual (schedule=None). 14 partisi bulanan/Q4 dimuat lewat dynamic task mapping.
Pool `duckdb_writer` (1 slot) memastikan hanya satu writer DuckDB pada satu waktu.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import Asset, dag, task, get_current_context

try:  # lokasi class exception bisa berbeda antar versi Airflow 3.x
    from airflow.sdk.exceptions import AirflowSkipException
except ImportError:
    from airflow.exceptions import AirflowSkipException

from include.config import POOL_NAME, build_jobs
from include import loaders


@dag(
    dag_id="ingest_raw_marketing",
    schedule=None,
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=15)},
    tags=["etl", "raw", "duckdb", "iterasi-1"],
)
def ingest_raw_marketing():

    @task(pool=POOL_NAME)
    def init_warehouse():
        loaders.init_warehouse()

    @task(pool=POOL_NAME, map_index_template="{{ my_partition }}")
    def load_partition(job: dict) -> dict:
        ctx = get_current_context()
        ctx["my_partition"] = f"{job['source']} | {job['period']}"
        result = loaders.load_partition(
            source=job["source"], period=job["period"], folder=job["folder"],
            run_id=ctx["run_id"],
        )
        if result["status"] == loaders.STATUS_MISSING:
            raise AirflowSkipException(f"File tidak ada: {job['source']} {job['period']}")
        return result

    @task(pool=POOL_NAME, trigger_rule="all_done")
    def summarize():
        ctx = get_current_context()
        rows = loaders.summarize_run(ctx["run_id"])
        print(f"{'source':<16}{'period':<10}{'status':<14}{'rows':>8}{'quarantine':>12}  warnings")
        for source, period, status, n, q, warn in rows:
            print(f"{source:<16}{period:<10}{status:<14}{n:>8}{(q or 0):>12}  {warn or ''}")

    # Sukses hanya jika tidak ada load yang gagal -> memicu DAG dbt
    @task(trigger_rule="none_failed", outlets=[Asset("duckdb://marketing/raw")])
    def raw_ready():
        print("raw siap ditransformasi")

    # Gerbang Soda: exit 0 = lolos, 1 = warning (lanjut), >=2 = gagal (dbt tidak dipicu)
    soda_scan_raw = BashOperator(
        task_id="soda_scan_raw",
        bash_command=("/opt/airflow/soda_venv/bin/soda scan -d marketing "
                      "-c /opt/airflow/soda/configuration.yml /opt/airflow/soda/checks/raw.yml; "
                      "rc=$?; [ $rc -le 1 ]"),
        pool=POOL_NAME,
        trigger_rule="none_failed",
        retries=0,
    )

    init = init_warehouse()
    loaded = load_partition.expand(job=build_jobs())
    init >> loaded >> summarize()
    loaded >> soda_scan_raw >> raw_ready()


ingest_raw_marketing()
