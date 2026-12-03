"""Метрика Холстеда для выбранных функций проекта (через ast)."""
from __future__ import annotations

import ast
import math
from pathlib import Path

ROOT = Path(r"C:\Users\Roman\Desktop\uchebnaya")

OPERATOR_NODES = {
    ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/",
    ast.FloorDiv: "//", ast.Mod: "%", ast.Pow: "**",
    ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=",
    ast.Gt: ">", ast.GtE: ">=", ast.In: "in", ast.NotIn: "not in",
    ast.Is: "is", ast.IsNot: "is not",
    ast.And: "and", ast.Or: "or", ast.Not: "not",
    ast.USub: "unary-", ast.UAdd: "unary+",
}

KEYWORDS = {
    ast.If: "if", ast.For: "for", ast.While: "while", ast.Return: "return",
    ast.Assign: "=", ast.AugAssign: "aug=", ast.Call: "call()",
    ast.Subscript: "[]", ast.Attribute: ".", ast.Try: "try",
    ast.ExceptHandler: "except", ast.Raise: "raise", ast.ListComp: "comprehension",
    ast.Compare: "compare", ast.BoolOp: "boolop", ast.BinOp: "binop",
    ast.UnaryOp: "unaryop", ast.JoinedStr: "f-string",
}


def halstead(node: ast.AST):
    operators: list[str] = []
    operands: list[str] = []

    for child in ast.walk(node):
        t = type(child)

        if t in OPERATOR_NODES:
            operators.append(OPERATOR_NODES[t])
        elif t in KEYWORDS:
            # Compare/BoolOp/BinOp/UnaryOp — контейнеры, сам оператор внутри;
            # чтобы не задваивать, пропускаем контейнеры, где op-классы учтены.
            if t not in (ast.Compare, ast.BoolOp, ast.BinOp, ast.UnaryOp):
                operators.append(KEYWORDS[t])

        if isinstance(child, ast.Name):
            operands.append("id:" + child.id)
        elif isinstance(child, ast.Constant):
            operands.append("const:" + repr(child.value)[:24])
        elif isinstance(child, ast.Attribute):
            operands.append("attr:" + child.attr)
        elif isinstance(child, ast.arg):
            operands.append("arg:" + child.arg)

    n1 = len(set(operators))
    n2 = len(set(operands))
    N1 = len(operators)
    N2 = len(operands)

    eta = n1 + n2
    N = N1 + N2
    V = N * math.log2(eta) if eta > 1 else 0.0
    D = (n1 / 2) * (N2 / n2) if n2 else 0.0
    E = D * V
    return {
        "n1": n1, "n2": n2, "N1": N1, "N2": N2,
        "eta": eta, "N": N, "V": V, "D": D, "E": E,
    }


TARGETS = [
    ("src/backend/app.py", "validate_booking"),
    ("src/backend/app.py", "login"),
    ("src/backend/app.py", "book"),
]

for rel, fname in TARGETS:
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == fname:
            r = halstead(node)
            loc = node.end_lineno - node.lineno + 1
            print(f"\n=== {rel} :: {fname}() — {loc} строк ===")
            print(f"  n1 (уникальных операторов) = {r['n1']}")
            print(f"  n2 (уникальных операндов)  = {r['n2']}")
            print(f"  N1 (всего операторов)      = {r['N1']}")
            print(f"  N2 (всего операндов)       = {r['N2']}")
            print(f"  η  = n1 + n2               = {r['eta']}")
            print(f"  N  = N1 + N2               = {r['N']}")
            print(f"  V  (объём)                 = {r['V']:.1f}")
            print(f"  D  (сложность)             = {r['D']:.2f}")
            print(f"  E  (усилие)                = {r['E']:.0f}")