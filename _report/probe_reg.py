"""Точечная проверка валидации регистрации и входа."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\Roman\Desktop\uchebnaya")
BACKEND = ROOT / "src" / "backend"

os.chdir(ROOT)
sys.path.insert(0, str(BACKEND))
os.environ["STOM_DB"] = str(ROOT / "tests" / "_probe6.db")

subprocess.run(
    [sys.executable, str(ROOT / "src" / "db" / "init_db.py"),
     "--db", os.environ["STOM_DB"], "--reset"],
    cwd=str(ROOT), check=True, capture_output=True,
)

import app as m  # noqa: E402
import db  # noqa: E402

m.app.config["TESTING"] = True


def flashes(resp):
    return re.findall(r'class="flash-text">([^<]+)<', resp.get_data(as_text=True))


def try_register(phone, login_v, pwd):
    c = m.app.test_client()
    r = c.post("/register", data={"fio": "Тестов Тест", "phone": phone,
                                  "login": login_v, "password": pwd,
                                  "password2": pwd}, follow_redirects=True)
    ok = any("Регистрация завершена" in f for f in flashes(r))
    return ok, flashes(r)


print("=" * 80)
print("Регистрация: границы полей")
print("=" * 80)
cases = [
    ("телефон '8-900-111-22-33'", "8-900-111-22-33", "user01", "Passw0rd"),
    ("телефон '+7 (900) 111-22-33'", "+7 (900) 111-22-33", "user02", "Passw0rd"),
    ("телефон '12345'", "12345", "user03", "Passw0rd"),
    ("телефон 'телефон'", "телефон", "user04", "Passw0rd"),
    ("логин с пробелом 't 5'", "+7 900 111-22-39", "t 5", "Passw0rd"),
    ("логин 3 символа", "+7 900 111-22-40", "abc", "Passw0rd"),
    ("пароль 6 символов", "+7 900 111-22-41", "user07", "123456"),
    ("пароль 5 символов", "+7 900 111-22-42", "user08", "12345"),
    ("кириллический логин", "+7 900 111-22-43", "пользователь", "Passw0rd"),
    ("весь пробел в ФИО", "+7 900 111-22-44", "user10", "Passw0rd"),
]
for label, phone, login_v, pwd in cases:
    ok, fl = try_register(phone, login_v, pwd)
    mark = "ЗАРЕГИСТРИРОВАН" if ok else "отклонён"
    print(f"  {label:<32} {mark:<15} {fl}")

print("\n" + "=" * 80)
print("Что реально попало в БД")
print("=" * 80)
for u in db.get_connection().execute(
        "SELECT id, login, role FROM users ORDER BY id").fetchall():
    print(f"  #{u['id']:<3} {u['login']!r:<20} {u['role']}")

print("\n" + "=" * 80)
print("ФИО из одних пробелов")
print("=" * 80)
c = m.app.test_client()
r = c.post("/register", data={"fio": "   ", "phone": "+7 900 111-22-45",
                              "login": "spaces", "password": "Passw0rd",
                              "password2": "Passw0rd"}, follow_redirects=True)
print("  flashes:", flashes(r))
rows = db.get_connection().execute(
    "SELECT id, fio, phone FROM patients WHERE fio LIKE '%  %' OR fio = '' "
    "OR trim(fio) = ''").fetchall()
print("  пациенты с пустым/пробельным ФИО:", [(r['id'], repr(r['fio'])) for r in rows])