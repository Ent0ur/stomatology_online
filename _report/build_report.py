"""Собирает отчёт: дописывает ЛР 13–33 в существующий документ.

Запуск:
    python _report/build_report.py            # боевой прогон
    python _report/build_report.py --dry-run  # только проверка импортов
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from docx import Document  # noqa: E402

import content_13_20  # noqa: E402
import content_21_27  # noqa: E402
import content_28_30  # noqa: E402
import content_31_33  # noqa: E402
from docx_kit import Report  # noqa: E402

SOURCE = Path(r"C:\Users\Roman\Desktop\Так называемый отчёт — копия.docx")
BACKUP = Path(r"C:\Users\Roman\Desktop\_отчёт_до_дополнения.docx")

MODULES = [content_13_20, content_21_27, content_28_30, content_31_33]


def main() -> int:
    dry = "--dry-run" in sys.argv

    if not dry:
        if not BACKUP.exists():
            shutil.copy2(SOURCE, BACKUP)
            print(f"резервная копия: {BACKUP.name}")

    document = Document(SOURCE)
    report = Report(document)
    for module in MODULES:
        module.build(report)

    if dry:
        print("dry-run: содержание собрано без записи файла")
        return 0

    document.save(SOURCE)
    print(f"сохранено: {SOURCE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())