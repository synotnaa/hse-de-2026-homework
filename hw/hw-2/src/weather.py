import argparse
import hashlib
import json
from contextlib import closing
from pathlib import Path

import psycopg2


ROOT = Path(__file__).resolve().parents[1]


def stage_batch(cursor, batch_id):
    path = ROOT / "sample_data" / f"{batch_id}.json"
    contents = path.read_bytes()
    body = contents.decode("utf-8-sig")
    batch = json.loads(body)
    signature = hashlib.sha256(contents).hexdigest()

    cursor.execute(
        """
        INSERT INTO stg.weather_batches (
            batch_id, city, date_from, date_to, source_as_of, file_sha256, payload
        ) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb -> 'response')
        ON CONFLICT (batch_id) DO NOTHING
        """,
        (batch_id, batch["city"], batch["date_from"], batch["date_to"], batch["source_as_of"], signature, body),
    )
    inserted = cursor.rowcount == 1
    cursor.execute("SELECT file_sha256 FROM stg.weather_batches WHERE batch_id = %s", (batch_id,))
    if cursor.fetchone()[0] != signature:
        raise ValueError(f"под batch_id {batch_id} уже сохранён другой файл")

    status = "сохранил в stg" if inserted else "такой файл уже есть в stg"
    print(f"{batch_id} {batch['date_from']} .. {batch['date_to']} sha256={signature} {status}")


def check_batch(cursor, batch_id):
    sql = (ROOT / "sql/02_quality.sql").read_text(encoding="utf-8")
    cursor.execute(sql, {"batch_id": batch_id})
    checks = cursor.fetchall()
    if not checks:
        raise ValueError(f"пакета {batch_id} нет в stg")

    failed = []
    for rule, violations in checks:
        print(f"{batch_id} {rule} нарушений={violations}", flush=True)
        if violations:
            failed.append(rule)
    if failed:
        raise ValueError(f"пакет {batch_id} не прошёл проверки ({', '.join(failed)})")


def apply_batch(cursor, batch_id):
    cursor.execute("LOCK TABLE ods.applied_batches IN SHARE ROW EXCLUSIVE MODE")
    cursor.execute("SELECT 1 FROM ods.applied_batches WHERE batch_id = %s", (batch_id,))
    if cursor.fetchone():
        print(f"{batch_id} уже применён, изменений нет")
        return

    sql = (ROOT / "sql/03_apply.sql").read_text(encoding="utf-8")
    cursor.execute(sql, {"batch_id": batch_id})
    new, corrected, unchanged, stale = cursor.fetchone()
    print(f"{batch_id} новых={new} исправленных={corrected} без изменений={unchanged} старых пропущено={stale}")


def main():
    actions = {"stage": stage_batch, "check": check_batch, "apply": apply_batch}
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=actions)
    parser.add_argument("batch_id")
    args = parser.parse_args()
    if not args.batch_id or any(char not in "abcdefghijklmnopqrstuvwxyz0123456789_" for char in args.batch_id):
        parser.error("batch_id должен состоять из латиницы в нижнем регистре, цифр и нижнего подчёркивания")

    with closing(psycopg2.connect("")) as connection, connection, connection.cursor() as cursor:
        actions[args.action](cursor, args.batch_id)


if __name__ == "__main__":
    main()
