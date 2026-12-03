"""Покрытие app.py через test_client в одном процессе (trace видит только свой процесс)."""
from __future__ import annotations

import os
import sys
import trace
from pathlib import Path

ROOT = Path(r"C:\Users\Roman\Desktop\uchebnaya")
BACKEND = ROOT / "src" / "backend"

os.chdir(ROOT)
sys.path.insert(0, str(BACKEND))
os.environ["STOM_DB"] = str(ROOT / "tests" / "test_project.db")

import subprocess  # noqa: E402

# свежая тестовая БД
subprocess.run(
    [sys.executable, str(ROOT / "src" / "db" / "init_db.py"),
     "--db", os.environ["STOM_DB"], "--reset"],
    cwd=str(ROOT), check=True, capture_output=True,
)

tracer = trace.Trace(count=1, trace=0)


def exercise():
    import app as app_module

    flask_app = app_module.app
    flask_app.config.update(TESTING=True)
    client = flask_app.test_client()

    def login(login_value, password):
        return client.post("/login", data={"login": login_value,
                                           "password": password},
                           follow_redirects=True)

    def logout():
        client.get("/logout")

    # публичные страницы
    for path in ["/", "/schedule", "/schedule?date=2026-12-04",
                 "/schedule?doctor_id=1", "/book", "/book?slot_id=1",
                 "/login", "/register", "/healthz", "/no-such-page"]:
        client.get(path)

    # запись пациента без входа
    client.post("/book", data={"slot_id": "1", "fio": "Тестов Тест",
                               "phone": "+7 900 000-11-22", "service_id": "1"},
                follow_redirects=True)

    # регистрация
    client.post("/register", data={
        "fio": "Новый Пациент", "phone": "+7 900 555-66-77",
        "login": "newpat", "password": "pass12345", "password2": "pass12345",
    }, follow_redirects=True)
    logout()

    # клиент
    login("client", "client123")
    for path in ["/my", "/my/reschedule/1"]:
        client.get(path)
    client.post("/my/reschedule/1", data={"new_slot_id": "5"}, follow_redirects=True)
    client.post("/my/cancel/3", follow_redirects=True)
    logout()

    # администратор
    login("admin", "admin123")
    for path in ["/admin", "/admin/schedule", "/admin/appointments",
                 "/admin/sms", "/patients", "/patients?show=archived",
                 "/admin/schedule?date=2026-12-05",
                 "/admin/schedule/sample.csv",
                 "/patients/1/edit"]:
        client.get(path)
    client.post("/admin/schedule/add", data={"doctor_id": "1",
                                             "date": "2026-12-11",
                                             "time": "18:00"}, follow_redirects=True)
    client.post("/admin/schedule/2/delete", follow_redirects=True)
    client.post("/add_patient", data={"fio": "Админ Тест",
                                      "phone": "+7 900 777-88-99"},
                follow_redirects=True)
    client.post("/patients/5/edit", data={"fio": "Админ Тест 2",
                                          "phone": "+7 900 777-88-00"},
                follow_redirects=True)
    client.post("/patients/5/delete", follow_redirects=True)
    client.post("/patients/5/restore", follow_redirects=True)
    client.post("/admin/appointments/2/cancel", follow_redirects=True)

    # импорт расписания из CSV (schedule_service)
    import io

    csv_ok = "date,time,doctor_id\n2026-12-15,09:00,1\n2026-12-15,10:00,1\n"
    client.post(
        "/admin/schedule/upload",
        data={"file": (io.BytesIO(csv_ok.encode("utf-8")), "s.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    csv_bad = "date,time,doctor_id\nне дата,не время,abc\n"
    client.post(
        "/admin/schedule/upload",
        data={"file": (io.BytesIO(csv_bad.encode("utf-8")), "bad.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    logout()

    # врач
    login("doctor", "doctor123")
    for path in ["/doctor", "/doctor?date=2026-12-04"]:
        client.get(path)
    logout()

    # 403: клиент в админку
    login("client", "client123")
    client.get("/admin")
    logout()


tracer.runfunc(exercise)
counts = tracer.results().counts

executed = {}
for (filename, lineno), hits in counts.items():
    p = Path(filename)
    if p.parent.name == "backend" and "uchebnaya" in str(p).lower():
        executed.setdefault(p.name, set()).add(lineno)

print("\n" + "=" * 68)
print(f"{'Файл':<28} {'SLOC':>6} {'Задета':>8} {'Покрытие':>10}")
print("-" * 68)
tot_s = tot_h = 0
for name in ["app.py", "db.py", "auth.py", "schedule_service.py", "sms_service.py"]:
    path = BACKEND / name
    sloc = sum(1 for raw in path.read_text(encoding="utf-8").splitlines()
               if raw.strip() and not raw.strip().startswith("#"))
    hit = len(executed.get(name, set()))
    tot_s += sloc
    tot_h += hit
    print(f"{name:<28} {sloc:>6} {hit:>8} {100.0 * hit / sloc:>9.1f}%")
print("-" * 68)
print(f"{'ИТОГО':<28} {tot_s:>6} {tot_h:>8} {100.0 * tot_h / tot_s:>9.1f}%")