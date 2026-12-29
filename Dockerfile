FROM apache/airflow:3.3.2

COPY requirements.txt /requirements.txt
# Pasang apache-airflow di versi yang sama agar pip tidak meng-upgrade/downgrade Airflow
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" -r /requirements.txt

# dbt di venv terpisah agar dependency-nya tidak bentrok dengan Airflow
COPY dbt/requirements.txt /dbt-requirements.txt
RUN python -m venv /opt/airflow/dbt_venv && \
    PIP_USER=false /opt/airflow/dbt_venv/bin/pip install --no-cache-dir -r /dbt-requirements.txt

# Soda di venv terpisah; telemetry dimatikan
COPY soda/requirements.txt /soda-requirements.txt
RUN python -m venv /opt/airflow/soda_venv && \
    PIP_USER=false /opt/airflow/soda_venv/bin/pip install --no-cache-dir -r /soda-requirements.txt && \
    mkdir -p /home/airflow/.soda && \
    echo "send_anonymous_usage_stats: false" > /home/airflow/.soda/config.yml
