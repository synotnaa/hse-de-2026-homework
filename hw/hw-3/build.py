import csv
import sqlite3
from pathlib import Path

root = Path(__file__).parent
database = root / 'weather.sqlite'


def load(db, name):
    with open(root / 'data' / name, encoding='utf8') as file:
        rows = list(csv.DictReader(file))

    db.execute('''create temp table incoming (
        city text, day text, low real, high real, spread real, cold integer,
        primary key (city, day))''')
    for row in rows:
        day = row['weather_date']
        if row['city'] != 'Москва' or not '2024-01-01' <= day <= '2024-01-05':
            continue
        low = float(row['temp_min_c'])
        high = float(row['temp_max_c'])
        db.execute('insert into incoming values (?, ?, ?, ?, ?, ?)',
                   (row['city'], day, low, high, round(high - low, 1), high <= -20))

    # Все изменения витрины публикую вместе
    db.executescript('begin;\n' + (root / 'update.sql').read_text(encoding='utf8'))
    return rows


if __name__ == '__main__':
    with sqlite3.connect(database) as db:
        db.executescript((root / 'schema.sql').read_text(encoding='utf8'))
        load(db, 'second.csv')
        for row in db.execute('select * from mart_day order by day'):
            print(*row)

