"""Точная проверка двух кандидатов в дефекты."""
from __future__ import annotations

import io
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\Roman\Desktop\uchebnaya")
BACKEND = ROOT / "src" / "backend"

os.chdir(ROOT)
sys.path.insert(0, str(BACKEND))
os.environ["STOM_DB"] = str(ROOT / "tests" / "_probe7.db")

subprocess.run(
    [sys.executable, str(ROOT / "src" / "db" / "init_db.py"),
     "--db", os.environ["STOM_DB"], "--reset"],
    cwd=str(ROOT), check=True, capture_output=True,
)

import schedule_service  # noqa: E402
import db  # noqa: E402

print("=" * 80)
print("Дефект 1: счётчик «пропущено» не учитывает строки, отсеянные валидацией")
print("=" * 80)
csv_text = "doctor_id,date,time\n1,2020-01-01,10:00\n1,2026-12-25,10:00\n"
result = schedule_service.process_schedule_upload(io.BytesIO(csv_text.encode()))
print("результат:", result)
print()
print(f"  строк в файле      : {result['rows']}")
print(f"  прошло валидацию   : {result['valid']}")
print(f"  добавлено          : {result['added']}")
print(f"  пропущено (счётчик): {result['skipped']}")
print(f"  ошибок             : {len(result['errors'])}")
print()
print("  Ожидалось: пропущено = 1 (строка с прошедшей датой отброшена),")
print("  фактически счётчик показывает 0 — строка потерялась без учёта.")

print("\n" + "=" * 80)
print("Дефект 2: логин не проверяется на формат")
print("=" * 80)
import app as m  # noqa: E402

m.app.config["TESTING"] = True
cases = ["t 5", "пользователь", "user@#$", "  ab  cd  "]
for login_value in cases:
    c = m.app.test_client()
    r = c.post("/register", data={"fio": "Тест Логин", "phone": "+7 900 555-00-11",
                                  "login": login_value, "password": "Passw0rd",
                                  "password2": "Passw0rd"}, follow_redirects=True)
    body = r.get_data(as_text=True)
    ok = "Регистрация завершена" in body
    print(f"  {login_value!r:<22} -> {'ЗАРЕГИСТРИРОВАН' if ok else 'отклонён'}")

conn = db.get_connection()
print("\n  в таблице users:")
for row in conn.execute("SELECT id, login FROM users WHERE id > 3"):
    print(f"    #{row['id']} login={row['login']!r}")