"""Интеграционные тесты по HTTP против запущенного Flask-сервера.

Проверяют стыки «форма → маршрут → БД» (ЛР 20) без браузера:
коды ответов, редиректы, разграничение ролей, валидацию, обработку ошибок.
"""

from __future__ import annotations

import http.cookiejar
import io
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

import pytest

import db
from conftest import DEMO_PASSWORDS


class HttpSession:
    """Мини-клиент на стандартной библиотеке: cookie + form/files POST."""

    def __init__(self):
        # Один cookie-jar на всю сессию: иначе вход не сохраняется
        # и все защищённые страницы отвечают редиректом на /login.
        self.jar = http.cookiejar.CookieJar()
        self.base = ""

    def absolute(self, url):
        if url.startswith("http"):
            return url
        return self.base + url

    def request(self, url, data=None, files=None, allow_redirects=True, timeout=10, method=None):
        url = self.absolute(url)
        headers = {}
        body = None
        method = method or ("POST" if (files is not None or data is not None) else "GET")

        if method == "POST":
            if files:
                boundary = "----pytestboundary1234567890"
                chunks = []
                for name, value in (data or {}).items():
                    chunks.append(
                        '--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n'
                        "%s\r\n" % (boundary, name, value)
                    )
                for field, (filename, content, ctype) in files.items():
                    if hasattr(content, "read"):
                        content = content.read()
                    chunks.append(
                        '--%s\r\nContent-Disposition: form-data; name="%s"; '
                        'filename="%s"\r\nContent-Type: %s\r\n\r\n'
                        % (boundary, field, filename, ctype)
                    )
                    chunks.append(
                        content.decode("utf-8")
                        if isinstance(content, bytes)
                        else str(content)
                    )
                    chunks.append("\r\n")
                chunks.append("--%s--\r\n" % boundary)
                body = "".join(chunks).encode("utf-8")
                headers["Content-Type"] = "multipart/form-data; boundary=%s" % boundary
            else:
                body = urllib.parse.urlencode(data or {}).encode("utf-8")
                headers["Content-Type"] = "application/x-www-form-urlencoded"

        req = urllib.request.Request(url, data=body, headers=headers, method=method)

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                return None

        handlers = [urllib.request.HTTPCookieProcessor(self.jar)]
        if not allow_redirects:
            handlers.append(NoRedirect())
        opener = urllib.request.build_opener(*handlers)
        try:
            with opener.open(req, timeout=timeout) as response:
                return Response(
                    response.status,
                    response.read().decode("utf-8", "replace"),
                    response.headers.get("Location", ""),
                )
        except urllib.error.HTTPError as error:
            return Response(
                error.code,
                error.read().decode("utf-8", "replace"),
                error.headers.get("Location", ""),
            )

    def get(self, url, **kwargs):
        kwargs.setdefault("method", "GET")
        return self.request(url, **kwargs)

    def post(self, url, data=None, files=None, **kwargs):
        kwargs.setdefault("method", "POST")
        return self.request(url, data=data, files=files, **kwargs)


class Response:
    def __init__(self, status_code, text, location):
        self.status_code = status_code
        self.text = text
        self.headers = {"Location": location}


@pytest.fixture
def session(server):
    s = HttpSession()
    s.base = server
    return s


def login(session, base_url, kind="admin"):
    return session.post(
        "%s/login" % base_url,
        data={"login": kind, "password": DEMO_PASSWORDS[kind]},
        allow_redirects=False,
    )


# ---------------------------------------------------------------------------
# Публичные страницы
# ---------------------------------------------------------------------------
def test_index_ok(session, server):
    r = session.get("%s/" % server, timeout=10)
    assert r.status_code == 200
    assert "Стоматология" in r.text


def test_schedule_shows_slots(session, server):
    r = session.get("%s/schedule" % server, timeout=10)
    assert r.status_code == 200
    assert "slot-free" in r.text


def test_healthz(server):
    with urllib.request.urlopen("%s/healthz" % server, timeout=10) as response:
        assert response.status == 200
        assert response.read().decode() == "ok"


def test_static_assets(session, server):
    for path in ("/static/css/style.css", "/static/js/app.js"):
        r = session.get("%s%s" % (server, path), timeout=10)
        assert r.status_code == 200, path


def test_404_page(session, server):
    r = session.get("%s/no-such-page" % server, timeout=10)
    assert r.status_code == 404
    assert "Страница не найдена" in r.text


# ---------------------------------------------------------------------------
# Авторизация и роли (ЛР 19)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("role", ["admin", "client", "doctor"])
def test_login_success(session, server, role):
    r = login(session, server, role)
    assert r.status_code == 302
    assert "/login" not in r.headers.get("Location", "")


def test_login_wrong_password(session, server):
    r = session.post(
        "%s/login" % server,
        data={"login": "admin", "password": "definitely-wrong"},
        timeout=10,
    )
    assert "Неверный логин или пароль" in r.text


def test_login_unknown_user(session, server):
    r = session.post(
        "%s/login" % server,
        data={"login": "no-such-user", "password": "whatever"},
        timeout=10,
    )
    assert "Неверный логин или пароль" in r.text


@pytest.mark.parametrize("path", ["/admin", "/patients", "/my", "/doctor"])
def test_protected_pages_redirect_anonymous(session, server, path):
    r = session.get("%s%s" % (server, path), allow_redirects=False, timeout=10)
    assert r.status_code == 302
    assert "/login" in r.headers.get("Location", "")


@pytest.mark.parametrize("path", ["/admin", "/patients", "/admin/schedule", "/admin/sms"])
def test_client_forbidden_from_admin(session, server, path):
    login(session, server, "client")
    r = session.get("%s%s" % (server, path), timeout=10)
    assert r.status_code == 403


def test_admin_forbidden_from_doctor_area(session, server):
    login(session, server, "admin")
    r = session.get("%s/doctor" % server, timeout=10)
    assert r.status_code == 403


def test_logout(session, server):
    login(session, server, "admin")
    r = session.get("%s/logout" % server, allow_redirects=False, timeout=10)
    assert r.status_code == 302
    after = session.get("%s/admin" % server, allow_redirects=False, timeout=10)
    assert after.status_code == 302


# ---------------------------------------------------------------------------
# Регистрация (ЛР 19)
# ---------------------------------------------------------------------------
def test_register_creates_client(session, server):
    r = session.post(
        "%s/register" % server,
        data={
            "fio": "Интеграции Тест",
            "phone": "+7 902 111-22-33",
            "login": "newclient",
            "password": "secret1",
            "password2": "secret1",
        },
        allow_redirects=False,
        timeout=10,
    )
    assert r.status_code == 302
    assert "/my" in r.headers.get("Location", "")
    assert session.get("%s/my" % server, timeout=10).status_code == 200


@pytest.mark.parametrize(
    "payload,expected",
    [
        ({"login": "ab"}, "минимум 3 символа"),
        ({"password": "123", "password2": "123"}, "минимум 6 символов"),
        ({"password2": "other1"}, "не совпадают"),
        ({"login": "client"}, "уже занят"),
    ],
)
def test_register_validation(session, server, payload, expected):
    data = {
        "fio": "Тестов Тест",
        "phone": "+7 902 111-22-33",
        "login": "validlogin",
        "password": "secret1",
        "password2": "secret1",
    }
    data.update(payload)
    r = session.post("%s/register" % server, data=data, timeout=10)
    assert expected in r.text


# ---------------------------------------------------------------------------
# Сценарий записи (ЛР 7–8, 16)
# ---------------------------------------------------------------------------
def test_booking_flow(session, server):
    slot = db.get_free_slots(limit=1)[0]
    form = session.get("%s/book?slot_id=%s" % (server, slot["id"]), timeout=10)
    assert form.status_code == 200
    assert "Подтвердить запись" in form.text

    r = session.post(
        "%s/book" % server,
        data={
            "slot_id": slot["id"],
            "fio": "Сценарий Запись",
            "phone": "+7 903 444-55-66",
            "service_id": 1,
        },
        allow_redirects=False,
        timeout=10,
    )
    assert r.status_code == 302
    assert "/success/" in r.headers.get("Location", "")

    success = session.get(r.headers["Location"], timeout=10)
    assert success.status_code == 200
    assert "Запись успешно оформлена" in success.text

    # слот занят, запись сохранена, SMS записано в журнал
    assert db.get_slot(slot["id"])["status"] == "booked"
    appointment_id = int(re.search(r"/success/(\d+)", r.headers["Location"]).group(1))
    assert db.get_sms_for_appointment(appointment_id) is not None


def test_booking_taken_slot_rejected(session, server):
    slot = db.get_free_slots(limit=1)[0]
    payload = {
        "slot_id": slot["id"],
        "fio": "Первый Пациент",
        "phone": "+7 903 444-55-66",
        "service_id": 1,
    }
    first = session.post("%s/book" % server, data=payload, allow_redirects=False, timeout=10)
    assert first.status_code == 302

    payload["fio"] = "Второй Пациент"
    payload["phone"] = "+7 903 444-55-77"
    second = session.post("%s/book" % server, data=payload, allow_redirects=False, timeout=10)
    assert "/success/" not in second.headers.get("Location", "")


@pytest.mark.parametrize(
    "payload,expected",
    [
        ({"fio": "А"}, "минимум 2 символа"),
        ({"phone": "123"}, "формате"),
        ({"service_id": 9999}, "справочника"),
    ],
)
def test_booking_validation(session, server, payload, expected):
    slot = db.get_free_slots(limit=1)[0]
    data = {
        "slot_id": slot["id"],
        "fio": "Валидация Тест",
        "phone": "+7 904 000-11-22",
        "service_id": 1,
    }
    data.update(payload)
    r = session.post("%s/book" % server, data=data, timeout=10)
    assert expected in r.text


def test_success_page_hides_foreign_appointments(session, server):
    """IDOR: чужую карточку записи нельзя открыть по номеру."""
    r = session.get("%s/success/1" % server, allow_redirects=False, timeout=10)
    assert r.status_code in (302, 403)
    assert "Петров" not in r.text


# ---------------------------------------------------------------------------
# CRUD пациентов (ЛР 16–17)
# ---------------------------------------------------------------------------
def test_admin_add_and_archive_patient(session, server):
    login(session, server, "admin")
    r = session.post(
        "%s/add_patient" % server,
        data={"fio": "Новый Пациент", "phone": "+7 905 111-22-33"},
        allow_redirects=True,
        timeout=10,
    )
    assert r.status_code == 200
    assert "Пациент добавлен" in r.text

    page = session.get("%s/patients" % server, timeout=10)
    assert "Новый Пациент" in page.text


def test_admin_add_patient_invalid(session, server):
    login(session, server, "admin")
    r = session.post(
        "%s/add_patient" % server,
        data={"fio": "А", "phone": "12"},
        allow_redirects=True,
        timeout=10,
    )
    assert "Заполните все поля корректно" in r.text


def test_admin_edit_patient(session, server):
    login(session, server, "admin")
    patient_id = db.get_patients()[0]["id"]
    r = session.post(
        "%s/patients/%s/edit" % (server, patient_id),
        data={"fio": "Изменённый Пациент", "phone": "+7 905 999-88-77"},
        allow_redirects=True,
        timeout=10,
    )
    assert "Данные пациента обновлены" in r.text
    assert db.get_patient(patient_id)["fio"] == "Изменённый Пациент"


def test_admin_archive_and_restore(session, server):
    login(session, server, "admin")
    patients = db.get_patients()
    target = patients[-1]

    r = session.post(
        "%s/patients/%s/delete" % (server, target["id"]),
        allow_redirects=True,
        timeout=10,
    )
    assert "перемещён в архив" in r.text

    archived = session.get("%s/patients?archived=1" % server, timeout=10)
    assert target["fio"] in archived.text

    restore = session.post(
        "%s/patients/%s/restore" % (server, target["id"]),
        allow_redirects=True,
        timeout=10,
    )
    assert "восстановлен" in restore.text


# ---------------------------------------------------------------------------
# Расписание администратора (ЛР 19, 21–26)
# ---------------------------------------------------------------------------
def test_admin_add_slot(session, server):
    login(session, server, "admin")
    day = (date.today() + timedelta(days=6)).isoformat()
    r = session.post(
        "%s/admin/schedule/add" % server,
        data={"doctor_id": 2, "date": day, "time": "13:45"},
        allow_redirects=True,
        timeout=10,
    )
    assert "Слот добавлен" in r.text


def test_admin_add_slot_in_past(session, server):
    login(session, server, "admin")
    r = session.post(
        "%s/admin/schedule/add" % server,
        data={"doctor_id": 1, "date": "2020-01-01", "time": "10:00"},
        allow_redirects=True,
        timeout=10,
    )
    assert "прошлом" in r.text


def test_admin_csv_upload(session, server):
    login(session, server, "admin")
    day = (date.today() + timedelta(days=7)).isoformat()
    body = "doctor_id,date,time\n1,%s,08:45\n" % day
    r = session.post(
        "%s/admin/schedule/upload" % server,
        files={"file": ("schedule.csv", io.BytesIO(body.encode("utf-8")), "text/csv")},
        allow_redirects=True,
        timeout=10,
    )
    assert "Слоты загружены" in r.text


def test_admin_csv_upload_invalid(session, server):
    login(session, server, "admin")
    body = "doctor_id,date,time\n999,2020-01-01,10:00\nabc,xx,yy\n"
    r = session.post(
        "%s/admin/schedule/upload" % server,
        files={"file": ("bad.csv", io.BytesIO(body.encode("utf-8")), "text/csv")},
        allow_redirects=True,
        timeout=10,
    )
    assert r.status_code == 200
    assert "не найден" in r.text or "неверная" in r.text


def test_admin_sample_csv(session, server):
    login(session, server, "admin")
    r = session.get("%s/admin/schedule/sample.csv" % server, timeout=10)
    assert r.status_code == 200
    assert "doctor_id" in r.text


def test_admin_delete_slot_with_history_rejected(session, server):
    """Слот с историей записи не удаляется и не роняет страницу (был 500)."""
    login(session, server, "admin")
    patients = db.get_patients()
    slot = db.get_free_slots(limit=1)[0]
    appointment_id = db.book_appointment(patients[0]["id"], slot["id"], 1)
    db.cancel_appointment(appointment_id)

    r = session.post(
        "%s/admin/schedule/%s/delete" % (server, slot["id"]),
        data={"date": slot["date"]},
        allow_redirects=True,
        timeout=10,
    )
    assert r.status_code == 200
    assert "история записей" in r.text
    assert db.get_slot(slot["id"]) is not None


# ---------------------------------------------------------------------------
# Отмена и перенос (ЛР 4)
# ---------------------------------------------------------------------------
def test_client_cancel_own_appointment(session, server):
    login(session, server, "client")
    rows = [a for a in db.get_appointments_by_patient(1) if a["status"] == "active"]
    target = next((a for a in rows if db.can_patient_change(a)), None)
    assert target is not None, "демо-запись должна позволять отмену"

    r = session.post(
        "%s/my/cancel/%s" % (server, target["id"]),
        allow_redirects=True,
        timeout=10,
    )
    assert "Запись отменена" in r.text
    assert db.get_slot(target["slot_id"])["status"] == "free"


def test_client_cannot_cancel_foreign_appointment(session, server):
    login(session, server, "client")
    conn = db.get_connection()
    try:
        row = conn.execute(
            """SELECT a.id FROM appointments a
               WHERE a.patient_id != 1 AND a.status = 'active' LIMIT 1"""
        ).fetchone()
    finally:
        conn.close()
    if not row:
        pytest.skip("нет чужой активной записи")
    r = session.post(
        "%s/my/cancel/%s" % (server, row["id"]),
        allow_redirects=False,
        timeout=10,
    )
    assert r.status_code == 403


def test_client_reschedule_own_appointment(session, server):
    login(session, server, "client")
    rows = [a for a in db.get_appointments_by_patient(1) if a["status"] == "active"]
    target = next((a for a in rows if db.can_patient_change(a)), None)
    assert target is not None

    free = [
        slot
        for slot in db.get_free_slots(doctor_id=target["doctor_id"], limit=300)
        if slot["id"] != target["slot_id"]
    ]
    if not free:
        pytest.skip("нет свободных слотов у этого врача")

    r = session.post(
        "%s/my/reschedule/%s" % (server, target["id"]),
        data={"new_slot_id": free[0]["id"]},
        allow_redirects=True,
        timeout=10,
    )
    assert "перенесена" in r.text


# ---------------------------------------------------------------------------
# Страница администратора: записи и SMS
# ---------------------------------------------------------------------------
def test_admin_appointments_page(session, server):
    login(session, server, "admin")
    r = session.get("%s/admin/appointments" % server, timeout=10)
    assert r.status_code == 200


def test_admin_cancel_appointment(session, server):
    login(session, server, "admin")
    slot = db.get_free_slots(limit=1)[0]
    appointment_id = db.book_appointment(db.get_patients()[0]["id"], slot["id"], 1)
    r = session.post(
        "%s/admin/appointments/%s/cancel" % (server, appointment_id),
        data={"date": slot["date"]},
        allow_redirects=True,
        timeout=10,
    )
    assert "Запись отменена" in r.text


def test_admin_sms_page(session, server):
    login(session, server, "admin")
    slot = db.get_free_slots(limit=1)[0]
    session.post(
        "%s/book" % server,
        data={
            "slot_id": slot["id"],
            "fio": "Смс Тест",
            "phone": "+7 906 111-22-33",
            "service_id": 1,
        },
        timeout=10,
    )
    r = session.get("%s/admin/sms" % server, timeout=10)
    assert r.status_code == 200
    assert "+7 906 111-22-33" in r.text