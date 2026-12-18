import sqlite3
from app import details
from build import root, load

db = sqlite3.connect(':memory:', cached_statements=0)
schema = (root / 'schema.sql').read_text(encoding='utf8')
db.executescript(schema)
load(db, 'second.csv')
query = details + ' and cold = ? order by day'
args = ('Москва', 1)
log = [query, 'Москва | 1']


def measure():
    plan = db.execute('explain query plan ' + query, args).fetchall()
    steps = 0

    def count():
        nonlocal steps
        steps += 1
        return 0

    db.set_progress_handler(count, 1)
    result = db.execute(query, args).fetchall()
    db.set_progress_handler(None, 0)
    log.extend(row[3] for row in plan)
    log.append(f'Шагов SQLite {steps} | Строк в ответе {len(result)}')
    return result


for size in [5, 50000]:
    if size > 5:
        # Повторяю те же пять температур на новых датах только для замера
        db.execute('''with recursive nums(i) as (
            select 1 union all select i+1 from nums where i < 9999
        )
        insert into mart_day
        select city, date(day, '+' || (5*i) || ' days'), low, high, spread, cold
        from mart_day cross join nums''')
    assert db.execute('select count(*) from mart_day').fetchone()[0] == size
    log.append(f'\nСтрок в таблице {size}')
    db.execute('drop index by_cold')
    log.append('Только первичный ключ')
    before = measure()
    db.executescript(schema)
    log.append('С индексом by_cold')
    after = measure()
    assert before == after
    log.append('Все строки и порядок совпали')

text = '\n'.join(log)
print(text)
(root / 'evidence/plan.txt').write_text(text + '\n', encoding='utf8')

