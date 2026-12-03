"""Демонстрационные данные для проекта «Стоматология онлайн».

Данные соответствуют отчёту (ЛР 14, 19): пациенты, врачи, услуги, слоты,
пользователи admin / client / doctor. Даты слотов генерируются относительно
текущего дня, чтобы сайт оставался рабочим в любой день демонстрации.
"""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import date, datetime, time, timedelta


def hash_password(password: str) -> str:
    """SHA-256 — по требованию ЛР 19 (в учебном проекте вместо bcrypt)."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def seed_database(conn: sqlite3.Connection) -> None:
    """Заполняет пустую БД демонстрационными данными."""
    conn.execute("PRAGMA foreign_keys = ON")

    doctors = [
        ("Сидоров Иван Иванович", "Терапевт-стоматолог"),
        ("Ковалёва Анна Сергеевна", "Ортодонт"),
        ("Морозов Дмитрий Викторович", "Хирург-стоматолог"),
    ]
    for fio, specialization in doctors:
        conn.execute(
            "INSERT INTO doctors (fio, specialization) VALUES (?, ?)",
            (fio, specialization),
        )

    services = [
        ("Проф. гигиена", 60),
        ("Лечение кариеса", 90),
        ("Консультация стоматолога", 30),
        ("Удаление зуба", 45),
        ("Отбеливание зубов", 90),
    ]
    for name, duration in services:
        conn.execute(
            "INSERT INTO services (name, duration) VALUES (?, ?)",
            (name, duration),
        )

    patients = [
        ("Петров Алексей", "+7 900 111-22-33"),
        ("Смирнова Мария", "+7 900 444-55-66"),
    ]
    for fio, phone in patients:
        conn.execute(
            "INSERT INTO patients (fio, phone) VALUES (?, ?)",
            (fio, phone),
        )

    # Пользователи из ЛР 19. client привязан к пациенту №1, doctor — к врачу №1.
    users = [
        ("admin", hash_password("admin123"), "admin", None, None),
        ("client", hash_password("client123"), "client", 1, None),
        ("doctor", hash_password("doctor123"), "doctor", None, 1),
    ]
    for login, pwd_hash, role, patient_id, doctor_id in users:
        conn.execute(
            """INSERT INTO users (login, password_hash, role, patient_id, doctor_id)
               VALUES (?, ?, ?, ?, ?)""",
            (login, pwd_hash, role, patient_id, doctor_id),
        )

    # Расписание: 10 дней вперёд, 8 окон в день у каждого врача.
    times = ["09:00", "10:00", "11:00", "12:00", "14:00", "15:00", "16:00", "17:00"]
    today = date.today()
    for day_offset in range(1, 11):
        day = today + timedelta(days=day_offset)
        for doctor_id in (1, 2, 3):
            for slot_time in times:
                conn.execute(
                    """INSERT OR IGNORE INTO slots (doctor_id, date, time, status)
                       VALUES (?, ?, ?, 'free')""",
                    (doctor_id, day.isoformat(), slot_time),
                )

    # Пример записи из ЛР 14: Петров Алексей — 10:00 — Проф. гигиена.
    # Слот ставим на 3 дня вперёд: тогда до приёма заведомо больше
    # CANCEL_HOURS (12 ч), и в демо работают отмена и перенос из ЛР 27.
    # Если положить запись на «завтра», кнопки отмены будут заблокированы.
    demo_day = (today + timedelta(days=3)).isoformat()
    sample_slot = conn.execute(
        "SELECT id FROM slots WHERE doctor_id = 1 AND date = ? AND time = '10:00'",
        (demo_day,),
    ).fetchone()
    if sample_slot:
        conn.execute(
            "UPDATE slots SET status = 'booked' WHERE id = ?",
            (sample_slot["id"],),
        )
        conn.execute(
            """INSERT INTO appointments
                   (patient_id, slot_id, service_id, created_at, status)
               VALUES (1, ?, 1, ?, 'active')""",
            (sample_slot["id"], datetime.now().strftime("%Y-%m-%d %H:%M")),
        )

    # Ещё одна запись для наглядности на странице врача (на завтра).
    tomorrow = (today + timedelta(days=1)).isoformat()
    sample_slot_2 = conn.execute(
        "SELECT id FROM slots WHERE doctor_id = 1 AND date = ? AND time = '12:00'",
        (tomorrow,),
    ).fetchone()
    if sample_slot_2:
        conn.execute(
            "UPDATE slots SET status = 'booked' WHERE id = ?",
            (sample_slot_2["id"],),
        )
        conn.execute(
            """INSERT INTO appointments
                   (patient_id, slot_id, service_id, created_at, status)
               VALUES (2, ?, 2, ?, 'active')""",
            (sample_slot_2["id"], datetime.now().strftime("%Y-%m-%d %H:%M")),
        )

    conn.commit()


if __name__ == "__main__":  # быстрый ручной запуск наполнения
    import os
    from pathlib import Path

    db_path = Path(
        os.environ.get(
            "STOM_DB",
            str(Path(__file__).resolve().parents[1] / "db" / "project.db"),
        )
    )
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    seed_database(connection)
    connection.close()
    print(f"Демо-данные добавлены в {db_path}")