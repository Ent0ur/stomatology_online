"""Проба приложения на граничные случаи — ищем реальные дефекты.

Запуск: .venv\\Scripts\\python.exe _report\\probe_defects.py
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\Roman\Desktop\uchebnaya")
BACKEND = ROOT / "src" / "backend"
TEST_DB = ROOT / "tests" / "_probe.db"

os.chdir(ROOT)
sys.path.insert(0, str(BACKEND))
os.environ["STOM_DB"] = str(TEST_DB)

subprocess.run(
    [sys.executable, str(ROOT / "src" / "db" / "init_db.py"),
     "--db", str(TEST_DB), "--reset"],
    cwd=str(ROOT), check=True, capture_output=True,
)

import app as app_module  # noqa: E402
import db  # noqa: E402

flask_app = app_module.app
flask_app.config.update(TESTING=False, PROPAGATE_EXCEPTIONS=False)
c = flask_app.test_client()


def login(user, pwd):
    c.get("/login")
    r = c.post("/login", data={"login": user, "password": pwd},
               follow_redirects=False)
    return r


def show(label, resp, needles=()):
    status = resp.status_code
    body = resp.get_data(as_text=True)
    hit = [n for n in needles if n in body]
    print(f"{label:<58} HTTP {status}  len={len(body):<6} {hit if hit else ''}")
    return resp


print("=" * 100)
print("1. Вход и роли")
print("=" * 100)
r = login("client", "client123")
print("client login ->", r.status_code, r.headers.get("Location"))

# IDOR: чужой приём
print("\n" + "=" * 100)
print("2. Доступ к чужой записи (IDOR)")
print("=" * 100)
rows = db.get_appointments_by_patient(2)
print("у пациента #2 записей:", len(rows))
for aid in [1, 2, 3, 999]:
    resp = c.get(f"/my/reschedule/{aid}")
    body = resp.get_data(as_text=True)
    print(f"  GET /my/reschedule/{aid:<4} -> HTTP {resp.status_code}",
          "| 'Доступ запрещён'" if "Доступ запрещён" in body else
          "| открылась форма переноса" if "select-new-slot" in body else "")
c.get("/logout")

print("\n" + "=" * 100)
print("3. Валидация записи (форма /book)")
print("=" * 100)
cases = [
    ("пустое ФИО", {"slot_id": "1", "fio": "", "phone": "+7 900 111-22-33",
                   "service_id": "1"}),
    ("короткое ФИО", {"slot_id": "1", "fio": "А", "phone": "+7 900 111-22-33",
                     "service_id": "1"}),
    ("телефон без цифр", {"slot_id": "1", "fio": "Тест Тест",
                          "phone": "телефон", "service_id": "1"}),
    ("телефон 5 цифр", {"slot_id": "1", "fio": "Тест Тест",
                        "phone": "12345", "service_id": "1"}),
    ("несуществующая услуга", {"slot_id": "1", "fio": "Тест Тест",
                               "phone": "+7 900 111-22-33",
                               "service_id": "999"}),
    ("слот 999999", {"slot_id": "999999", "fio": "Тест Тест",
                     "phone": "+7 900 111-22-33", "service_id": "1"}),
    ("слот -1", {"slot_id": "-1", "fio": "Тест Тест",
                 "phone": "+7 900 111-22-33", "service_id": "1"}),
    ("слот как текст", {"slot_id": "abc", "fio": "Тест Тест",
                        "phone": "+7 900 111-22-33", "service_id": "1"}),
    ("корректная запись", {"slot_id": "2", "fio": "Тест Тест",
                           "phone": "+7 900 111-22-33", "service_id": "1"}),
]
for label, data in cases:
    resp = c.post("/book", data=data, follow_redirects=True)
    body = resp.get_data(as_text=True)
    err = ""
    for marker in ["Укажите ФИО", "Укажите телефон", "Выберите услугу",
                   "Слот не найден", "уже занято", "уже прошло"]:
        if marker in body:
            err += marker + "; "
    print(f"  {label:<26} HTTP {resp.status_code}  {err or 'без ошибки'}")

print("\n" + "=" * 100)
print("4. Публичные страницы с некорректными параметрами")
print("=" * 100)
for url in ["/schedule?date=2020-01-01", "/schedule?date=not-a-date",
            "/schedule?date=", "/schedule?doctor_id=-5",
            "/schedule?doctor_id=abc", "/book?slot_id=-1",
            "/book?slot_id=abc", "/book?slot_id=999999",
            "/success", "/success/999", "/no-such-page"]:
    resp = c.get(url)
    print(f"  {url:<32} HTTP {resp.status_code}")

print("\n" + "=" * 100)
print("5. Регистрация")
print("=" * 100)
reg_cases = [
    ("пустые поля", {"fio": "", "phone": "", "login": "", "password": "",
                     "password2": ""}),
    ("короткий логин", {"fio": "Иванов Иван", "phone": "+7 900 222-33-44",
                        "login": "ab", "password": "SI_SECRET_PASSWORD_AAAA1111",
                        "password2": "SI_SECRET_PASSWORD_AAAA1111"}),
    ("пароли не совпали", {"fio": "Иванов Иван", "phone": "+7 900 222-33-44",
                           "login": "ivanov", "password": "SI_SECRET_PASSWORD_A1B2C3D4",
                           "password2": "SI_SECRET_PASSWORD_E5F6G7H8"}),
    ("занятый логин", {"fio": "Иванов Иван", "phone": "+7 900 222-33-44",
                       "login": "client", "password": "SI_SECRET_PASSWORD_A1B2C3D4",
                       "password2": "SI_SECRET_PASSWORD_A1B2C3D4"}),
    ("корректная", {"fio": "Иванов Иван", "phone": "+7 900 222-33-44",
                    "login": "ivanov", "password": "SI_SECRET_PASSWORD_A1B2C3D4",
                    "password2": "SI_SECRET_PASSWORD_A1B2C3D4"}),
]
for label, data in reg_cases:
    c.get("/logout")
    resp = c.post("/register", data=data, follow_redirects=True)
    body = resp.get_data(as_text=True)
    err = ""
    for marker in ["Укажите", "не совпадают", "уже занят", "минимум",
                   "формате", "Вы вошли"]:
        if marker in body:
            err += marker + "; "
    print(f"  {label:<22} HTTP {resp.status_code}  {err or '—'}")

print("\n" + "=" * 100)
print("6. Админ: доступ и удаление слота с историей")
print("=" * 100)
c.get("/logout")
login("admin", "admin123")
for url in ["/admin", "/admin/schedule", "/admin/appointments", "/admin/sms",
            "/patients", "/admin/schedule?date=bad-date"]:
    resp = c.get(url)
    print(f"  {url:<34} HTTP {resp.status_code}")

patients = db.get_patients()
slot = db.get_free_slots(limit=1)[0]
aid = db.book_appointment(patients[0]["id"], slot["id"], 1)
db.cancel_appointment(aid)
resp = c.post(f"/admin/schedule/{slot['id']}/delete",
              data={"date": slot["date"]}, follow_redirects=True)
body = resp.get_data(as_text=True)
print(f"  удаление слота с историей -> HTTP {resp.status_code}",
      "| 'история записей'" if "история записей" in body else "| сообщения нет")

print("\n" + "=" * 100)
print("7. Роль: клиент в админке, врач в чужом кабинете")
print("=" * 100)
c.get("/logout")
login("client", "client123")
for url in ["/admin", "/patients", "/doctor"]:
    resp = c.get(url)
    print(f"  client {url:<12} HTTP {resp.status_code}")
c.get("/logout")
login("doctor", "doctor123")
for url in ["/admin", "/patients", "/my"]:
    resp = c.get(url)
    print(f"  doctor {url:<12} HTTP {resp.status_code}")