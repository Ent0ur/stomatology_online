"""Модульные тесты уровня данных (без Flask и без браузера).

Соответствуют тест-кейсам ЛР 14–17, 19, 23: связи по внешним ключам,
атомарная запись слота, мягкое удаление, отмена и перенос.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

import db


def future_day(days=5):
    return (date.today() + timedelta(days=days)).isoformat()


@pytest.fixture
def free_slot():
    slots = db.get_free_slots(limit=1)
    assert slots, "в тестовой БД должны быть свободные слоты"
    return slots[0]


# ---------------------------------------------------------------------------
# Справочники и расписание
# ---------------------------------------------------------------------------
def test_seed_data_present():
    """Демо-данные из ЛР 14 на месте: пациенты, врачи, услуги."""
    assert len(db.get_patients()) >= 2
    assert len(db.list_doctors()) >= 1
    assert len(db.list_services()) >= 1


def test_get_free_slots_returns_only_free_and_future():
    for slot in db.get_free_slots(limit=20):
        assert slot["status"] == "free"
        assert db.is_future_slot(slot)


def test_add_slot_past_rejected():
    ok, message = db.add_slot(1, "2020-01-01", "10:00")
    assert ok is False
    assert "прошлом" in message


def test_add_slot_invalid_date_rejected():
    ok, message = db.add_slot(1, "не-дата", "10:00")
    assert ok is False
    assert "Некорректная" in message


def test_add_slot_unknown_doctor_rejected():
    ok, message = db.add_slot(999, future_day(3), "10:00")
    assert ok is False
    assert "не найден" in message


def test_add_slot_duplicate_rejected():
    day = future_day(3)
    first, _ = db.add_slot(2, day, "18:30")
    second, message = db.add_slot(2, day, "18:30")
    assert first is True
    assert second is False
    assert "уже существует" in message


def test_delete_free_slot_only_when_free(free_slot):
    patient_id = db.get_patients()[0]["id"]
    appointment_id = db.book_appointment(patient_id, free_slot["id"], 1)
    assert appointment_id is not None

    ok, message = db.delete_free_slot(free_slot["id"])
    assert ok is False
    assert "занятый" in message

    # После отмены слот снова свободен, но история записи сохраняется,
    # поэтому физически удалять его нельзя (иначе потеряется журнал).
    db.cancel_appointment(appointment_id)
    ok, message = db.delete_free_slot(free_slot["id"])
    assert ok is False
    assert "история" in message
    assert db.get_slot(free_slot["id"]) is not None


def test_delete_free_slot_without_history(free_slot):
    """Слот без единой записи удаляется."""
    ok, message = db.delete_free_slot(free_slot["id"])
    assert ok is True, message
    assert db.get_slot(free_slot["id"]) is None


# ---------------------------------------------------------------------------
# Атомарная запись (ЛР 23)
# ---------------------------------------------------------------------------
def test_booking_marks_slot_booked(free_slot):
    patient_id = db.get_patients()[0]["id"]
    appointment_id = db.book_appointment(patient_id, free_slot["id"], 1)
    assert appointment_id is not None
    assert db.get_slot(free_slot["id"])["status"] == "booked"


def test_double_booking_same_slot_rejected(free_slot):
    """Второй пациент не может занять уже занятый слот."""
    patients = db.get_patients()
    first = db.book_appointment(patients[0]["id"], free_slot["id"], 1)
    second = db.book_appointment(patients[1]["id"], free_slot["id"], 1)
    assert first is not None
    assert second is None


# ---------------------------------------------------------------------------
# Отмена и перенос (ЛР 4 — правило 12 часов)
# ---------------------------------------------------------------------------
def test_cancel_frees_slot_and_is_idempotent(free_slot):
    patient_id = db.get_patients()[0]["id"]
    appointment_id = db.book_appointment(patient_id, free_slot["id"], 1)

    assert db.cancel_appointment(appointment_id) is True
    assert db.get_slot(free_slot["id"])["status"] == "free"
    assert db.get_appointment(appointment_id)["status"] == "cancelled"
    assert db.cancel_appointment(appointment_id) is False


def test_reschedule_moves_slot(free_slot):
    patient_id = db.get_patients()[0]["id"]
    appointment_id = db.book_appointment(patient_id, free_slot["id"], 1)

    other = [
        slot
        for slot in db.get_free_slots(limit=50)
        if slot["id"] != free_slot["id"]
    ][0]
    ok, message = db.reschedule_appointment(appointment_id, other["id"])
    assert ok is True, message
    assert db.get_slot(free_slot["id"])["status"] == "free"
    assert db.get_slot(other["id"])["status"] == "booked"


def test_reschedule_to_same_slot_rejected(free_slot):
    patient_id = db.get_patients()[0]["id"]
    appointment_id = db.book_appointment(patient_id, free_slot["id"], 1)
    ok, message = db.reschedule_appointment(appointment_id, free_slot["id"])
    assert ok is False
    assert "тот же" in message


def test_can_patient_change_respects_cancel_hours():
    """Правило 12 часов: близкий визит менять нельзя, далёкий — можно."""
    far = {"date": future_day(10), "time": "10:00"}
    near = {
        "date": date.today().isoformat(),
        "time": (datetime.now() + timedelta(hours=1)).strftime("%H:%M"),
    }
    assert db.can_patient_change(far) is True
    assert db.can_patient_change(near) is False


def test_seed_demo_appointment_allows_cancel():
    """Демо-запись клиента из ЛР 27 должна допускать отмену (>= 12 ч)."""
    rows = [
        row
        for row in db.get_appointments_by_patient(1)
        if row["status"] == "active"
    ]
    assert rows, "у демо-клиента должна быть активная запись"
    assert any(db.can_patient_change(row) for row in rows)


# ---------------------------------------------------------------------------
# CRUD пациентов и мягкое удаление (ЛР 16–17)
# ---------------------------------------------------------------------------
def test_add_and_get_patient():
    patient_id = db.add_patient("Тестов Тест", "+7 900 000-11-22")
    patient = db.get_patient(patient_id)
    assert patient["fio"] == "Тестов Тест"


def test_update_patient():
    patient_id = db.add_patient("Старое Имя", "+7 900 000-11-22")
    db.update_patient(patient_id, "Новое Имя", "+7 900 000-33-44")
    patient = db.get_patient(patient_id)
    assert patient["fio"] == "Новое Имя"
    assert patient["phone"] == "+7 900 000-33-44"


def test_soft_delete_hides_but_keeps_history():
    patient_id = db.add_patient("Архивный Пациент", "+7 900 000-55-66")
    assert db.soft_delete_patient(patient_id) is True

    active_ids = [p["id"] for p in db.get_patients()]
    assert patient_id not in active_ids

    archived_ids = [p["id"] for p in db.get_patients(include_deleted=True)]
    assert patient_id in archived_ids

    assert db.restore_patient(patient_id) is True
    assert patient_id in [p["id"] for p in db.get_patients()]


def test_create_or_get_patient_matches_by_digits():
    """Поиск по телефону не зависит от форматирования."""
    first = db.create_or_get_patient("Повтор Повтор", "+7 900 777-88-99")
    second = db.create_or_get_patient("Повтор Повтор", "79007778899")
    assert first == second


# ---------------------------------------------------------------------------
# Пользователи (ЛР 19)
# ---------------------------------------------------------------------------
def test_create_user_rejects_duplicate_login():
    assert db.create_user("uniq-login", "hash", "client") is not None
    assert db.create_user("uniq-login", "hash", "client") is None


def test_get_user_by_login():
    user = db.get_user_by_login("admin")
    assert user is not None
    assert user["role"] == "admin"


# ---------------------------------------------------------------------------
# SMS-журнал (ЛР 20)
# ---------------------------------------------------------------------------
def test_sms_log_records_message():
    db.log_sms("+7 900 123-45-67", "Тестовое сообщение", appointment_id=None)
    messages = db.get_sms_log(limit=50)
    assert any("Тестовое сообщение" in m["message"] for m in messages)


# ---------------------------------------------------------------------------
# Статистика
# ---------------------------------------------------------------------------
def test_stats_keys():
    stats = db.get_stats()
    for key in ("patients", "doctors", "services", "today_appointments", "free_slots", "sms"):
        assert key in stats