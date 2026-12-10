from datetime import timedelta

import pendulum
from airflow import DAG
from airflow.models.param import Param
from airflow.operators.bash import BashOperator


with DAG(
    dag_id="moscow_weather",
    start_date=pendulum.datetime(2024, 1, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=15), "execution_timeout": timedelta(minutes=5)},
    params={"batch_id": Param("batch_001", type="string", pattern="^[a-z0-9_]+$")},
    tags=["hw-2", "weather"],
) as dag:
    batch_env = {"BATCH_ID": "{{ params.batch_id }}"}
    weather = "/opt/airflow/weather-venv/bin/python /app/src/weather.py"

    stage_batch = BashOperator(
        task_id="stage_batch",
        bash_command=f'{weather} stage "$BATCH_ID"',
        env=batch_env,
        append_env=True,
    )
    build_models = BashOperator(
        task_id="build_models",
        bash_command=(
            "/opt/airflow/weather-venv/bin/dbt run --project-dir /app/dbt --profiles-dir /app/dbt --no-use-colors"
        ),
    )
    check_quality = BashOperator(
        task_id="check_quality",
        bash_command=f'{weather} check "$BATCH_ID"',
        env=batch_env,
        append_env=True,
        retries=0,
        skip_on_exit_code=None,
    )
    apply_batch = BashOperator(
        task_id="apply_batch",
        bash_command=f'{weather} apply "$BATCH_ID"',
        env=batch_env,
        append_env=True,
    )

    stage_batch >> build_models >> check_quality >> apply_batch
