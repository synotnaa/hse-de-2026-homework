# ДЗ 2 · погода в Москве в Airflow

в [дз1](../hw-1/README.md) загрузил погоду за январь 2024 года из Open-Meteo в PostgreSQL через ноутбук. в дз2 перенёс запуск в Airflow и добавил инкрементальное обновление с историей исправлений

оставил Москву, координаты 55.75 и 37.62, модель ERA5 и часовой пояс Europe/Moscow. для прогона взял первые пять дней из [вывода ноутбука дз1](../hw-1/notebooks/etl.ipynb) и собрал два JSON с той же структурой `daily` и `daily_units` [документация Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api)

время ревизий `source_as_of` и исправление температуры в `batch_002` задал для примера. DAG читает готовые файлы, поэтому на повторах вход один и тот же

| batch_id | дни включительно | ревизия UTC | что в пакете |
| --- | --- | --- | --- |
| [batch_001](sample_data/batch_001.json) | 1-3 января | 1 февраля 2024 | три дня из дз1 |
| [batch_002](sample_data/batch_002.json) | 2-5 января | 2 февраля 2024 | 2 января совпадает, максимум за 3 января меняется с -22.6 до -21.9 °C, 4 и 5 января новые |
| [batch_bad](sample_data/batch_bad.json) | 4-5 января | 3 февраля 2024 | два раза 4 января и -1 мм осадков в одной строке |

## как идут данные

```mermaid
flowchart LR
    A["JSON из sample_data"] --> B["stage_batch · stg.weather_batches"]
    B --> C["build_models · dbt разбирает массивы и приводит типы"]
    C --> D["check_quality · проверяет весь пакет"]
    D --> E["apply_batch"]
    E --> F["ods.daily_weather"]
    E --> G["ods.daily_weather_history"]
    E --> H["ods.applied_batches"]
```

DAG `moscow_weather` запускаю вручную по одному пакету. для загрузки, dbt и применения есть одна повторная попытка через 15 секунд, проверка качества сразу падает на плохих данных

## что лежит в PostgreSQL

### stg

`stg.weather_batches` хранит один исходный пакет на строку, ключ `batch_id text` берётся из имени файла

| поля | тип | что храню |
| --- | --- | --- |
| `city` | `text` | город |
| `date_from`, `date_to` | `date` | начало и конец периода включительно |
| `source_as_of` | `timestamptz` | время ревизии в UTC, уникально для входных пакетов |
| `loaded_at` | `timestamptz` | время первой загрузки файла |
| `file_sha256` | `text` | хеш байтов файла |
| `payload` | `jsonb` | объект `response` с исходными массивами и единицами |

пакеты дописываю по `batch_id`, тот же файл второй раз пропускаю. если под прежним именем пришёл изменённый файл, задача падает. для исправления нужен новый `batch_id` и новое время ревизии

### ods

у обеих моделей dbt одна строка на позицию в пакете и ключ `(batch_id, row_number)`. общие поля `batch_id text`, `city text`, `source_as_of timestamptz` и `row_number integer`, позиции начинаются с 1

| представление | что делает | поля с погодой |
| --- | --- | --- |
| `ods.weather_daily_values` | читает STG через `source` и разворачивает массивы по позиции | `weather_date_json`, `temp_max_json`, `temp_min_json`, `precipitation_json` типа `jsonb` |
| `ods.weather_daily_typed` | берёт первую модель через `ref` и приводит типы | `weather_date date`, `temp_max_c numeric`, `temp_min_c numeric`, `precipitation_mm numeric` |

оставил обе модели представлениями, PostgreSQL считает строки при чтении, а проверка и загрузка берут только выбранный пакет

| таблица | поля и типы | ключ и гранулярность |
| --- | --- | --- |
| `ods.daily_weather` | `city text`, `weather_date date`, `temp_max_c numeric`, `temp_min_c numeric`, `precipitation_mm numeric`, `source_as_of timestamptz`, `source_batch_id text` | `(city, weather_date)`, одна актуальная строка на город и день |
| `ods.daily_weather_history` | те же город, день, измерения и `source_batch_id`, ещё `valid_from timestamptz`, `valid_to timestamptz`, `is_current boolean` | `(city, weather_date, valid_from)`, одна строка на версию измерений за день |
| `ods.applied_batches` | `batch_id text`, `applied_at timestamptz` | `batch_id`, одна строка на успешно применённый пакет |

температуру храню в °C, осадки в мм, `source_batch_id` и `ods.applied_batches.batch_id` ссылаются на пакет в STG

## инкремент и история

инкремент работает при записи в ODS, он ограничен входным `batch_id`, внутри пакета ищу ключи `(city, weather_date)` и сравниваю время ревизии с последней принятой ревизией этого ключа

- новый день добавляю даже если календарная дата пришла с опозданием
- если ревизия новее и значения поменялись, обновляю строку ODS, закрываю прежнюю версию и добавляю новую
- если значения совпали, запоминаю номер пакета и время новой ревизии в текущей строке, история измерений остаётся той же
- ревизии старше уже принятой для того же дня пропускаю, даже если пакет раньше не обрабатывался
- удаления источник пакетов не передаёт, дни за пределами периода сохраняются, пропуск дня внутри объявленного периода валит проверку

границы SCD2 задаёт `source_as_of` в UTC, версия действует на интервале `[valid_from, valid_to)`, у текущей версии `valid_to` пустое, а `is_current = true`

PostgreSQL следит, чтобы интервалы не пересекались и на ключ было максимум по одной текущей версии. текущие строки, историю и отметку о применении пакета записываю одной транзакцией. на повторе проверяю вход ещё раз, а запись пропускаю если пакет уже в журнале

## проверки качества

проверяю длины всех четырёх массивов и единицы, уникальность дня в пакете, обязательность даты и измерений, покрытие периода, осадки от нуля и порядок температур в диапазоне от -100 до 65 °C

если правило находит нарушение, `check_quality` получает статус `failed` и блокирует `apply_batch`. обе строки `batch_bad` остаются в исходном JSON в `stg.weather_batches`, в запросе проверки у пакета будет `applied = false`

## как запустить

нужен запущенный Docker с Compose, команды для PowerShell из корня проекта

```powershell
cd hw/hw-2
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d --build --wait
```

для локального прогона подходят настройки из `.env.example`, Airflow откроется на `http://localhost:18082`, логин и пароль лежат в `AIRFLOW_ADMIN_USER` и `AIRFLOW_ADMIN_PASSWORD` из `.env`

открой DAG `moscow_weather`, нажми `Trigger DAG` и задай `batch_id` в форме, по умолчанию стоит `batch_001`. для проверки прогони `batch_001`, `batch_002`, ещё раз `batch_002`, потом `batch_bad`. после каждого запуска дождись итогового статуса и прочитай результат

```powershell
Get-Content sql/04_verify.sql | docker compose exec -T warehouse psql -X -v ON_ERROR_STOP=1 -U weather -d weather
```

запрос покажет исходные даты и хеш файла, отметку о применении каждого пакета, число строк и уникальных ключей ODS, актуальные измерения и историю за 3 января

исходный JSON и типизированный вход можно прочитать отдельно

```powershell
docker compose exec -T warehouse psql -U weather -d weather -c "SELECT batch_id, payload FROM stg.weather_batches WHERE batch_id = 'batch_001'"
docker compose exec -T warehouse psql -U weather -d weather -c "SELECT * FROM ods.weather_daily_typed WHERE batch_id = 'batch_002' ORDER BY row_number"
```

если поменял пользователя или базу хранилища в `.env`, подставь свои значения в `-U` и `-d`. после проверки можно остановить стенд через `docker compose stop`, данные останутся в volumes

## что получилось

| запуск | batch_id | DAG | строки / уникальные ключи ODS | версии / актуальные |
| --- | --- | --- | --- | --- |
| `hw2_first` | `batch_001` | success | 3 / 3 | 3 / 3 |
| `hw2_increment` | `batch_002` | success | 5 / 5 | 6 / 5 |
| `hw2_repeat` | `batch_002` | success | 5 / 5 | 6 / 5 |
| `hw2_bad_data` | `batch_bad` | failed | 5 / 5 | 6 / 5 |

при повторе совпали хеш входного файла и контрольные суммы текущих строк и истории. проверка плохого пакета нашла дубль дня, отрицательные осадки и пропуск даты, контрольные суммы ODS остались прежними

за 3 января в истории две версии, первая с максимумом -22.6 °C закрылась 2 февраля в полночь по UTC, вторая с -21.9 °C стала актуальной с этого же момента, пересечений интервалов нет

[граф Airflow](evidence/graph.png) · [логи задач и статусы](evidence/airflow.log) · [результаты SQL после каждого запуска](evidence/verification.txt)
