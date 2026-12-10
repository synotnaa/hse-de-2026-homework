# ДЗ 1. Погода в Москве

## Источник

взял REST API Open-Meteo, через который можно получить архив погоды без ключа

с одним месяцем легко проверить, что в базе есть запись за каждый день

беру данные модели ERA5 за январь 2024 года по координатам Москвы 55.75 и 37.62, получая 31 запись по одной на день

через `GET https://archive-api.open-meteo.com/v1/archive` получаю весь месяц одним запросом, передавая даты в `start_date` и `end_date`, а часовой пояс Москвы в `timezone`

[документация Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) · [запрос за январь](https://archive-api.open-meteo.com/v1/archive?latitude=55.75&longitude=37.62&start_date=2024-01-01&end_date=2024-01-31&daily=temperature_2m_max,temperature_2m_min,precipitation_sum&timezone=Europe%2FMoscow&models=era5)

## Что приходит из API

в объекте `daily` каждое поле приходит отдельным списком, где значения с одинаковым индексом относятся к одному дню

| поле | тип одного значения | что в нём |
| --- | --- | --- |
| `time` | строка `YYYY-MM-DD` | дата |
| `temperature_2m_max` | число | максимум температуры за день в °C |
| `temperature_2m_min` | число | минимум температуры за день в °C |
| `precipitation_sum` | число | осадки за день в мм |

вот часть ответа с данными за 1 января

```json
{
  "daily": {
    "time": ["2024-01-01"],
    "temperature_2m_max": [-10.8],
    "temperature_2m_min": [-16.6],
    "precipitation_sum": [0.00]
  }
}
```

## Куда загружаю

в PostgreSQL данные лежат в таблице `stg.daily_weather`

| поле | тип | что в нём |
| --- | --- | --- |
| `city` | `TEXT` | название города |
| `weather_date` | `DATE` | дата |
| `temp_max_c` | `NUMERIC(5, 1)` | максимум температуры в °C |
| `temp_min_c` | `NUMERIC(5, 1)` | минимум температуры в °C |
| `precipitation_mm` | `NUMERIC(6, 2)` | осадки в мм |

первичный ключ состоит из города и даты, поэтому при повторном запуске `ON CONFLICT DO NOTHING` пропустит уже загруженные дни

## Как идут данные

```mermaid
flowchart LR
    API["Open-Meteo REST API"] --> Extract["Extract · забираю JSON"]
    Extract --> Transform["Transform · собираю и чищу таблицу"]
    Transform --> Load["Load · загружаю строки"]
    Load --> DB["PostgreSQL · stg.daily_weather"]
```

## Как запустить

нужны uv и запущенный Docker с Compose

[как установить uv](https://docs.astral.sh/uv/getting-started/installation/)

команды ниже для PowerShell

1. склонируй репозиторий с домашкой, подставив его ссылку

   ```powershell
   git clone "ССЫЛКА_НА_РЕПОЗИТОРИЙ" hw-1
   cd hw-1
   ```

   если файлы уже открыты в репозитории курса, перейди из его корня в `hw/hw-1`

2. сделай копию настроек и задай пароль в поле `POSTGRES_PASSWORD`

   ```powershell
   Copy-Item .env.example .env
   ```

3. подними базу и дождись готовности контейнера

   при первом запуске `init.sql` создаст схему и таблицу

   ```powershell
   docker compose up -d --wait
   docker compose ps
   ```

4. поставь зависимости через uv и открой JupyterLab

   ```powershell
   uv sync --locked
   uv run --locked jupyter-lab
   ```

   uv сам создаст окружение на Python 3.12, взяв список зависимостей из `pyproject.toml` и их версии из `uv.lock`

   для сдачи приложил `requirements.txt`, выгруженный из `uv.lock`

   на macOS и Linux эти команды работают так же, а для копирования настроек используй `cp .env.example .env`

5. открой `notebooks/etl.ipynb` и выбери `Run → Run All Cells`

   в конце увидишь общее число строк и первые пять дней

6. можешь проверить число строк из терминала, используя имя пользователя и базы из `.env.example`

   ```powershell
   docker compose exec postgres psql -U weather_user -d weather -c "SELECT COUNT(*) FROM stg.daily_weather;"
   ```

   чтобы остановить контейнер, сохранив данные, запусти `docker compose stop`

## Результат

при первом запуске загрузилась 31 строка, при повторном добавилось 0 строк

![последняя ячейка с числом строк и первыми пятью днями](result.png)

## Что можно улучшить

- вынести город и период в настройки, чтобы менять их без правок кода
- сделать простой интерфейс на Streamlit для запуска загрузки

