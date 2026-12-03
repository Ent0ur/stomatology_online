"""Создание / пересоздание базы данных проекта.

Примеры:
    python src/db/init_db.py
    python src/db/init_db.py --reset
    python src/db/init_db.py --db tests/test_project.db --reset
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "src" / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from seed_data import seed_database  # noqa: E402

SCHEMA_PATH = Path(__file__).resolve().with_name("schema.sql")
DEFAULT_DB = ROOT_DIR / "src" / "db" / "project.db"


def build_database(db_path: Path, reset: bool = False) -> None:
    db_path = db_path.resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    if reset:
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(str(db_path) + suffix)
            if candidate.exists():
                candidate.unlink()

    conn = sqlite3.connect(db_path, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        already_seeded = conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0]
        if already_seeded == 0:
            seed_database(conn)
        counts = {
            "patients": conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0],
            "doctors": conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0],
            "services": conn.execute("SELECT COUNT(*) FROM services").fetchone()[0],
            "slots": conn.execute("SELECT COUNT(*) FROM slots").fetchone()[0],
            "appointments": conn.execute(
                "SELECT COUNT(*) FROM appointments"
            ).fetchone()[0],
            "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        }
    finally:
        conn.close()

    print(f"БД готова: {db_path}")
    print(
        "  пациентов: {patients}, врачей: {doctors}, услуг: {services}, "
        "слотов: {slots}, записей: {appointments}, пользователей: {users}".format(
            **counts
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Инициализация БД «Стоматология онлайн»")
    parser.add_argument(
        "--db",
        default=os.environ.get("STOM_DB", str(DEFAULT_DB)),
        help="путь к файлу SQLite",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="удалить существующую БД и создать заново",
    )
    args = parser.parse_args()
    build_database(Path(args.db), reset=args.reset)


if __name__ == "__main__":
    main()