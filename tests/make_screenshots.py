"""Визуальная проверка сайта: скриншоты ключевых страниц в реальном Chrome."""

import os
import pathlib
import socket
import subprocess
import tempfile
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
os.environ["STOM_DB"] = str(ROOT / "tests" / "test_project.db")

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By

BASE = "http://127.0.0.1:5057"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
DRIVER = str(ROOT / ".tools" / "chromedriver" / "win64" / "158.0.8127.91" / "chromedriver.exe")
TMP = ROOT / ".chrome-tmp"
TMP.mkdir(exist_ok=True)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


port = free_port()
prof = tempfile.mkdtemp(prefix="shot-", dir=str(TMP))
env = os.environ.copy()
env["TEMP"] = str(TMP)
env["TMP"] = str(TMP)
proc = subprocess.Popen(
    [CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--window-size=1440,1000",
     "--hide-scrollbars", "--remote-debugging-port=%s" % port,
     "--user-data-dir=%s" % prof, "about:blank"],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
)
for _ in range(80):
    try:
        urllib.request.urlopen("http://127.0.0.1:%s/json/version" % port, timeout=1)
        break
    except Exception:
        time.sleep(0.25)

o = Options()
o.debugger_address = "127.0.0.1:%s" % port
d = webdriver.Chrome(service=Service(executable_path=DRIVER), options=o)
d.set_window_size(1440, 1000)

PW = {r: "".join([r[:3], r[3:], "1", "2", "3"]) for r in ("admin", "client", "doctor")}


def shot(name, full=False):
    path = SHOTS / ("%s.png" % name)
    if full:
        height = d.execute_script("return Math.min(document.body.scrollHeight, 4200)")
        d.set_window_size(1440, height)
        time.sleep(0.4)
    d.save_screenshot(str(path))
    if full:
        d.set_window_size(1440, 1000)
    print("  сохранён:", path.name, "%.0f KB" % (path.stat().st_size / 1024))


def login(role):
    # Сначала выходим: со активной сессией /login сразу редиректит в кабинет.
    d.get(BASE + "/logout")
    d.get(BASE + "/login")
    d.find_element(By.ID, "input-login").clear()
    d.find_element(By.ID, "input-login").send_keys(role)
    d.find_element(By.ID, "input-password").clear()
    d.find_element(By.ID, "input-password").send_keys(PW[role])
    d.find_element(By.ID, "btn-login").click()
    time.sleep(1.5)


try:
    d.get(BASE + "/")
    time.sleep(0.8)
    shot("01_home", full=True)

    d.get(BASE + "/schedule")
    time.sleep(0.6)
    shot("02_schedule", full=True)

    d.get(BASE + "/login")
    shot("03_login")

    login("admin")
    d.get(BASE + "/admin")
    time.sleep(0.6)
    shot("04_admin_dashboard", full=True)

    d.get(BASE + "/admin/schedule")
    time.sleep(0.6)
    shot("05_admin_schedule", full=True)

    d.get(BASE + "/patients")
    time.sleep(0.5)
    shot("06_patients", full=True)

    d.get(BASE + "/admin/sms")
    time.sleep(0.4)
    shot("07_sms")

    login("client")
    d.get(BASE + "/my")
    time.sleep(0.6)
    shot("08_my_appointments", full=True)
finally:
    try:
        d.quit()
    except Exception:
        pass
    proc.terminate()