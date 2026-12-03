"""Покрытие тестами через stdlib trace (pytest-cov не установлен).

Запускаем pytest программно под trace.Trace с ограничением на src/backend.
"""
from __future__ import annotations

import os
import sys
import trace
from pathlib import Path

ROOT = Path(r"C:\Users\Roman\Desktop\uchebnaya")
BACKEND = str(ROOT / "src" / "backend")

os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(BACKEND))
os.environ["STOM_DB"] = str(ROOT / "tests" / "test_project.db")
os.environ["STOM_PORT"] = "5057"

tracer = trace.Trace(count=1, trace=0, ignoredirs=[sys.prefix, sys.exec_prefix])

import pytest  # noqa: E402


def run():
    pytest.main(["-m", "not ui", "-q", "--no-header", "-p", "no:cacheprovider"])


tracer.runfunc(run)
results = tracer.results()
counts = results.counts

# Для каждого файла бэкенда: сколько строк реально исполнилось
executed = {}
for (filename, lineno), hits in counts.items():
    if BACKEND.lower() in filename.lower():
        executed.setdefault(Path(filename).name, set()).add(lineno)

print("\n" + "=" * 70)
print(f"{'Файл':<28} {'Исполнено строк':>16}")
for name in sorted(executed):
    print(f"{name:<28} {len(executed[name]):>16}")

import ast  # noqa: E402

print("\n" + "=" * 70)
print(f"{'Файл':<28} {'SLOC':>6} {'Задета строк':>13} {'Покрытие':>9}")
total_sloc = 0
total_hit = 0
for name in ["app.py", "db.py", "auth.py", "schedule_service.py", "sms_service.py"]:
    path = Path(BACKEND) / name
    if not path.exists():
        continue
    tree = ast.parse(path.read_text(encoding="utf-8"))
    # строки, содержащие исполняемый код (упрощённо: строки тел функций/модуля)
    sloc = 0
    for raw in path.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if s and not s.startswith("#"):
            sloc += 1
    hit = len(executed.get(name, set()))
    total_sloc += sloc
    total_hit += hit
    print(f"{name:<28} {sloc:>6} {hit:>13} {100.0 * hit / sloc:>8.1f}%")

print("-" * 70)
print(f"{'ИТОГО':<28} {total_sloc:>6} {total_hit:>13} {100.0 * total_hit / total_sloc:>8.1f}%")