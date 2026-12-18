import sqlite3
from threading import Thread

from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server

from app import app, database, temp, root

server = make_server('127.0.0.1', 0, app.server)
Thread(target=server.serve_forever, daemon=True).start()
results = []
with sync_playwright() as pw, sqlite3.connect(database) as db:
    browser = pw.chromium.launch(channel='chrome')
    page = browser.new_page(viewport=dict(width=1300, height=920))
    page.goto(f'http://127.0.0.1:{server.server_port}')
    for i, name in enumerate(['all', 'cold', 'mild']):
        page.locator('label').nth(i).click()
        condition = ['', ' where high <= -20', ' where high > -20'][i]
        sql = 'select count(*), min(low), max(high), avg(high-low) from mart_day' + condition
        n, low, high, avg = db.execute(sql).fetchone()
        expected = [str(n)] + [temp(v) + ' °C' for v in (low, high, avg)]
        expect(page.locator('strong')).to_have_text(expected)
        expect(page.locator('tbody tr')).to_have_count(n)
        expect(page.locator('.scatterlayer .point')).to_have_count(2*n)
        page.locator('main').screenshot(path=root / 'evidence' / (name + '.png'))
        results.extend([sql, 'SQL   ' + ' | '.join(expected),
                        'Dash  ' + ' | '.join(page.locator('strong').all_text_contents()),
                        f'Всё совпало | Строк в таблице {n} | Точек на графике {2*n}', ''])
    browser.close()
server.shutdown()
(root / 'evidence/bi.txt').write_text('\n'.join(results), encoding='utf8')

