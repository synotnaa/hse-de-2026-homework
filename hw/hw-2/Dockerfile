FROM apache/airflow:2.11.0-python3.11

COPY --chown=airflow:root requirements.txt /tmp/weather-requirements.txt
RUN python -m venv /opt/airflow/weather-venv \
    && /opt/airflow/weather-venv/bin/pip install --no-cache-dir -r /tmp/weather-requirements.txt
