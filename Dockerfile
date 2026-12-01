FROM apache/airflow:3.3.2

COPY requirements.txt /requirements.txt
# Pasang apache-airflow di versi yang sama agar pip tidak meng-upgrade/downgrade Airflow
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" -r /requirements.txt
