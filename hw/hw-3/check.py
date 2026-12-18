import sqlite3
from decimal import Decimal

from build import database, root, load

schema = (root / 'schema.sql').read_text(encoding='utf8')
log = []


def check(db, rows):
    daily = db.execute('select * from mart_day order by day').fetchall()
    groups = db.execute('select * from mart_group order by cold').fetchall()
    for data in [daily, groups]:
        assert data and all(None not in row for row in data)
        assert len(data) == len(set(row[:2] for row in data))

    # Считаю заново по CSV, чтобы ошибка в витрине не попала в обе части сверки
    expected = []
    for row in rows:
        a = Decimal(row['temp_min_c'])
        b = Decimal(row['temp_max_c'])
        expected.append((row['city'], row['weather_date'], float(a), float(b),
                         float(b-a), int(b <= -20)))
    assert daily == sorted(expected)
    totals = []
    for cold in [0, 1]:
        days = [d for d in expected if d[5] == cold]
        if days:
            totals.append(('Москва', cold, len(days), min(d[2] for d in days),
                           max(d[3] for d in days), round(sum(d[4] for d in days), 1)))
    assert groups == totals
    log.append('Ключи, заполненность, дни и итоги по группам совпали с CSV')
    for table, data, key in [('mart_day', daily, 'day'), ('mart_group', groups, 'cold')]:
        log.append(f'select * from {table} order by {key}')
        log.extend(' | '.join(map(str, row)) for row in data)
    return daily, groups


with sqlite3.connect(':memory:') as db:
    db.executescript(schema)
    db.executescript('''
        create table writes (name text, value text);
        create trigger day_added after insert on mart_day begin
            insert into writes values ('День', new.day);
        end;
        create trigger group_added after insert on mart_group begin
            insert into writes values ('Группа', new.cold);
        end;
    ''')
    for step, name in enumerate(['first.csv', 'second.csv', 'second.csv']):
        log.append('\n' + name)
        db.execute('delete from writes')
        rows = load(db, name)
        writes = db.execute('select * from writes order by name, value').fetchall()
        log.append('Записано строк в витрину ' + str(len(writes)))
        log.extend(' '.join(row) for row in writes)
        result = check(db, rows)
        if step == 1:
            assert [v for k, v in writes if k == 'День'] == ['2024-01-03', '2024-01-04', '2024-01-05']
            assert [v for k, v in writes if k == 'Группа'] == ['0', '1']
            previous = result
        if step == 2:
            assert not writes and result == previous

with sqlite3.connect(database.as_uri() + '?mode=ro', uri=True) as db:
    log.append('\nПроверка сохранённой базы weather.sqlite')
    assert check(db, rows) == result

report = '\n'.join(log).strip()
(root / 'evidence/check.txt').write_text(report + '\n', encoding='utf8')
print(report)
