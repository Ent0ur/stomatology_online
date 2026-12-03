"""Имитация внешнего сервиса SMS-уведомлений (актор из ЛР 5–6).

В учебном проекте сообщения не отправляются реально: они сохраняются
в таблицу sms_log и дублируются в app.log. Это позволяет проверить
сценарий «Система → сервис SMS → пациент» автотестами.
"""

from __future__ import annotations

import logging

import db

logger = logging.getLogger("stomatology")


def send_sms(phone: str, message: str, appointment_id=None) -> str:
    """Сохраняет сообщение и возвращает статус доставки."""
    status = "sent"
    try:
        db.log_sms(phone, message, status=status, appointment_id=appointment_id)
        logger.info("SMS для %s: %s", phone, message)
    except Exception:  # сбой внешнего сервиса не должен ронять запись
        status = "failed"
        logger.exception("Не удалось отправить SMS на %s", phone)
    return status


def send_booking_sms(appointment) -> str:
    message = (
        f"Стоматология Онлайн: вы записаны на {appointment['date']} "
        f"в {appointment['time']} к врачу {appointment['doctor_fio']}. "
        f"Услуга: {appointment['service_name']}. Запись №{appointment['id']}."
    )
    return send_sms(appointment["patient_phone"], message, appointment["id"])


def send_cancel_sms(appointment) -> str:
    message = (
        f"Стоматология Онлайн: запись №{appointment['id']} на "
        f"{appointment['date']} {appointment['time']} отменена."
    )
    return send_sms(appointment["patient_phone"], message, appointment["id"])


def send_move_sms(appointment) -> str:
    message = (
        f"Стоматология Онлайн: запись №{appointment['id']} перенесена на "
        f"{appointment['date']} в {appointment['time']}."
    )
    return send_sms(appointment["patient_phone"], message, appointment["id"])