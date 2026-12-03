"""UI-тесты в реальном браузере (Selenium + Chrome, headless).

Проверяют то, что не проверить по HTTP: отрисовку страниц, работу фильтров
и ссылок, доступность кнопок для роли, подсказки и сообщения в интерфейсе.

Если браузер поднять не удалось, тесты помечаются skip (см. conftest.py).
Быстрый прогон без браузера:  pytest -m "not ui"
"""

from __future__ import annotations

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

import db
from conftest import DEMO_PASSWORDS

pytestmark = pytest.mark.ui


def wait(browser, timeout=10):
    return WebDriverWait(browser, timeout)


def login_ui(browser, base_url, role):
    browser.get("%s/login" % base_url)
    browser.find_element(By.ID, "input-login").clear()
    browser.find_element(By.ID, "input-login").send_keys(role)
    browser.find_element(By.ID, "input-password").clear()
    browser.find_element(By.ID, "input-password").send_keys(DEMO_PASSWORDS[role])
    browser.find_element(By.ID, "btn-login").click()
    wait(browser).until(lambda d: "/login" not in d.current_url)


# ---------------------------------------------------------------------------
# Публичные страницы
# ---------------------------------------------------------------------------
def test_home_page_renders(browser, server):
    browser.get(server)
    assert "Стоматология" in browser.title
    assert browser.find_element(By.ID, "btn-book-hero").is_displayed()
    # стили подключились — значит статика отдаётся
    bg = browser.find_element(By.TAG_NAME, "body").value_of_css_property("background-color")
    assert bg


def test_navigate_to_schedule(browser, server):
    browser.get(server)
    browser.find_element(By.ID, "nav-schedule").click()
    wait(browser).until(EC.url_contains("/schedule"))
    assert browser.find_elements(By.CSS_SELECTOR, ".slot-free")


def test_schedule_filter_by_doctor(browser, server):
    browser.get("%s/schedule" % server)
    select = Select(browser.find_element(By.ID, "filter-doctor"))
    select.select_by_index(1)
    browser.find_element(By.ID, "btn-filter").click()
    wait(browser).until(EC.url_contains("doctor_id="))
    sections = browser.find_elements(By.CSS_SELECTOR, ".doctor-schedule")
    assert len(sections) == 1


def test_schedule_date_pills(browser, server):
    browser.get("%s/schedule" % server)
    pills = browser.find_elements(By.CSS_SELECTOR, ".date-pill")
    assert pills
    pills[-1].click()
    wait(browser).until(EC.url_contains("date="))


# ---------------------------------------------------------------------------
# Сценарий записи (ЛР 7–8, 18)
# ---------------------------------------------------------------------------
def test_booking_through_ui(browser, server):
    slot = db.get_free_slots(limit=1)[0]
    browser.get("%s/book?slot_id=%s" % (server, slot["id"]))

    browser.find_element(By.ID, "input-fio").send_keys("Браузер Тест")
    browser.find_element(By.ID, "input-phone").send_keys("+7 907 123-45-67")
    Select(browser.find_element(By.ID, "select-service")).select_by_index(1)
    browser.find_element(By.ID, "btn-confirm-booking").click()

    wait(browser).until(EC.url_contains("/success/"))
    assert "Запись успешно оформлена" in browser.page_source
    assert db.get_slot(slot["id"])["status"] == "booked"


def test_booking_form_shows_validation(browser, server):
    """Короткое ФИО: сервер возвращает форму с сообщением об ошибке.

    В форме стоит minlength, поэтому браузер не даст отправить «А».
    Нам нужен именно серверный отклик — снимаем HTML-валидацию.
    """
    slot = db.get_free_slots(limit=1)[0]
    browser.get("%s/book?slot_id=%s" % (server, slot["id"]))
    browser.execute_script("document.getElementById('booking-form').noValidate = true;")

    browser.find_element(By.ID, "input-fio").send_keys("А")
    browser.find_element(By.ID, "input-phone").send_keys("+7 907 123-45-67")
    Select(browser.find_element(By.ID, "select-service")).select_by_index(1)

    browser.execute_script(
        "document.getElementById('booking-form').submit();"
    )
    wait(browser).until(EC.presence_of_element_located((By.CSS_SELECTOR, ".flash")))
    assert "минимум 2 символа" in browser.page_source


# ---------------------------------------------------------------------------
# Администратор (ЛР 18–19)
# ---------------------------------------------------------------------------
def test_admin_dashboard_after_login(browser, server):
    login_ui(browser, server, "admin")
    wait(browser).until(EC.url_contains("/admin"))
    assert browser.find_element(By.ID, "stat-patients").is_displayed()
    assert browser.find_element(By.ID, "admin-nav-schedule").is_displayed()


def test_admin_add_slot_ui(browser, server):
    login_ui(browser, server, "admin")
    browser.get("%s/admin/schedule" % server)
    Select(browser.find_element(By.ID, "select-doctor")).select_by_index(1)

    date_input = browser.find_element(By.ID, "input-date")
    browser.execute_script(
        "arguments[0].value = arguments[1];", date_input, db.get_free_slots(limit=1)[0]["date"]
    )
    time_input = browser.find_element(By.ID, "input-time")
    browser.execute_script("arguments[0].value = '19:35';", time_input)

    browser.find_element(By.ID, "btn-add-slot").click()
    wait(browser).until(EC.presence_of_element_located((By.CSS_SELECTOR, ".flash")))
    assert "Слот добавлен" in browser.page_source


def test_admin_patients_crud_ui(browser, server):
    login_ui(browser, server, "admin")
    browser.get("%s/patients" % server)

    browser.find_element(By.ID, "input-patient-fio").send_keys("Уи Тест")
    browser.find_element(By.ID, "input-patient-phone").send_keys("+7 908 111-22-33")
    browser.find_element(By.ID, "btn-add-patient").click()
    wait(browser).until(EC.presence_of_element_located((By.CSS_SELECTOR, ".flash")))
    assert "Пациент добавлен" in browser.page_source


def test_admin_403_for_client_ui(browser, server):
    login_ui(browser, server, "client")
    browser.get("%s/admin" % server)
    assert "Доступ запрещён" in browser.page_source


# ---------------------------------------------------------------------------
# Кабинет пациента (ЛР 4, 17)
# ---------------------------------------------------------------------------
def test_client_sees_own_appointments(browser, server):
    login_ui(browser, server, "client")
    browser.get("%s/my" % server)
    cards = browser.find_elements(By.CSS_SELECTOR, ".appointment-card")
    assert cards, "у демо-клиента должна быть предстоящая запись"
    assert browser.find_elements(By.CSS_SELECTOR, ".appointment-date")


def _ensure_client_has_cancellable():
    """Гарантирует клиенту #1 запись, доступную для отмены/переноса.

    Seed даёт одну такую запись, но UI-тест отмены её расходует,
    поэтому при необходимости создаём новую (>= 12 ч до приёма).
    """
    rows = [
        a
        for a in db.get_appointments_by_patient(1)
        if a["status"] == "active" and db.can_patient_change(a)
    ]
    if rows:
        return rows[0]

    slot = db.get_free_slots(doctor_id=1, limit=300)
    far = [s for s in slot if db.can_patient_change(s)]
    assert far, "нет слотов дальше 12 часов"
    appointment_id = db.book_appointment(1, far[-1]["id"], 1)
    assert appointment_id
    return next(
        a
        for a in db.get_appointments_by_patient(1)
        if a["id"] == appointment_id
    )


def test_client_can_open_reschedule(browser, server):
    _ensure_client_has_cancellable()
    login_ui(browser, server, "client")
    browser.get("%s/my" % server)
    buttons = browser.find_elements(By.CSS_SELECTOR, "[id^='btn-reschedule-']")
    assert buttons, "демо-запись должна допускать перенос (>= 12 ч)"
    buttons[0].click()
    wait(browser).until(EC.url_contains("/my/reschedule/"))
    assert browser.find_element(By.ID, "select-new-slot").is_displayed()


def test_client_cancels_appointment_ui(browser, server):
    _ensure_client_has_cancellable()
    login_ui(browser, server, "client")
    browser.get("%s/my" % server)
    buttons = browser.find_elements(By.CSS_SELECTOR, "[id^='btn-cancel-my-']")
    assert buttons
    buttons[0].click()
    wait(browser).until(EC.presence_of_element_located((By.CSS_SELECTOR, ".flash")))
    assert "Запись отменена" in browser.page_source


# ---------------------------------------------------------------------------
# Кабинет врача (ЛР 18)
# ---------------------------------------------------------------------------
def test_doctor_dashboard_ui(browser, server):
    login_ui(browser, server, "doctor")
    wait(browser).until(EC.url_contains("/doctor"))
    assert browser.find_element(By.ID, "doctor-appointments-table").is_displayed()


# ---------------------------------------------------------------------------
# Навигация и мобильное меню
# ---------------------------------------------------------------------------
def test_mobile_nav_toggle(browser, server):
    browser.set_window_size(420, 860)
    browser.get(server)
    toggle = browser.find_element(By.ID, "nav-toggle")
    toggle.click()
    wait(browser).until(
        lambda d: "open" in d.find_element(By.ID, "main-nav").get_attribute("class")
    )
    browser.set_window_size(1440, 1000)


def test_404_ui(browser, server):
    browser.get("%s/no-such-page" % server)
    assert "Страница не найдена" in browser.page_source