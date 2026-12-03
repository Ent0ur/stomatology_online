"""Авторизация и разграничение ролей (ЛР 19)."""

from __future__ import annotations

import functools
import hashlib

from flask import abort, flash, redirect, request, session, url_for

import db

ROLE_LABELS = {
    "admin": "Администратор",
    "client": "Пациент",
    "doctor": "Врач",
}


def hash_password(password: str) -> str:
    """SHA-256, как в отчёте ЛР 19."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_login(login: str, password: str):
    """Проверяет логин/пароль. Возвращает строку users или None."""
    user = db.get_user_by_login(login)
    if user and user["password_hash"] == hash_password(password):
        return user
    return None


def session_user():
    """Данные текущего пользователя из сессии (или None)."""
    if not session.get("user_id"):
        return None
    return {
        "id": session.get("user_id"),
        "login": session.get("login"),
        "role": session.get("role"),
        "role_label": ROLE_LABELS.get(session.get("role"), session.get("role")),
        "patient_id": session.get("patient_id"),
        "doctor_id": session.get("doctor_id"),
    }


def _login_redirect():
    next_url = request.path
    if request.query_string:
        next_url += "?" + request.query_string.decode("utf-8", "ignore")
    return redirect(url_for("login", next=next_url))


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Для доступа к этому разделу войдите в систему.", "info")
            return _login_redirect()
        return view(*args, **kwargs)

    return wrapped


def role_required(*roles):
    """Проверка роли на сервере: скрытые кнопки не являются защитой."""

    def decorator(view):
        @functools.wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                flash("Для доступа к этому разделу войдите в систему.", "info")
                return _login_redirect()
            if session.get("role") not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator