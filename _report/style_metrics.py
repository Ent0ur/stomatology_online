"""Метрики стилистики (ЛР 22): длина функций, комментарии, вложенность, имена."""
from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(r"C:\Users\Roman\Desktop\uchebnaya")
FILES = [
    "src/backend/app.py",
    "src/backend/db.py",
    "src/backend/auth.py",
    "src/backend/schedule_service.py",
    "src/frontend/static/js/app.js",
]


def max_depth(node, depth=0):
    """Максимальная глубина вложенности блоков."""
    best = depth
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.If, ast.For, ast.While, ast.Try, ast.With,
                              ast.FunctionDef, ast.AsyncFunctionDef)):
            best = max(best, max_depth(child, depth + 1))
        else:
            best = max(best, max_depth(child, depth))
    return best


print(f"{'Файл':<32} {'Строк':>6} {'Функц':>6} {'Ср.длина':>9} {'Макс':>5} "
      f"{'Комм.%':>7} {'Глуб.влож':>10}")
print("-" * 92)

for rel in FILES:
    path = ROOT / rel
    src = path.read_text(encoding="utf-8")
    lines = src.splitlines()

    if rel.endswith(".js"):
        # для JS — грубая оценка по регуляркам
        n_func = len(re.findall(r"function\s*\(", src))
        print(f"{rel:<32} {len(lines):>6} {n_func:>6} {'—':>9} {'—':>5} "
              f"{'—':>7} {'—':>10}")
        continue

    tree = ast.parse(src)
    funcs = [n for n in ast.walk(tree)
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    lengths = [(f.end_lineno - f.lineno + 1) for f in funcs]
    comment = sum(1 for l in lines if l.strip().startswith("#"))
    code_lines = sum(1 for l in lines if l.strip())
    depth = max((max_depth(f) for f in funcs), default=0)

    print(f"{rel:<32} {len(lines):>6} {len(funcs):>6} "
          f"{sum(lengths)/len(lengths):>9.1f} {max(lengths):>5} "
          f"{100*comment/max(code_lines,1):>6.1f}% {depth:>10}")

print("\n=== Самые длинные функции ===")
rows = []
for rel in FILES:
    if rel.endswith(".js"):
        continue
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            rows.append((n.end_lineno - n.lineno + 1, rel, n.name, n.lineno))
rows.sort(reverse=True)
for length, rel, name, line in rows[:8]:
    print(f"  {length:>4} строк  {rel}:{line}  {name}()")

print("\n=== Длина имён (средняя) ===")
for rel in ["src/backend/app.py", "src/backend/db.py", "src/backend/auth.py"]:
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    names = [n.id for n in ast.walk(tree) if isinstance(n, ast.Name)]
    names += [n.arg for n in ast.walk(tree) if isinstance(n, ast.arg)]
    if names:
        print(f"  {rel:<32} {sum(len(x) for x in names)/len(names):.1f} симв.")
    short = sorted({x for x in names if len(x) <= 2})
    print(f"    короткие имена (<=2): {short}")

print("\n=== Глубина вложенности по функциям (макс) ===")
for rel in ["src/backend/app.py", "src/backend/db.py"]:
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    worst = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            worst.append((max_depth(n), n.name))
    worst.sort(reverse=True)
    print(f"  {rel}: " + ", ".join(f"{nm}={d}" for d, nm in worst[:4]))