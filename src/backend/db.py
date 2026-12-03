"""Слой доступа к данным проекта «Стоматология онлайн».

Все SQL-запросы собраны здесь (аналог db.py из ЛР 15–17).
Соединение открывается на каждый запрос и всегда закрывается.
"""

from __future__ import annotations

import logging
import os
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from seed_data import seed_database

logger = logging.getLogger("stomatology")

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = ROOT_DIR / "src" / "db" / "project.db"
SCHEMA_PATH = ROOT_DIR / "src" / "db" / "schema.sql"

# Правило из ЛР 4: отмена/перенос не позднее чем за 12 часов до приёма.
CANCEL_HOURS = 12


# ---------------------------------------------------------------------------
# Подключение и инициализация
# ---------------------------------------------------------------------------
def get_db_path() -> Path:
    """Путь к БД: переменная окружения STOM_DB позволяет подменить файл в тестах."""
    return Path(os.environ.get("STOM_DB", str(DEFAULT_DB_PATH))).resolve()


def get_connection() -> sqlite3.Connection:
    path = get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def ensure_database() -> None:
    """Создаёт БД и демо-данные, если файла ещё нет."""
    if get_db_path().exists() and get_db_path().stat().st_size > 0:
        return
    logger.info("База данных не найдена — создаём %s", get_db_path())
    conn = get_connection()
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        seed_database(conn)
    finally:
        conn.close()


def slot_datetime(date_str: str, time_str: str) -> datetime:
    return datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")


def is_future_slot(slot) -> bool:
    try:
        return slot_datetime(slot["date"], slot["time"]) > datetime.now()
    except (ValueError, TypeError, KeyError):
        return False


def hours_until_slot(slot) -> float:
    delta = slot_datetime(slot["date"], slot["time"]) - datetime.now()
    return delta.total_seconds() / 3600


# ---------------------------------------------------------------------------
# Справочники
# ---------------------------------------------------------------------------
def list_doctors():
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM doctors ORDER BY id").fetchall()
    finally:
        conn.close()


def get_doctor(doctor_id):
    if not doctor_id:
        return None
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
    finally:
        conn.close()


def list_services():
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM services ORDER BY id").fetchall()
    finally:
        conn.close()


def get_service(service_id):
    if not service_id:
        return None
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM services WHERE id = ?", (service_id,)).fetchone()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Расписание и слоты
# ---------------------------------------------------------------------------
def get_free_slots(doctor_id=None, date_str=None, limit=None):
    """Свободные слоты (только будущие)."""
    sql = """
        SELECT s.*, d.fio AS doctor_fio, d.specialization
        FROM slots s
        JOIN doctors d ON d.id = s.doctor_id
        WHERE s.status = 'free' AND s.date >= ?
    """
    params = [date.today().isoformat()]
    if doctor_id:
        sql += " AND s.doctor_id = ?"
        params.append(doctor_id)
    if date_str:
        sql += " AND s.date = ?"
        params.append(date_str)
    sql += " ORDER BY s.date, s.time, d.fio"
    conn = get_connection()
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    rows = [row for row in rows if is_future_slot(row)]
    if limit:
        rows = rows[:limit]
    return rows


def get_slots_for_date(date_str, doctor_id=None):
    """Все слоты на дату с данными активной записи (для страницы расписания)."""
    sql = """
        SELECT s.*, d.fio AS doctor_fio, d.specialization,
               a.id AS appointment_id, a.status AS appointment_status,
               p.fio AS patient_fio, p.phone AS patient_phone,
               sv.name AS service_name
        FROM slots s
        JOIN doctors d ON d.id = s.doctor_id
        LEFT JOIN appointments a ON a.slot_id = s.id AND a.status = 'active'
        LEFT JOIN patients p ON p.id = a.patient_id
        LEFT JOIN services sv ON sv.id = a.service_id
        WHERE s.date = ?
    """
    params = [date_str]
    if doctor_id:
        sql += " AND s.doctor_id = ?"
        params.append(doctor_id)
    sql += " ORDER BY d.fio, s.time"
    conn = get_connection()
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def get_slot(slot_id):
    conn = get_connection()
    try:
        return conn.execute(
            """SELECT s.*, d.fio AS doctor_fio, d.specialization
               FROM slots s JOIN doctors d ON d.id = s.doctor_id
               WHERE s.id = ?""",
            (slot_id,),
        ).fetchone()
    finally:
        conn.close()


def first_date_with_free_slots():
    """Ближайшая дата, на которую есть свободное будущее окно."""
    conn = get_connection()
    try:
        dates = conn.execute(
            "SELECT DISTINCT date FROM slots WHERE status = 'free' AND date >= ? ORDER BY date",
            (date.today().isoformat(),),
        ).fetchall()
        for row in dates:
            slots = conn.execute(
                "SELECT date, time FROM slots WHERE date = ? AND status = 'free'",
                (row["date"],),
            ).fetchall()
            if any(is_future_slot(slot) for slot in slots):
                return row["date"]
    finally:
        conn.close()
    return (date.today() + timedelta(days=1)).isoformat()


def add_slot(doctor_id, date_str, time_str):
    """Добавляет слот. Возвращает (успех, сообщение)."""
    try:
        slot_dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return False, "Некорректная дата или время (ожидается ГГГГ-ММ-ДД и ЧЧ:ММ)."
    if slot_dt <= datetime.now():
        return False, "Нельзя добавить слот в прошлом."
    if not get_doctor(doctor_id):
        return False, "Врач не найден."

    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO slots (doctor_id, date, time, status)
               VALUES (?, ?, ?, 'free')""",
            (doctor_id, date_str, time_str),
        )
        conn.commit()
        return True, f"Слот добавлен: {date_str} {time_str}."
    except sqlite3.IntegrityError:
        conn.rollback()
        return False, "Такой слот уже существует — выберите другое время."
    except sqlite3.Error as exc:
        conn.rollback()
        logger.exception("Ошибка добавления слота")
        return False, f"Не удалось добавить слот: {exc}"
    finally:
        conn.close()


def delete_free_slot(slot_id):
    """Удаляет свободный слот. Возвращает (успех, сообщение).

    Слот, с которым связана хоть одна запись (даже отменённая), удалять
    нельзя: appointments.slot_id — внешний ключ, и физическое удаление
    уничтожило бы историю приёмов (ЛР 17: история сохраняется).
    """
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT status FROM slots WHERE id = ?", (slot_id,)
        ).fetchone()
        if not row:
            return False, "Слот не найден."
        if row["status"] != "free":
            return False, "Нельзя удалить занятый слот — сначала отмените запись."

        linked = conn.execute(
            "SELECT COUNT(*) AS n FROM appointments WHERE slot_id = ?", (slot_id,)
        ).fetchone()["n"]
        if linked:
            return False, (
                "Нельзя удалить слот: с ним связана история записей. "
                "Отменённые записи сохраняются в журнале (мягкое удаление)."
            )

        try:
            conn.execute(
                "DELETE FROM slots WHERE id = ? AND status = 'free'", (slot_id,)
            )
            conn.commit()
            return True, "Свободный слот удалён."
        except sqlite3.IntegrityError:
            conn.rollback()
            return False, "Нельзя удалить слот: с ним связана история записей."
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Пациенты (ЛР 16–17): добавление, просмотр, мягкое удаление
# ---------------------------------------------------------------------------
def get_patients(include_deleted=False):
    sql = "SELECT * FROM patients"
    if not include_deleted:
        sql += " WHERE is_deleted = 0"
    sql += " ORDER BY id"
    conn = get_connection()
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def get_patient(patient_id):
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM patients WHERE id = ?", (patient_id,)
        ).fetchone()
    finally:
        conn.close()


def add_patient(fio, phone):
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO patients (fio, phone) VALUES (?, ?)", (fio.strip(), phone.strip())
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def update_patient(patient_id, fio, phone):
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE patients SET fio = ?, phone = ? WHERE id = ?",
            (fio.strip(), phone.strip(), patient_id),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def soft_delete_patient(patient_id):
    """Мягкое удаление из ЛР 17: данные и история приёмов сохраняются."""
    conn = get_connection()
    try:
        conn.execute("UPDATE patients SET is_deleted = 1 WHERE id = ?", (patient_id,))
        conn.commit()
        return True
    finally:
        conn.close()


def restore_patient(patient_id):
    conn = get_connection()
    try:
        conn.execute("UPDATE patients SET is_deleted = 0 WHERE id = ?", (patient_id,))
        conn.commit()
        return True
    finally:
        conn.close()


def create_or_get_patient(fio, phone):
    """Ищет пациента по номеру телефона (без учёта форматирования)."""
    digits = "".join(ch for ch in phone if ch.isdigit())
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM patients ORDER BY id").fetchall()
        for row in rows:
            if "".join(ch for ch in row["phone"] if ch.isdigit()) == digits:
                if row["is_deleted"]:
                    conn.execute(
                        "UPDATE patients SET is_deleted = 0, fio = ?, phone = ? WHERE id = ?",
                        (fio.strip(), phone.strip(), row["id"]),
                    )
                    conn.commit()
                return row["id"]
        cursor = conn.execute(
            "INSERT INTO patients (fio, phone) VALUES (?, ?)",
            (fio.strip(), phone.strip()),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Записи на приём (ЛР 16, 20, 23)
# ---------------------------------------------------------------------------
def book_appointment(patient_id, slot_id, service_id, created_at=None):
    """Атомарно занимает слот и создаёт запись.

    Проверка status='free' выполняется в UPDATE, поэтому два пациента
    не смогут занять один слот одновременно (ЛР 23).
    Возвращает id записи или None, если слот уже занят.
    """
    created_at = created_at or datetime.now().strftime("%Y-%m-%d %H:%M")
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.execute(
            "UPDATE slots SET status = 'booked' WHERE id = ? AND status = 'free'",
            (slot_id,),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            return None
        cursor = conn.execute(
            """INSERT INTO appointments
                   (patient_id, slot_id, service_id, created_at, status)
               VALUES (?, ?, ?, ?, 'active')""",
            (patient_id, slot_id, service_id, created_at),
        )
        conn.commit()
        return cursor.lastrowid
    except sqlite3.Error:
        conn.rollback()
        logger.exception("Ошибка сохранения записи (slot_id=%s)", slot_id)
        return None
    finally:
        conn.close()


def get_appointments_by_patient(patient_id):
    conn = get_connection()
    try:
        return conn.execute(
            """SELECT a.*, s.date, s.time, s.status AS slot_status,
                      d.id AS doctor_id, d.fio AS doctor_fio, d.specialization,
                      sv.name AS service_name, sv.duration
               FROM appointments a
               JOIN slots s   ON s.id = a.slot_id
               JOIN doctors d ON d.id = s.doctor_id
               JOIN services sv ON sv.id = a.service_id
               WHERE a.patient_id = ?
               ORDER BY s.date DESC, s.time DESC""",
            (patient_id,),
        ).fetchall()
    finally:
        conn.close()


def get_appointment(appointment_id):
    conn = get_connection()
    try:
        return conn.execute(
            """SELECT a.*, s.date, s.time, s.status AS slot_status,
                      d.id AS doctor_id, d.fio AS doctor_fio, d.specialization,
                      sv.name AS service_name, sv.duration,
                      p.fio AS patient_fio, p.phone AS patient_phone
               FROM appointments a
               JOIN slots s    ON s.id = a.slot_id
               JOIN doctors d  ON d.id = s.doctor_id
               JOIN services sv ON sv.id = a.service_id
               JOIN patients p ON p.id = a.patient_id
               WHERE a.id = ?""",
            (appointment_id,),
        ).fetchone()
    finally:
        conn.close()


def get_appointments_by_date(date_str):
    conn = get_connection()
    try:
        return conn.execute(
            """SELECT a.*, s.date, s.time, d.fio AS doctor_fio,
                      d.specialization, sv.name AS service_name,
                      p.fio AS patient_fio, p.phone AS patient_phone
               FROM appointments a
               JOIN slots s    ON s.id = a.slot_id
               JOIN doctors d  ON d.id = s.doctor_id
               JOIN services sv ON sv.id = a.service_id
               JOIN patients p ON p.id = a.patient_id
               WHERE s.date = ?
               ORDER BY s.time, d.fio""",
            (date_str,),
        ).fetchall()
    finally:
        conn.close()


def get_appointments_for_doctor(doctor_id, date_str=None):
    sql = """
        SELECT a.*, s.date, s.time, d.fio AS doctor_fio,
               d.specialization, sv.name AS service_name,
               p.fio AS patient_fio, p.phone AS patient_phone
        FROM appointments a
        JOIN slots s    ON s.id = a.slot_id
        JOIN doctors d  ON d.id = s.doctor_id
        JOIN services sv ON sv.id = a.service_id
        JOIN patients p ON p.id = a.patient_id
        WHERE d.id = ?
    """
    params = [doctor_id]
    if date_str:
        sql += " AND s.date = ?"
        params.append(date_str)
    sql += " ORDER BY s.date, s.time"
    conn = get_connection()
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def get_recent_appointments(limit=5):
    conn = get_connection()
    try:
        return conn.execute(
            """SELECT a.*, s.date, s.time, d.fio AS doctor_fio,
                      sv.name AS service_name, p.fio AS patient_fio
               FROM appointments a
               JOIN slots s    ON s.id = a.slot_id
               JOIN doctors d  ON d.id = s.doctor_id
               JOIN services sv ON sv.id = a.service_id
               JOIN patients p ON p.id = a.patient_id
               ORDER BY a.id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    finally:
        conn.close()


def first_date_with_appointments():
    conn = get_connection()
    try:
        row = conn.execute(
            """SELECT MIN(s.date) AS d
               FROM appointments a JOIN slots s ON s.id = a.slot_id
               WHERE a.status = 'active' AND s.date >= ?""",
            (date.today().isoformat(),),
        ).fetchone()
        if row and row["d"]:
            return row["d"]
    finally:
        conn.close()
    return date.today().isoformat()


def cancel_appointment(appointment_id, cancelled_at=None):
    """Отменяет запись и освобождает слот. Возвращает True при успехе."""
    cancelled_at = cancelled_at or datetime.now().strftime("%Y-%m-%d %H:%M")
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT slot_id, status FROM appointments WHERE id = ?",
            (appointment_id,),
        ).fetchone()
        if not row or row["status"] != "active":
            return False
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.execute(
            """UPDATE appointments
               SET status = 'cancelled', cancelled_at = ?
               WHERE id = ? AND status = 'active'""",
            (cancelled_at, appointment_id),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            return False
        conn.execute("UPDATE slots SET status = 'free' WHERE id = ?", (row["slot_id"],))
        conn.commit()
        return True
    except sqlite3.Error:
        conn.rollback()
        logger.exception("Ошибка отмены записи #%s", appointment_id)
        return False
    finally:
        conn.close()


def reschedule_appointment(appointment_id, new_slot_id):
    """Переносит запись на свободный слот. Возвращает (успех, сообщение)."""
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        appt = conn.execute(
            "SELECT slot_id, status FROM appointments WHERE id = ?",
            (appointment_id,),
        ).fetchone()
        if not appt or appt["status"] != "active":
            conn.rollback()
            return False, "Запись не найдена или уже отменена."
        if appt["slot_id"] == new_slot_id:
            conn.rollback()
            return False, "Это тот же самый слот — выберите другое время."
        cursor = conn.execute(
            "UPDATE slots SET status = 'booked' WHERE id = ? AND status = 'free'",
            (new_slot_id,),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            return False, "Выбранное время уже занято. Выберите другой слот."
        conn.execute(
            "UPDATE slots SET status = 'free' WHERE id = ?", (appt["slot_id"],)
        )
        conn.execute(
            "UPDATE appointments SET slot_id = ? WHERE id = ?",
            (new_slot_id, appointment_id),
        )
        conn.commit()
        return True, "Запись перенесена."
    except sqlite3.Error:
        conn.rollback()
        logger.exception("Ошибка переноса записи #%s", appointment_id)
        return False, "Не удалось перенести запись. Попробуйте позже."
    finally:
        conn.close()


def can_patient_change(row):
    """Правило 12 часов: отмена/перенос доступны заранее."""
    try:
        return hours_until_slot(row) >= CANCEL_HOURS
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
# Пользователи (ЛР 19)
# ---------------------------------------------------------------------------
def get_user_by_login(login):
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM users WHERE login = ?", (login.strip(),)
        ).fetchone()
    finally:
        conn.close()


def get_user(user_id):
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    finally:
        conn.close()


def create_user(login, password_hash, role, patient_id=None, doctor_id=None):
    conn = get_connection()
    try:
        cursor = conn.execute(
            """INSERT INTO users (login, password_hash, role, patient_id, doctor_id)
               VALUES (?, ?, ?, ?, ?)""",
            (login.strip(), password_hash, role, patient_id, doctor_id),
        )
        conn.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        conn.rollback()
        return None
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# SMS-журнал (сервис SMS-уведомлений из ЛР 5, 20)
# ---------------------------------------------------------------------------
def log_sms(phone, message, status="sent", appointment_id=None, created_at=None):
    created_at = created_at or datetime.now().strftime("%Y-%m-%d %H:%M")
    conn = get_connection()
    try:
        cursor = conn.execute(
            """INSERT INTO sms_log (appointment_id, phone, message, status, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (appointment_id, phone, message, status, created_at),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_sms_log(limit=100):
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM sms_log ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    finally:
        conn.close()


def get_sms_for_appointment(appointment_id):
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM sms_log WHERE appointment_id = ? ORDER BY id DESC LIMIT 1",
            (appointment_id,),
        ).fetchone()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Статистика для панели администратора
# ---------------------------------------------------------------------------
def get_stats():
    today = date.today().isoformat()
    conn = get_connection()
    try:
        return {
            "patients": conn.execute(
                "SELECT COUNT(*) FROM patients WHERE is_deleted = 0"
            ).fetchone()[0],
            "doctors": conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0],
            "services": conn.execute("SELECT COUNT(*) FROM services").fetchone()[0],
            "today_appointments": conn.execute(
                """SELECT COUNT(*) FROM appointments a
                   JOIN slots s ON s.id = a.slot_id
                   WHERE a.status = 'active' AND s.date = ?""",
                (today,),
            ).fetchone()[0],
            "free_slots": conn.execute(
                """SELECT COUNT(*) FROM slots
                   WHERE status = 'free' AND date >= ?""",
                (today,),
            ).fetchone()[0],
            "sms": conn.execute("SELECT COUNT(*) FROM sms_log").fetchone()[0],
        }
    finally:
        conn.close()