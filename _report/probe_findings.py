"""Поиск реальных дефектов: CSV-импорт, пересечения, регистрация."""
from __future__ import annotations

import io
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\Roman\Desktop\uchebnaya")
BACKEND = ROOT / "src" / "backend"

os.chdir(ROOT)
sys.path.insert(0, str(BACKEND))
os.environ["STOM_DB"] = str(ROOT / "tests" / "_probe5.db")

subprocess.run(
    [sys.executable, str(ROOT / "src" / "db" / "init_db.py"),
     "--db", os.environ["STOM_DB"], "--reset"],
    cwd=str(ROOT), check=True, capture_output=True,
)

import app as m  # noqa: E402
import db  # noqa: E402

m.app.config["TESTING"] = True
c = m.app.test_client()
r = c.post("/login", data={"login": "admin", "password": "admin123"},
           follow_redirects=True)
print("login admin:", r.status_code)


def upload(csv_text, name="f.csv"):
    return c.post(
        "/admin/schedule/upload",
        data={"file": (io.BytesIO(csv_text.encode("utf-8")), name)},
        content_type="multipart/form-data",
        follow_redirects=True,
    )


def flashes(resp):
    body = resp.get_data(as_text=True)
    return re.findall(r'class="flash-text">([^<]+)<', body)


from datetime import date  # noqa: E402

print("\n" + "=" * 90)
print("A. seed: слоты на сегодня / завтра")
print("=" * 90)
today = date.today().isoformat()
print("today:", today, "| слотов на сегодня:", len(db.get_slots_for_date(today)))
from datetime import timedelta  # noqa: E402

tomorrow = (date.today() + timedelta(days=1)).isoformat()
print("tomorrow:", tomorrow, "| слотов:", len(db.get_slots_for_date(tomorrow)))

print("\n" + "=" * 90)
print("B. CSV: дата в прошлом")
print("=" * 90)
r = upload("date,time,doctor_id\n2020-01-01,10:00,1\n")
print("flash:", flashes(r))
print("слотов на 2020-01-01:", len(db.get_slots_for_date("2020-01-01")))

print("\n" + "=" * 90)
print("C. CSV: дубли внутри файла")
print("=" * 90)
r = upload("date,time,doctor_id\n2026-12-20,10:00,1\n2026-12-20,10:00,1\n"
           "2026-12-20,11:00,1\n")
print("flash:", flashes(r))
print("слоты на 2026-12-20:", [(s["time"], s["status"])
                               for s in db.get_slots_for_date("2026-12-20")])

print("\n" + "=" * 90)
print("D. CSV: точка с запятой вместо запятой")
print("=" * 90)
r = upload("date;time;doctor_id\n2026-12-21;12:00;1\n")
print("flash:", flashes(r))

print("\n" + "=" * 90)
print("E. CSV: пустой файл")
print("=" * 90)
r = upload("")
print("flash:", flashes(r))

print("\n" + "=" * 90)
print("F. Гонка: два пациента на один слот")
print("=" * 90)
slot = db.get_free_slots(limit=1)[0]
p1 = db.create_or_get_patient("Гонка Один", "+7 900 100-00-01")
p2 = db.create_or_get_patient("Гонка Два", "+7 900 100-00-02")
a1 = db.book_appointment(p1, slot["id"], 1)
a2 = db.book_appointment(p2, slot["id"], 1)
print(f"слот {slot['id']}: первая={a1}, вторая={a2} (ожидается None)")

print("\n" + "=" * 90)
print("G. Регистрация: границы валидации")
print("=" * 90)
c.get("/logout")
cases = [
    ("телефон '8-900-111-22-33'", "8-900-111-22-33", "t1", "Passw0rd!"),
    ("логин с пробелом 't 2'", "+7 900 111-22-34", "t 2", "Passw0rd!"),
    ("логин 2 символа", "+7 900 111-22-35", "t3", "Passw0rd!"),
    ("пароль 3 символа", "+7 900 111-22-36", "t4", "123"),
    ("пароль 6 символов", "+7 900 111-22-37", "t5", "123456"),
]
for label, phone, login_v, pwd in cases:
    r = c.post("/register", data={"fio": "Тестов Тест", "phone": phone,
                                  "login": login_v, "password": pwd,
                                  "password2": pwd}, follow_redirects=True)
    print(f"  {label:<28} HTTP {r.status_code}  {flashes(r)}")
    c.get("/logout")

print("\n" + "=" * 90)
print("H. Телефон: формат в БД и поиск пациента")
print("=" * 90)
for a in db.get_patients():
    print(f"  #{a['id']} {a['fio']:<22} {a['phone']}")