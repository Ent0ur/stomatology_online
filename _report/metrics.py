"""Сбор метрик проекта: SLOC, размеры файлов, хеши."""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\Roman\Desktop\uchebnaya")

FILES = [
    "src/backend/app.py",
    "src/backend/db.py",
    "src/backend/auth.py",
    "src/backend/schedule_service.py",
    "src/backend/sms_service.py",
    "src/backend/seed_data.py",
    "src/db/init_db.py",
    "src/frontend/static/js/app.js",
    "tests/conftest.py",
    "tests/test_http.py",
    "tests/test_db.py",
    "tests/test_ui.py",
]


def sloc(path: Path):
    """SLOC — непустые строки без учёта комментариев."""
    total = 0
    blank = 0
    comment = 0
    for raw in path.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if not s:
            blank += 1
        elif s.startswith("#"):
            comment += 1
        else:
            total += 1
    return total, blank, comment


def file_hash(path: Path):
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


print(f"{'Файл':<40} {'SLOC':>6} {'Пустых':>7} {'Комм.':>6} {'Строк':>6} {'Всего байт':>11}")
print("-" * 82)
grand = 0
for rel in FILES:
    p = ROOT / rel
    if not p.exists():
        print(f"{rel:<40} MISSING")
        continue
    s, b, c = sloc(p)
    lines = len(p.read_text(encoding="utf-8").splitlines())
    grand += s
    print(f"{rel:<40} {s:>6} {b:>7} {c:>6} {lines:>6} {p.stat().st_size:>11}")
print("-" * 82)
print(f"{'ИТОГО (перечисленные файлы)':<40} {grand:>6}")

print("\n=== SHA-256 ===")
for rel in ["src/backend/db.py", "src/db/schema.sql", "README.md",
            "src/backend/app.py", "src/frontend/static/css/style.css"]:
    p = ROOT / rel
    print(f"{rel:<42} {file_hash(p)}")

# все файлы src одним числом
all_src = 0
for p in ROOT.glob("src/**/*.py"):
    if "__pycache__" in str(p):
        continue
    all_src += sloc(p)[0]
print("\nSLOC только .py в src/:", all_src)

all_tests = 0
for p in ROOT.glob("tests/*.py"):
    all_tests += sloc(p)[0]
print("SLOC .py в tests/:", all_tests)