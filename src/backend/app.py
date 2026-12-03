"""Flask-приложение «Стоматология онлайн».

Запуск:
    python src/backend/app.py
    python src/backend/app.py --port 5001

Маршруты соответствуют карте экранов из ЛР 18 и сценариям ЛР 7–8.
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from flask import (
    Flask,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parents[1]
sys.path.insert(0, str(BACKEND_DIR))

import auth  # noqa: E402
import db  # noqa: E402
import schedule_service  # noqa: E402
import sms_service  # noqa: E402

FRONTEND_DIR = ROOT_DIR / "src" / "frontend"
LOG_PATH = ROOT_DIR / "app.log"

PHONE_RE = re.compile(r"^\+?[\d\s\-()]{10,20}$")
WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
MONTHS = [
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
]
MONTHS_SHORT = ["янв", "фев", "мар", "апр", "май", "июн",
                "июл", "авг", "сен", "окт", "ноя", "дек"]

logger = logging.getLogger("stomatology")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    file_handler = logging.FileHandler(LOG_PATH, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

db.ensure_database()

app = Flask(
    __name__,
    template_folder=str(FRONTEND_DIR / "templates"),
    static_folder=str(FRONTEND_DIR / "static"),
)
app.secret_key = os.environ.get("STOM_SECRET_KEY", "stomatology-online-dev-secret-key")
app.config["JSON_AS_ASCII"] = False


# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------
def parse_iso_date(value, fallback=None):
    if value:
        try:
            return datetime.strptime(value, "%Y-%m-%d").date().isoformat()
        except (TypeError, ValueError):
            pass
    return (fallback or date.today()).isoformat()


def validate_booking(fio, phone, service_id, slot):
    """Серверная валидация формы записи (required в HTML обойти недостаточно)."""
    errors = []
    if not fio or len(fio.strip()) < 2:
        errors.append("Укажите ФИО — минимум 2 символа.")
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if not phone or not PHONE_RE.match(phone.strip()) or not (10 <= len(digits) <= 15):
        errors.append("Укажите телефон в формате +7 900 111-22-33.")
    if not service_id or not db.get_service(service_id):
        errors.append("Выберите услугу из справочника.")
    if not slot:
        errors.append("Слот не найден. Выберите время в расписании.")
    elif slot["status"] != "free":
        errors.append("Это время уже занято. Выберите другой слот.")
    else:
        try:
            if db.slot_datetime(slot["date"], slot["time"]) <= datetime.now():
                errors.append("Выбранное время уже прошло. Выберите другой слот.")
        except (TypeError, ValueError):
            errors.append("Некорректное время слота.")
    return errors


def role_home(role):
    return {
        "admin": url_for("admin_dashboard"),
        "doctor": url_for("doctor_dashboard"),
        "client": url_for("my_appointments"),
    }.get(role, url_for("index"))


def date_options(count=7, start=None):
    start = start or date.today()
    options = []
    for offset in range(count):
        day = start + timedelta(days=offset)
        options.append(
            {
                "iso": day.isoformat(),
                "day": day.day,
                "weekday": WEEKDAYS[day.weekday()],
                "month": MONTHS_SHORT[day.month - 1],
                "is_today": day == date.today(),
            }
        )
    return options


# ---------------------------------------------------------------------------
# Jinja-фильтры и глобальные переменные
# ---------------------------------------------------------------------------
@app.template_filter("ru_date")
def ru_date(value):
    if not value:
        return ""
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return str(value)


@app.template_filter("weekday_ru")
def weekday_ru(value):
    try:
        return WEEKDAYS[datetime.strptime(str(value), "%Y-%m-%d").weekday()]
    except (ValueError, TypeError):
        return ""


@app.template_filter("month_ru")
def month_ru(value):
    try:
        return MONTHS[datetime.strptime(str(value), "%Y-%m-%d").month - 1]
    except (ValueError, TypeError):
        return ""


@app.template_filter("appointment_status")
def appointment_status(value):
    return {
        "active": "Подтверждена",
        "cancelled": "Отменена",
        "completed": "Завершена",
    }.get(value, value)


@app.template_filter("plural_ru")
def plural_ru(count, forms):
    """Русское склонение: plural_ru(3, "запись,записи,записей").

    Формы: 1 → «запись», 2–4 → «записи», 0 и 5–20 → «записей».
    """
    one, few, many = [part.strip() for part in forms.split(",")]
    number = abs(int(count)) % 100
    if 11 <= number <= 19:
        return many
    number %= 10
    if number == 1:
        return one
    if 2 <= number <= 4:
        return few
    return many


@app.template_filter("status_class")
def status_class(value):
    return {
        "active": "success",
        "cancelled": "muted",
        "completed": "info",
        "free": "success",
        "booked": "muted",
    }.get(value, "info")


@app.context_processor
def inject_globals():
    return {
        "current_user": auth.session_user(),
        "role_labels": auth.ROLE_LABELS,
        "today_iso": date.today().isoformat(),
        "current_year": date.today().year,
        "cancel_hours": db.CANCEL_HOURS,
        "now": datetime.now(),
    }


# ---------------------------------------------------------------------------
# Публичные страницы
# ---------------------------------------------------------------------------
@app.get("/")
def index():
    doctors = db.list_doctors()
    services = db.list_services()
    next_slots = db.get_free_slots(limit=6)
    stats = db.get_stats()
    return render_template(
        "index.html",
        doctors=doctors,
        services=services,
        next_slots=next_slots,
        stats=stats,
    )


@app.get("/schedule")
def schedule():
    doctors = db.list_doctors()
    selected_doctor = request.args.get("doctor_id", type=int)
    selected_date = request.args.get("date")
    selected_date = parse_iso_date(selected_date, None) if selected_date else db.first_date_with_free_slots()

    slots = db.get_slots_for_date(selected_date, selected_doctor)
    groups = []
    for doctor in doctors:
        if selected_doctor and doctor["id"] != selected_doctor:
            continue
        doctor_slots = [slot for slot in slots if slot["doctor_id"] == doctor["id"]]
        if doctor_slots:
            groups.append({"doctor": doctor, "slots": doctor_slots})

    return render_template(
        "schedule.html",
        doctors=doctors,
        groups=groups,
        selected_doctor=selected_doctor,
        selected_date=selected_date,
        date_options=date_options(8),
        free_count=sum(1 for slot in slots if slot["status"] == "free"),
        total_count=len(slots),
    )


@app.route("/book", methods=["GET", "POST"])
def book():
    slot_id = request.values.get("slot_id", type=int)
    service_id = request.values.get("service_id", type=int)
    slot = db.get_slot(slot_id) if slot_id else None
    services = db.list_services()
    free_slots = [] if slot else db.get_free_slots(limit=250)

    # Если слот уже занят или прошёл — не показываем форму записи.
    if request.method == "GET" and slot:
        if slot["status"] != "free":
            flash("Это время уже занято. Выберите другой слот.", "error")
            return redirect(url_for("schedule", date=slot["date"]))
        if not db.is_future_slot(slot):
            flash("Выбранное время уже прошло. Выберите другой слот.", "error")
            return redirect(url_for("schedule", date=slot["date"]))

    user = auth.session_user()
    prefill = {"fio": "", "phone": ""}
    if user and user["role"] == "client" and user.get("patient_id"):
        patient = db.get_patient(user["patient_id"])
        if patient:
            prefill = {"fio": patient["fio"], "phone": patient["phone"]}

    form_data = {
        "fio": request.form.get("fio", prefill["fio"]),
        "phone": request.form.get("phone", prefill["phone"]),
        "service_id": service_id,
    }

    if request.method == "POST":
        fio = (request.form.get("fio") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        errors = validate_booking(fio, phone, service_id, slot)
        if slot and slot["status"] != "free":
            # Если слот заняли между открытием формы и отправкой — отправляем
            # пользователя обратно в расписание (альтернативный поток ЛР 7–8).
            for error in errors:
                flash(error, "error")
            return redirect(url_for("schedule", date=slot["date"]))

        if errors:
            for error in errors:
                flash(error, "error")
            return render_template(
                "book.html",
                slot=slot,
                free_slots=free_slots,
                services=services,
                form_data={"fio": fio, "phone": phone, "service_id": service_id},
                prefill=prefill,
            )

        # Привязка к аккаунту клиента, если он вошёл (ЛР 19).
        if user and user["role"] == "client" and user.get("patient_id"):
            patient_id = user["patient_id"]
            db.update_patient(patient_id, fio, phone)
            patient = db.get_patient(patient_id)
            if patient and patient["is_deleted"]:
                db.restore_patient(patient_id)
        else:
            patient_id = db.create_or_get_patient(fio, phone)

        appointment_id = db.book_appointment(patient_id, slot_id, service_id)
        if not appointment_id:
            flash("Это время уже занято. Выберите другой слот.", "error")
            return redirect(url_for("schedule", date=slot["date"]))

        appointment = db.get_appointment(appointment_id)
        sms_status = sms_service.send_booking_sms(appointment)
        session["last_appointment_id"] = appointment_id
        logger.info(
            "Новая запись #%s: %s, %s %s, врач %s",
            appointment_id,
            appointment["patient_fio"],
            appointment["date"],
            appointment["time"],
            appointment["doctor_fio"],
        )
        logger.info("Статус SMS для записи #%s: %s", appointment_id, sms_status)
        return redirect(url_for("success", appointment_id=appointment_id))

    return render_template(
        "book.html",
        slot=slot,
        free_slots=free_slots,
        services=services,
        form_data=form_data,
        prefill=prefill,
    )


@app.get("/success")
def success_redirect():
    appointment_id = session.get("last_appointment_id") or request.args.get(
        "appointment_id", type=int
    )
    if not appointment_id:
        flash("Сначала оформите запись на приём.", "info")
        return redirect(url_for("schedule"))
    return redirect(url_for("success", appointment_id=appointment_id))


@app.get("/success/<int:appointment_id>")
def success(appointment_id):
    appointment = db.get_appointment(appointment_id)
    if not appointment:
        abort(404)

    # Карточка записи содержит ФИО и телефон пациента, поэтому показываем её
    # только владельцу записи, администратору и автору последней записи
    # в этой сессии (гость, который только что записался). Иначе — 403.
    user = auth.session_user()
    owner_id = session.get("last_appointment_id")
    allowed = (
        appointment_id == owner_id
        or (user and user["role"] == "admin")
        or (user and user["role"] == "client"
            and user.get("patient_id") == appointment["patient_id"])
    )
    if not allowed:
        if user:
            abort(403)
        flash("Для просмотра этой записи войдите или оформите новую запись.", "info")
        return redirect(url_for("login", next=url_for("success", appointment_id=appointment_id)))

    sms = db.get_sms_for_appointment(appointment_id)
    return render_template(
        "success.html",
        appointment=appointment,
        sms=sms,
    )


# ---------------------------------------------------------------------------
# Авторизация и регистрация
# ---------------------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    next_url = request.values.get("next") or ""
    if auth.session_user() and request.method == "GET":
        return redirect(role_home(session.get("role")))

    if request.method == "POST":
        login_value = (request.form.get("login") or "").strip()
        password = request.form.get("password") or ""
        user = auth.verify_login(login_value, password)
        if not user:
            logger.info("Неудачный вход: %s", login_value)
            flash("Неверный логин или пароль.", "error")
            return render_template("login.html", next_url=next_url, login_value=login_value)

        session.clear()
        session["user_id"] = user["id"]
        session["login"] = user["login"]
        session["role"] = user["role"]
        session["patient_id"] = user["patient_id"]
        session["doctor_id"] = user["doctor_id"]
        flash(f"Вы вошли как {auth.ROLE_LABELS.get(user['role'], user['role'])}.", "success")
        logger.info("Вход пользователя %s (роль %s)", user["login"], user["role"])

        if next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        return redirect(role_home(user["role"]))

    return render_template("login.html", next_url=next_url, login_value="")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        fio = (request.form.get("fio") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        login_value = (request.form.get("login") or "").strip()
        password = request.form.get("password") or ""
        password2 = request.form.get("password2") or ""

        errors = []
        if len(fio) < 2:
            errors.append("Укажите ФИО — минимум 2 символа.")
        digits = "".join(ch for ch in phone if ch.isdigit())
        if not PHONE_RE.match(phone) or not (10 <= len(digits) <= 15):
            errors.append("Укажите телефон в формате +7 900 111-22-33.")
        if len(login_value) < 3:
            errors.append("Логин должен содержать минимум 3 символа.")
        if len(password) < 6:
            errors.append("Пароль должен содержать минимум 6 символов.")
        if password != password2:
            errors.append("Пароли не совпадают.")
        if db.get_user_by_login(login_value):
            errors.append("Такой логин уже занят.")

        if errors:
            for error in errors:
                flash(error, "error")
            return render_template(
                "register.html",
                form_data={"fio": fio, "phone": phone, "login": login_value},
            )

        patient_id = db.create_or_get_patient(fio, phone)
        user_id = db.create_user(
            login_value, auth.hash_password(password), "client", patient_id=patient_id
        )
        if not user_id:
            flash("Не удалось создать аккаунт: логин уже занят.", "error")
            return render_template(
                "register.html",
                form_data={"fio": fio, "phone": phone, "login": login_value},
            )

        session.clear()
        session["user_id"] = user_id
        session["login"] = login_value
        session["role"] = "client"
        session["patient_id"] = patient_id
        session["doctor_id"] = None
        flash("Регистрация завершена. Добро пожаловать!", "success")
        logger.info("Зарегистрирован клиент %s", login_value)
        return redirect(url_for("my_appointments"))

    return render_template("register.html", form_data={})


@app.get("/logout")
def logout():
    session.clear()
    flash("Вы вышли из системы.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Кабинет пациента
# ---------------------------------------------------------------------------
@app.get("/my")
@auth.role_required("client")
def my_appointments():
    user = auth.session_user()
    patient = db.get_patient(user.get("patient_id")) if user.get("patient_id") else None
    items = []
    if patient:
        for row in db.get_appointments_by_patient(patient["id"]):
            item = dict(row)
            item["can_change"] = (
                row["status"] == "active" and db.can_patient_change(row)
            )
            item["is_future"] = db.is_future_slot(row)
            items.append(item)
    upcoming = [i for i in items if i["status"] == "active" and i["is_future"]]
    history = [i for i in items if not (i["status"] == "active" and i["is_future"])]
    return render_template(
        "my_appointments.html",
        patient=patient,
        upcoming=upcoming,
        history=history,
    )


@app.post("/my/cancel/<int:appointment_id>")
@auth.role_required("client")
def cancel_my_appointment(appointment_id):
    user = auth.session_user()
    appointment = db.get_appointment(appointment_id)
    if not appointment or appointment["patient_id"] != user.get("patient_id"):
        abort(403)
    if appointment["status"] != "active":
        flash("Эта запись уже отменена.", "info")
        return redirect(url_for("my_appointments"))
    if not db.can_patient_change(appointment):
        flash(
            f"Отмена онлайн доступна не позднее чем за {db.CANCEL_HOURS} часов "
            "до приёма. Пожалуйста, позвоните администратору клиники.",
            "error",
        )
        return redirect(url_for("my_appointments"))

    if db.cancel_appointment(appointment_id):
        sms_service.send_cancel_sms(appointment)
        logger.info("Пациент отменил запись #%s", appointment_id)
        flash("Запись отменена. Слот снова свободен.", "success")
    else:
        flash("Не удалось отменить запись. Попробуйте позже.", "error")
    return redirect(url_for("my_appointments"))


@app.route("/my/reschedule/<int:appointment_id>", methods=["GET", "POST"])
@auth.role_required("client")
def reschedule_my_appointment(appointment_id):
    user = auth.session_user()
    appointment = db.get_appointment(appointment_id)
    if not appointment or appointment["patient_id"] != user.get("patient_id"):
        abort(403)
    if appointment["status"] != "active":
        flash("Отменённую запись нельзя перенести — оформите новую.", "info")
        return redirect(url_for("my_appointments"))
    if not db.can_patient_change(appointment):
        flash(
            f"Перенос онлайн доступен не позднее чем за {db.CANCEL_HOURS} часов "
            "до приёма. Пожалуйста, позвоните администратору клиники.",
            "error",
        )
        return redirect(url_for("my_appointments"))

    free_slots = [
        slot
        for slot in db.get_free_slots(
            doctor_id=appointment["doctor_id"], date_str=None, limit=300
        )
        if slot["id"] != appointment["slot_id"]
    ]

    if request.method == "POST":
        new_slot_id = request.form.get("new_slot_id", type=int)
        if not new_slot_id:
            flash("Выберите новое время.", "error")
        else:
            ok, message = db.reschedule_appointment(appointment_id, new_slot_id)
            if ok:
                updated = db.get_appointment(appointment_id)
                sms_service.send_move_sms(updated)
                logger.info("Запись #%s перенесена", appointment_id)
                flash("Запись перенесена на новое время.", "success")
                return redirect(url_for("my_appointments"))
            flash(message, "error")
        return redirect(url_for("reschedule_my_appointment", appointment_id=appointment_id))

    return render_template(
        "reschedule.html",
        appointment=appointment,
        free_slots=free_slots,
    )


# ---------------------------------------------------------------------------
# Панель администратора
# ---------------------------------------------------------------------------
@app.get("/admin")
@auth.role_required("admin")
def admin_dashboard():
    today = date.today().isoformat()
    return render_template(
        "admin_dashboard.html",
        stats=db.get_stats(),
        today=today,
        today_appointments=db.get_appointments_by_date(today),
        recent_appointments=db.get_recent_appointments(6),
        recent_sms=db.get_sms_log(5),
    )


@app.get("/admin/schedule")
@auth.role_required("admin")
def admin_schedule():
    doctors = db.list_doctors()
    selected_date = parse_iso_date(request.args.get("date"), None) if request.args.get("date") else date.today().isoformat()
    selected_doctor = request.args.get("doctor_id", type=int)
    slots = db.get_slots_for_date(selected_date, selected_doctor)
    return render_template(
        "admin_schedule.html",
        doctors=doctors,
        slots=slots,
        selected_date=selected_date,
        selected_doctor=selected_doctor,
        today_iso=date.today().isoformat(),
        date_options=date_options(10),
    )


@app.post("/admin/schedule/add")
@auth.role_required("admin")
def admin_add_slot():
    doctor_id = request.form.get("doctor_id", type=int)
    date_str = request.form.get("date") or ""
    time_str = request.form.get("time") or ""
    ok, message = db.add_slot(doctor_id, date_str, time_str)
    flash(message, "success" if ok else "error")
    return redirect(url_for("admin_schedule", date=date_str or date.today().isoformat()))


@app.post("/admin/schedule/<int:slot_id>/delete")
@auth.role_required("admin")
def admin_delete_slot(slot_id):
    ok, message = db.delete_free_slot(slot_id)
    flash(message, "success" if ok else "error")
    return redirect(url_for("admin_schedule", date=request.form.get("date") or date.today().isoformat()))


@app.post("/admin/schedule/upload")
@auth.role_required("admin")
def admin_upload_schedule():
    file = request.files.get("file")
    if not file or not file.filename:
        flash("Выберите CSV-файл для загрузки.", "error")
        return redirect(url_for("admin_schedule"))
    try:
        result = schedule_service.process_schedule_upload(file)
    except Exception:
        logger.exception("Ошибка импорта расписания")
        flash("Не удалось обработать файл. Проверьте формат CSV.", "error")
        return redirect(url_for("admin_schedule"))

    if result["added"]:
        flash(
            f"Слоты загружены: добавлено {result['added']}, "
            f"пропущено {result['skipped']}.",
            "success",
        )
    else:
        flash(
            f"Слоты не добавлены (строк: {result['rows']}, "
            f"пропущено: {result['skipped']}).",
            "error" if result["errors"] else "info",
        )
    for error in result["errors"][:6]:
        flash(error, "error")
    logger.info("Импорт расписания: %s", result)
    return redirect(url_for("admin_schedule", date=date.today().isoformat()))


@app.get("/admin/schedule/sample.csv")
@auth.role_required("admin")
def admin_sample_csv():
    day1 = (date.today() + timedelta(days=7)).isoformat()
    day2 = (date.today() + timedelta(days=8)).isoformat()
    content = (
        "\ufeffdoctor_id,date,time\n"
        f"1,{day1},09:30\n"
        f"2,{day1},10:30\n"
        f"3,{day2},15:30\n"
    )
    return Response(
        content,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=sample_schedule.csv"},
    )


@app.get("/admin/appointments")
@auth.role_required("admin")
def admin_appointments():
    selected_date = request.args.get("date")
    selected_date = (
        parse_iso_date(selected_date, None)
        if selected_date
        else db.first_date_with_appointments()
    )
    return render_template(
        "admin_appointments.html",
        appointments=db.get_appointments_by_date(selected_date),
        selected_date=selected_date,
        today_iso=date.today().isoformat(),
    )


@app.post("/admin/appointments/<int:appointment_id>/cancel")
@auth.role_required("admin")
def admin_cancel_appointment(appointment_id):
    appointment = db.get_appointment(appointment_id)
    if not appointment:
        abort(404)
    if db.cancel_appointment(appointment_id):
        sms_service.send_cancel_sms(appointment)
        logger.info("Администратор отменил запись #%s", appointment_id)
        flash("Запись отменена, слот освобождён.", "success")
    else:
        flash("Запись уже отменена или не найдена.", "info")
    return redirect(
        url_for(
            "admin_appointments",
            date=request.form.get("date") or appointment["date"],
        )
    )


@app.get("/admin/sms")
@auth.role_required("admin")
def admin_sms():
    return render_template("admin_sms.html", messages=db.get_sms_log(100))


# ---------------------------------------------------------------------------
# CRUD пациентов (ЛР 16–17)
# ---------------------------------------------------------------------------
@app.get("/patients")
@auth.role_required("admin")
def patients_page():
    show_archived = request.args.get("archived") == "1"
    all_patients = db.get_patients(include_deleted=True)
    active_patients = [p for p in all_patients if not p["is_deleted"]]
    archived_patients = [p for p in all_patients if p["is_deleted"]]
    return render_template(
        "patients.html",
        patients=archived_patients if show_archived else active_patients,
        active_count=len(active_patients),
        archived_count=len(archived_patients),
        show_archived=show_archived,
    )


def safe_add_patient(fio, phone):
    """Обработка исключений + логирование (ЛР 20)."""
    try:
        db.add_patient(fio, phone)
        return True
    except Exception as exc:
        logger.error("Ошибка добавления пациента: %s", exc)
        return False


@app.post("/add_patient")
@auth.role_required("admin")
def add_patient_route():
    fio = (request.form.get("fio") or "").strip()
    phone = (request.form.get("phone") or "").strip()
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(fio) < 2 or not PHONE_RE.match(phone) or not (10 <= len(digits) <= 15):
        flash("Заполните все поля корректно: ФИО и телефон.", "error")
        return redirect(url_for("patients_page"))
    if safe_add_patient(fio, phone):
        flash(f"Пациент добавлен: {fio}.", "success")
    else:
        flash("Не удалось сохранить. Попробуйте позже.", "error")
    return redirect(url_for("patients_page"))


@app.route("/patients/<int:patient_id>/edit", methods=["GET", "POST"])
@auth.role_required("admin")
def edit_patient(patient_id):
    patient = db.get_patient(patient_id)
    if not patient:
        abort(404)
    if request.method == "POST":
        fio = (request.form.get("fio") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        digits = "".join(ch for ch in phone if ch.isdigit())
        if len(fio) < 2 or not PHONE_RE.match(phone) or not (10 <= len(digits) <= 15):
            flash("Заполните все поля корректно: ФИО и телефон.", "error")
            return render_template("edit_patient.html", patient=patient)
        db.update_patient(patient_id, fio, phone)
        flash("Данные пациента обновлены.", "success")
        return redirect(url_for("patients_page"))
    return render_template("edit_patient.html", patient=patient)


@app.post("/patients/<int:patient_id>/delete")
@auth.role_required("admin")
def delete_patient_route(patient_id):
    patient = db.get_patient(patient_id)
    if not patient:
        abort(404)
    if db.soft_delete_patient(patient_id):
        flash(
            f"Пациент «{patient['fio']}» перемещён в архив. "
            "История приёмов сохранена (мягкое удаление).",
            "success",
        )
        logger.info("Мягкое удаление пациента #%s", patient_id)
    else:
        flash("Не удалось удалить пациента.", "error")
    return redirect(url_for("patients_page"))


@app.post("/delete_patient/<int:patient_id>")
@auth.role_required("admin")
def delete_patient_alias(patient_id):
    return delete_patient_route(patient_id)


@app.post("/patients/<int:patient_id>/restore")
@auth.role_required("admin")
def restore_patient_route(patient_id):
    db.restore_patient(patient_id)
    flash("Пациент восстановлен из архива.", "success")
    return redirect(url_for("patients_page", archived=1))


# ---------------------------------------------------------------------------
# Кабинет врача
# ---------------------------------------------------------------------------
@app.get("/doctor")
@auth.role_required("doctor")
def doctor_dashboard():
    user = auth.session_user()
    doctor = db.get_doctor(user.get("doctor_id"))
    if not doctor:
        doctors = db.list_doctors()
        doctor = doctors[0] if doctors else None
    selected_date = request.args.get("date")
    selected_date = (
        parse_iso_date(selected_date, None) if selected_date else date.today().isoformat()
    )
    appointments = (
        db.get_appointments_for_doctor(doctor["id"], selected_date) if doctor else []
    )
    slots = db.get_slots_for_date(selected_date, doctor["id"]) if doctor else []

    # Быстрый выбор даты: ближайшая неделя от сегодняшнего дня, чтобы не
    # открывать календарь ради «завтра» или «послезавтра». Если врач ушёл
    # дальше недели — выбранный день добавляется в конец полосы.
    quick_dates = date_options(7)
    if selected_date not in {day["iso"] for day in quick_dates}:
        chosen = datetime.strptime(selected_date, "%Y-%m-%d").date()
        quick_dates += date_options(1, start=chosen)
    counts = {}
    if doctor:
        for day in quick_dates:
            counts[day["iso"]] = len(
                db.get_appointments_for_doctor(doctor["id"], day["iso"])
            )

    return render_template(
        "doctor_dashboard.html",
        doctor=doctor,
        appointments=appointments,
        slots=slots,
        selected_date=selected_date,
        today_iso=date.today().isoformat(),
        quick_dates=quick_dates,
        appointment_counts=counts,
    )


# ---------------------------------------------------------------------------
# Служебные маршруты и обработчики ошибок
# ---------------------------------------------------------------------------
@app.get("/healthz")
def healthz():
    return Response("ok", mimetype="text/plain")


@app.errorhandler(403)
def forbidden(_error):
    return render_template("403.html"), 403


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(error):
    logger.exception("Внутренняя ошибка сервера", exc_info=error)
    return render_template("500.html"), 500


def main():
    parser = argparse.ArgumentParser(description="Стоматология онлайн")
    parser.add_argument(
        "--port", type=int, default=int(os.environ.get("STOM_PORT", "5000"))
    )
    parser.add_argument(
        "--lan",
        action="store_true",
        help="разрешить доступ из локальной сети (по умолчанию сайт доступен "
             "только с этого компьютера)",
    )
    args = parser.parse_args()

    # Учебный проект: по умолчанию слушаем только петлевой интерфейс, поэтому
    # сайт открывается лишь на этом компьютере и не виден другим в сети.
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    shown = "127.0.0.1" if not args.lan else host
    print(f"Сайт доступен только локально: http://{shown}:{args.port}")
    if args.lan:
        print("ВНИМАНИЕ: включён доступ из локальной сети (--lan).")
    print("Админ: admin / admin123 | Клиент: client / client123 | Врач: doctor / doctor123")
    app.run(host=host, port=args.port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()