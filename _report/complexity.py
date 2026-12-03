"""Цикломатическая сложность Маккейба — исправленный счётчик.

M = 1 + число точек принятия решения.
Точки решения: if/elif, for, while, except, тернарный оператор, assert,
with, comprehension и каждая дополнительная связка в and/or.

Важно: ast.And и ast.Or — это УЗЛЫ-ОПЕРАТОРЫ внутри ast.BoolOp, а не
самостоятельные точки решения. Их нельзя считать отдельно, иначе каждая
связка учитывается дважды.
"""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(r"C:\Users\Roman\Desktop\uchebnaya")

DECISION_NODES = (
    ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp,
    ast.ExceptHandler, ast.With, ast.AsyncWith, ast.Assert,
    ast.comprehension,
)


def complexity(node: ast.AST) -> int:
    m = 1
    for child in ast.walk(node):
        if isinstance(child, DECISION_NODES):
            m += 1
        elif isinstance(child, ast.BoolOp):
            # каждая дополнительная связка — новая ветвь
            m += len(child.values) - 1
    return m


def risk(m: int) -> str:
    if m <= 5:
        return "низкий"
    if m <= 10:
        return "средний"
    if m <= 20:
        return "высокий"
    return "критический"


# --- самопроверка на эталоне из методички ---
SAMPLE = """
def calculate_discount(age):
    if age < 18:
        return 0
    elif 18 <= age <= 65:
        return 10
    else:
        return 5
"""
ref = ast.parse(SAMPLE).body[0]
print("Самопроверка: calculate_discount ->", complexity(ref), "(ожидается 3)")
assert complexity(ref) == 3

SAMPLE2 = """
def f(a, b, c):
    if a or b or c:
        return 1
    return 0
"""
ref2 = ast.parse(SAMPLE2).body[0]
print("Самопроверка: if a or b or c    ->", complexity(ref2),
      "(ожидается 4: база + if + две связки or)")
assert complexity(ref2) == 4

FILES = [
    "src/backend/app.py",
    "src/backend/db.py",
    "src/backend/auth.py",
    "src/backend/schedule_service.py",
    "src/backend/sms_service.py",
    "src/backend/seed_data.py",
]

rows = []
for rel in FILES:
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            m = complexity(node)
            loc = (node.end_lineno or node.lineno) - node.lineno + 1
            rows.append((rel, node.name, node.lineno, loc, m, risk(m)))

rows.sort(key=lambda r: (-r[4], -r[3]))
print()
print("%-32s %-34s %5s %5s %4s  %s" % ("Файл", "Функция", "стр", "LOC", "M", "риск"))
print("-" * 100)
for rel, name, line, loc, m, rk in rows[:26]:
    print("%-32s %-34s %5d %5d %4d  %s" % (rel, name, line, loc, m, rk))

gt5 = [r for r in rows if r[4] > 5]
gt10 = [r for r in rows if r[4] > 10]
gt20 = [r for r in rows if r[4] > 20]
avg = sum(r[4] for r in rows) / len(rows)

print()
print("Всего функций      :", len(rows))
print("Средняя M          : %.2f" % avg)
print("Максимальная M     : %d (%s)" % (rows[0][4], rows[0][1]))
print("Функций с M > 5    : %d" % len(gt5))
print("Функций с M > 10   : %d" % len(gt10))
print("Функций с M > 20   : %d" % len(gt20))