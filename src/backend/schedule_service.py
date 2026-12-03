"""Импорт расписания из CSV (ЛР 21–26).

Функция process_schedule_upload() была «горячей точкой» с M = 13.
После рефакторинга (ЛР 26) она только связывает три подфункции:
    parse_schedule_file()      — чтение и разбор CSV
    validate_schedule_rows()   — проверка дат, времени и врачей
    save_schedule_slots()      — запись слотов в БД
"""

from __future__ import annotations

import csv
import io
from datetime import datetime

import db

REQUIRED_COLUMNS = ("doctor_id", "date", "time")


def parse_schedule_file(file_storage):
    """Читает CSV и возвращает (строки, ошибки разбора).

    Поддерживается заголовок doctor_id,date,time (регистр не важен)
    и файл без заголовка в том же порядке колонок.
    """
    raw = file_storage.read() if hasattr(file_storage, "read") else file_storage
    if isinstance(raw, bytes):
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            return [], ["Файл должен быть в кодировке UTF-8."]
    else:
        text = str(raw)

    text = text.strip()
    if not text:
        return [], ["Файл пуст."]

    first_line = text.splitlines()[0].lower()
    rows = []
    errors = []
    if "doctor_id" in first_line:
        reader = csv.DictReader(io.StringIO(text))
        for number, row in enumerate(reader, start=2):
            rows.append(
                {
                    "line": number,
                    "doctor_id": (row.get("doctor_id") or "").strip(),
                    "date": (row.get("date") or "").strip(),
                    "time": (row.get("time") or "").strip(),
                }
            )
    else:
        reader = csv.reader(io.StringIO(text))
        for number, row in enumerate(reader, start=1):
            if len(row) < 3:
                errors.append(f"Строка {number}: нужно 3 колонки (doctor_id,date,time).")
                continue
            rows.append(
                {
                    "line": number,
                    "doctor_id": row[0].strip(),
                    "date": row[1].strip(),
                    "time": row[2].strip(),
                }
            )
    return rows, errors


def _parse_date(value):
    for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def _parse_time(value):
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).time()
        except ValueError:
            continue
    return None


def validate_schedule_rows(rows):
    """Проверяет строки. Возвращает (корректные строки, ошибки)."""
    valid = []
    errors = []
    seen = set()
    for row in rows:
        line = row.get("line", "?")
        try:
            doctor_id = int(row["doctor_id"])
        except (TypeError, ValueError):
            errors.append(f"Строка {line}: doctor_id должен быть числом.")
            continue
        if not db.get_doctor(doctor_id):
            errors.append(f"Строка {line}: врач с id={doctor_id} не найден.")
            continue
        parsed_date = _parse_date(row["date"])
        if not parsed_date:
            errors.append(f"Строка {line}: неверная дата «{row['date']}».")
            continue
        parsed_time = _parse_time(row["time"])
        if not parsed_time:
            errors.append(f"Строка {line}: неверное время «{row['time']}».")
            continue
        date_iso = parsed_date.isoformat()
        time_iso = parsed_time.strftime("%H:%M")
        if datetime.combine(parsed_date, parsed_time) <= datetime.now():
            errors.append(f"Строка {line}: время уже прошло.")
            continue
        key = (doctor_id, date_iso, time_iso)
        if key in seen:
            errors.append(f"Строка {line}: дубликат слота внутри файла.")
            continue
        seen.add(key)
        valid.append({"doctor_id": doctor_id, "date": date_iso, "time": time_iso})
    return valid, errors


def save_schedule_slots(rows):
    """Сохраняет слоты. Возвращает (добавлено, пропущено, ошибки)."""
    added = 0
    skipped = 0
    errors = []
    for row in rows:
        ok, message = db.add_slot(row["doctor_id"], row["date"], row["time"])
        if ok:
            added += 1
        elif "уже существует" in message:
            skipped += 1
        else:
            errors.append(message)
    return added, skipped, errors


def process_schedule_upload(file_storage):
    """Оркестратор импорта — M ≤ 3 после рефакторинга."""
    rows, errors = parse_schedule_file(file_storage)
    valid, validation_errors = validate_schedule_rows(rows)
    added, skipped, save_errors = save_schedule_slots(valid)
    return {
        "rows": len(rows),
        "valid": len(valid),
        "added": added,
        "skipped": skipped,
        "errors": errors + validation_errors + save_errors,
    }