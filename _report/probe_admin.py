"""Дополнительные пробы админских граничных случаев."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\Roman\Desktop\uchebnaya")
BACKEND = ROOT / "src" / "backend"

os.chdir(ROOT)
sys.path.insert(0, str(BACKEND))
os.environ["STOM_DB"] = str(ROOT / "tests" / "_probe4.db")

subprocess.run(
    [sys.executable, str(ROOT / "src" / "db" / "init_db.py"),
     "--db", os.environ["STOM_DB"], "--reset"],
    cwd=str(ROOT), check=True, capture_output=True,
)

import app as m  # noqa: E402
import db  # noqa: E402

m.app.config["TESTING"] = True
c = m.app.test_client()
c.post("/login", data={"login": "admin", "password": "admin123"},
       follow_redirects=True)

flashes: list[str] = []


def run(label, resp):
    body = resp.get_data(as_text=True)
    notes = [x for x in ["Запись отменена", "Нельзя", "уже отменена",
                         "не найдена", "Ошибка", "не выбран", "история"]
             if x in body]
    print(f"{label:<50} HTTP {resp.status_code}  {notes}")


print("--- повторная отмена уже отменённой записи ---")
rows = db.get_appointments_by_patient(1)
print("appointments:", [(a["id"], a["status"]) for a in rows])
aid = rows[0]["id"]
run("1-я отмена", c.post(f"/admin/appointments/{aid}/cancel", follow_redirects=True))
run("2-я отмена (повтор)", c.post(f"/admin/appointments/{aid}/cancel",
                                   follow_redirects=True))

print("\n--- слоты в прошлом ---")
print("слоты на 2020-01-01:", len(db.get_slots_for_date("2020-01-01")))
run("GET /book?slot_id=1 (слот 2026-12-04 09:00)",
    c.get("/book?slot_id=1"))

print("\n--- пациент: восстановление и архив ---")
p = db.get_patients()[0]
run("restore активного пациента",
    c.post(f"/patients/{p['id']}/restore", follow_redirects=True))
arch = db.add_patient("Архив Тест", "+7 900 123-45-67")
db.soft_delete_patient(arch)
run(f"GET /patients/{arch}/edit (архивный)",
    c.get(f"/patients/{arch}/edit"))

print("\n--- дубль слота ---")
slot = db.get_slots_for_date("2026-12-05", 1)[0]
print(f"add_slot(1, 2026-12-05, {slot['time']}) ->", db.add_slot(1, "2026-12-05", slot["time"]))

print("\n--- CSV без файла ---")
run("upload без файла", c.post("/admin/schedule/upload", data={},
                               follow_redirects=True))

print("\n--- удаление занятого слота ---")
booked = [s for s in db.get_slots_for_date("2026-12-04") if s["status"] == "booked"]
if booked:
    run(f"delete занятого слота #{booked[0]['id']}",
        c.post(f"/admin/schedule/{booked[0]['id']}/delete",
               data={"date": "2026-12-04"}, follow_redirects=True))

print("\n--- запись на занятый слот через POST ---")
if booked:
    resp = c.post("/book", data={"slot_id": str(booked[0]["id"]),
                                 "service_id": "1", "fio": "Тест Тест",
                                 "phone": "+7 900 000-00-00"},
                  follow_redirects=True)
    run(f"POST /book на занятый слот", resp)