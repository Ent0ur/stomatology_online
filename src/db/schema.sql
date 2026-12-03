-- ---------------------------------------------------------------------------
-- Стоматология онлайн — схема базы данных SQLite
-- Соответствует ER-модели из отчёта (ЛР 14), с полями, добавленными в ЛР 17-19:
--   * patients.is_deleted     — мягкое удаление (ЛР 17)
--   * users.patient_id        — связь аккаунта клиента с пациентом (ЛР 19)
--   * users.doctor_id         — связь аккаунта врача с врачом (ЛР 19)
--   * appointments.status     — активно / отменено / завершено
--   * sms_log                 — журнал SMS-уведомлений (ЛР 20)
-- ---------------------------------------------------------------------------
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS patients (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    fio        TEXT NOT NULL,
    phone      TEXT NOT NULL,
    is_deleted INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS doctors (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    fio            TEXT NOT NULL,
    specialization TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS services (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name     TEXT NOT NULL,
    duration INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS slots (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id INTEGER NOT NULL,
    date      TEXT NOT NULL,              -- YYYY-MM-DD
    time      TEXT NOT NULL,              -- HH:MM
    status    TEXT NOT NULL DEFAULT 'free' CHECK (status IN ('free', 'booked')),
    FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE CASCADE,
    UNIQUE (doctor_id, date, time)
);

CREATE TABLE IF NOT EXISTS appointments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id  INTEGER NOT NULL,
    slot_id     INTEGER NOT NULL,
    service_id  INTEGER NOT NULL,
    created_at  TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active', 'cancelled', 'completed')),
    cancelled_at TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE,
    FOREIGN KEY (slot_id)    REFERENCES slots(id),
    FOREIGN KEY (service_id) REFERENCES services(id)
);

-- Один слот может иметь только одну АКТИВНУЮ запись.
-- Частичный индекс позволяет хранить историю отменённых записей.
CREATE UNIQUE INDEX IF NOT EXISTS idx_appointments_active_slot
    ON appointments(slot_id) WHERE status = 'active';

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    login         TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('admin', 'client', 'doctor')),
    patient_id    INTEGER,
    doctor_id     INTEGER,
    created_at    TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE SET NULL,
    FOREIGN KEY (doctor_id)  REFERENCES doctors(id)  ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS sms_log (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id INTEGER,
    phone          TEXT NOT NULL,
    message        TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'sent',
    created_at     TEXT NOT NULL,
    FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_slots_date      ON slots(date, status);
CREATE INDEX IF NOT EXISTS idx_slots_doctor    ON slots(doctor_id, date);
CREATE INDEX IF NOT EXISTS idx_appointments_patient ON appointments(patient_id);
CREATE INDEX IF NOT EXISTS idx_appointments_status  ON appointments(status);