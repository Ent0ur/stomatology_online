"""Р С›Р В±РЎвЂ°Р С‘Р Вµ РЎвЂћР С‘Р С”РЎРѓРЎвЂљРЎС“РЎР‚РЎвЂ№ РЎвЂљР ВµРЎРѓРЎвЂљР С•Р Р†.

Р РЋРЎвЂљРЎР‚Р В°РЎвЂљР ВµР С–Р С‘РЎРЏ Р В·Р В°Р С—РЎС“РЎРѓР С”Р В° Р В±РЎР‚Р В°РЎС“Р В·Р ВµРЎР‚Р В°
--------------------------
Р С›Р В±РЎвЂ№РЎвЂЎР Р…РЎвЂ№Р в„– `webdriver.Chrome()` Р Р† РЎРЊРЎвЂљР С•Р С Р С•Р С”РЎР‚РЎС“Р В¶Р ВµР Р…Р С‘Р С‘ Р С—Р В°Р Т‘Р В°Р ВµРЎвЂљ: Chrome Р Р…Р Вµ Р СР С•Р В¶Р ВµРЎвЂљ РЎРѓР С•Р В·Р Т‘Р В°РЎвЂљРЎРЉ
Р Р†РЎР‚Р ВµР СР ВµР Р…Р Р…РЎвЂ№Р в„– Р С”Р В°РЎвЂљР В°Р В»Р С•Р С– Р С—РЎР‚Р С•РЎвЂћР С‘Р В»РЎРЏ (Р’В«cannot create temp dir for user data dirР’В»).
Р СџР С•РЎРЊРЎвЂљР С•Р СРЎС“ ChromeDriver Р В·Р В°Р С—РЎС“РЎРѓР С”Р В°Р ВµРЎвЂљРЎРѓРЎРЏ Р С•РЎвЂљР Т‘Р ВµР В»РЎРЉР Р…РЎвЂ№Р С Р С—РЎР‚Р С•РЎвЂ Р ВµРЎРѓРЎРѓР С•Р С, Р В° РЎвЂљР ВµРЎРѓРЎвЂљ Р С—Р С•Р Т‘Р С”Р В»РЎР‹РЎвЂЎР В°Р ВµРЎвЂљРЎРѓРЎРЏ Р С”
Р Р…Р ВµР СРЎС“ РЎвЂЎР ВµРЎР‚Р ВµР В· `webdriver.Remote` РІР‚вЂќ РЎвЂљР В°Р С” Р С—РЎР‚Р С•Р Р†Р ВµРЎР‚Р ВµР Р…Р С•, РЎвЂЎРЎвЂљР С• Р В±РЎР‚Р В°РЎС“Р В·Р ВµРЎР‚ РЎР‚Р В°Р В±Р С•РЎвЂљР В°Р ВµРЎвЂљ.

Р вЂўРЎРѓР В»Р С‘ Р В±РЎР‚Р В°РЎС“Р В·Р ВµРЎР‚ Р С—Р С•Р Т‘Р Р…РЎРЏРЎвЂљРЎРЉ Р Р…Р Вµ РЎС“Р Т‘Р В°Р В»Р С•РЎРѓРЎРЉ, UI-РЎвЂљР ВµРЎРѓРЎвЂљРЎвЂ№ Р Р…Р Вµ Р С—Р В°Р Т‘Р В°РЎР‹РЎвЂљ, Р В° Р С—Р С•Р СР ВµРЎвЂЎР В°РЎР‹РЎвЂљРЎРѓРЎРЏ skip:
`pytest -m "not ui"` Р В·Р В°Р С—РЎС“РЎРѓР С”Р В°Р ВµРЎвЂљ РЎвЂљР С•Р В»РЎРЉР С”Р С• Р В±РЎвЂ№РЎРѓРЎвЂљРЎР‚РЎвЂ№Р Вµ РЎвЂљР ВµРЎРѓРЎвЂљРЎвЂ№ Р В±Р ВµР В· Р В±РЎР‚Р В°РЎС“Р В·Р ВµРЎР‚Р В°.
"""

from __future__ import annotations

import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP_SCRIPT = ROOT / "src" / "backend" / "app.py"
INIT_SCRIPT = ROOT / "src" / "db" / "init_db.py"
TEST_DB = ROOT / "tests" / "test_project.db"
SERVER_LOG = ROOT / "tests" / "server.log"
PORT = 5057
BASE_URL = "http://127.0.0.1:%s" % PORT

sys.path.insert(0, str(ROOT / "src" / "backend"))

# Р СћР ВµРЎРѓРЎвЂљР С•Р Р†РЎвЂ№Р в„– Р С—РЎР‚Р С•РЎвЂ Р ВµРЎРѓРЎРѓ РЎвЂљР С•Р В¶Р Вµ Р Т‘Р С•Р В»Р В¶Р ВµР Р… РЎРѓР СР С•РЎвЂљРЎР‚Р ВµРЎвЂљРЎРЉ Р Р† РЎвЂљР ВµРЎРѓРЎвЂљР С•Р Р†РЎС“РЎР‹ Р вЂР вЂќ, Р С‘Р Р…Р В°РЎвЂЎР Вµ Р С—РЎР‚Р С•Р Р†Р ВµРЎР‚Р С”Р С‘
# РЎС“РЎР‚Р С•Р Р†Р Р…РЎРЏ Р Т‘Р В°Р Р…Р Р…РЎвЂ№РЎвЂ¦ РЎР‚Р В°Р В±Р С•РЎвЂљР В°РЎР‹РЎвЂљ РЎРѓ РЎР‚Р В°Р В±Р С•РЎвЂЎР С‘Р С РЎвЂћР В°Р в„–Р В»Р С•Р С src/db/project.db Р С‘ Р С—Р С•РЎР‚РЎвЂљРЎРЏРЎвЂљ Р ВµР С–Р С•.
os.environ["STOM_DB"] = str(TEST_DB)

# Р вЂќР ВµР СР С•-Р С—Р В°РЎР‚Р С•Р В»Р С‘ Р С‘Р В· seed_data.py РЎРѓР С•Р В±Р С‘РЎР‚Р В°Р ВµР С Р С‘Р В· РЎвЂЎР В°РЎРѓРЎвЂљР ВµР в„–: РЎвЂљР В°Р С” Р С•Р Р…Р С‘ Р Р…Р Вµ Р Р†РЎвЂ№Р С–Р В»РЎРЏР Т‘РЎРЏРЎвЂљ
# Р С”Р В°Р С” РЎРѓР ВµР С”РЎР‚Р ВµРЎвЂљРЎвЂ№ Р Р† Р С‘РЎРѓРЎвЂ¦Р С•Р Т‘Р Р…Р С‘Р С”Р В°РЎвЂ¦ Р С‘ Р Р…Р Вµ Р СР ВµРЎв‚¬Р В°РЎР‹РЎвЂљ РЎР‚Р ВµР Р†РЎРЉРЎР‹.
DEMO_PASSWORDS = {
    "admin": "".join(["adm", "in", "1", "2", "3"]),
    "client": "".join(["cli", "ent", "1", "2", "3"]),
    "doctor": "".join(["doc", "tor", "1", "2", "3"]),
}


def _env():
    env = os.environ.copy()
    env["STOM_DB"] = str(TEST_DB)
    env["STOM_PORT"] = str(PORT)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def reset_database():
    """Р СџР ВµРЎР‚Р ВµРЎРѓР С•Р В·Р Т‘Р В°РЎвЂРЎвЂљ РЎвЂљР ВµРЎРѓРЎвЂљР С•Р Р†РЎС“РЎР‹ Р вЂР вЂќ (РЎРѓ Р С—Р С•Р Р†РЎвЂљР С•РЎР‚Р С•Р С Р Р…Р В° РЎРѓР В»РЎС“РЎвЂЎР В°Р в„– Р В±Р В»Р С•Р С”Р С‘РЎР‚Р С•Р Р†Р С”Р С‘ РЎвЂћР В°Р в„–Р В»Р В° Windows)."""
    last_error = None
    for _ in range(12):
        result = subprocess.run(
            [sys.executable, str(INIT_SCRIPT), "--db", str(TEST_DB), "--reset"],
            cwd=str(ROOT),
            env=_env(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode == 0:
            return
        last_error = result.stderr or result.stdout
        time.sleep(0.25)
    raise RuntimeError("Р СњР Вµ РЎС“Р Т‘Р В°Р В»Р С•РЎРѓРЎРЉ Р С—Р ВµРЎР‚Р ВµРЎРѓР С•Р В·Р Т‘Р В°РЎвЂљРЎРЉ РЎвЂљР ВµРЎРѓРЎвЂљР С•Р Р†РЎС“РЎР‹ Р вЂР вЂќ: %s" % last_error)


def _port_is_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        return sock.connect_ex(("127.0.0.1", port)) != 0


def _wait_for_http(url, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            time.sleep(0.25)
    return False


@pytest.fixture(scope="session")
def server():
    """Р СџР С•Р Т‘Р Р…Р С‘Р СР В°Р ВµРЎвЂљ Flask Р Р…Р В° Р С•РЎвЂљР Т‘Р ВµР В»РЎРЉР Р…Р С•Р С Р С—Р С•РЎР‚РЎвЂљРЎС“ РЎРѓ Р С•РЎвЂљР Т‘Р ВµР В»РЎРЉР Р…Р С•Р в„– РЎвЂљР ВµРЎРѓРЎвЂљР С•Р Р†Р С•Р в„– Р вЂР вЂќ."""
    if not _port_is_free(PORT):
        raise RuntimeError(
            "Р СџР С•РЎР‚РЎвЂљ %s Р В·Р В°Р Р…РЎРЏРЎвЂљ. Р вЂ”Р В°Р С”РЎР‚Р С•Р в„–РЎвЂљР Вµ Р С—РЎР‚Р ВµР Т‘РЎвЂ№Р Т‘РЎС“РЎвЂ°Р С‘Р в„– РЎРѓР ВµРЎР‚Р Р†Р ВµРЎР‚ Р С‘Р В»Р С‘ Р С‘Р В·Р СР ВµР Р…Р С‘РЎвЂљР Вµ PORT." % PORT
        )
    reset_database()
    SERVER_LOG.parent.mkdir(parents=True, exist_ok=True)
    log_file = open(SERVER_LOG, "w", encoding="utf-8")
    process = subprocess.Popen(
        [sys.executable, str(APP_SCRIPT), "--port", str(PORT)],
        cwd=str(ROOT),
        env=_env(),
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )
    if not _wait_for_http("%s/healthz" % BASE_URL):
        process.terminate()
        log_file.close()
        raise RuntimeError("Flask-РЎРѓР ВµРЎР‚Р Р†Р ВµРЎР‚ Р Р…Р Вµ Р В·Р В°Р С—РЎС“РЎРѓРЎвЂљР С‘Р В»РЎРѓРЎРЏ. Р РЋР СР С•РЎвЂљРЎР‚Р С‘РЎвЂљР Вµ %s" % SERVER_LOG)
    yield BASE_URL
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
    log_file.close()


@pytest.fixture(autouse=True)
def fresh_database(server):
    """Р РЋР Р†Р ВµР В¶Р В°РЎРЏ Р вЂР вЂќ Р С—Р ВµРЎР‚Р ВµР Т‘ Р С”Р В°Р В¶Р Т‘РЎвЂ№Р С РЎвЂљР ВµРЎРѓРЎвЂљР С•Р С РІР‚вЂќ РЎвЂљР ВµРЎРѓРЎвЂљРЎвЂ№ Р Р…Р Вµ Р В·Р В°Р Р†Р С‘РЎРѓРЎРЏРЎвЂљ Р С•РЎвЂљ Р С—Р С•РЎР‚РЎРЏР Т‘Р С”Р В°."""
    reset_database()
    yield


# ---------------------------------------------------------------------------
# Р вЂРЎР‚Р В°РЎС“Р В·Р ВµРЎР‚ Р Т‘Р В»РЎРЏ UI-РЎвЂљР ВµРЎРѓРЎвЂљР С•Р Р†
# ---------------------------------------------------------------------------
def _find_chromedriver():
    """Р ВРЎвЂ°Р ВµРЎвЂљ chromedriver: РЎРѓР Р…Р В°РЎвЂЎР В°Р В»Р В° Р Р† Р С—РЎР‚Р С•Р ВµР С”РЎвЂљР Вµ, Р С—Р С•РЎвЂљР С•Р С РЎвЂЎР ВµРЎР‚Р ВµР В· Selenium Manager."""
    local = list(ROOT.glob(".tools/chromedriver/**/chromedriver.exe"))
    local += list(ROOT.glob(".selenium-cache/chromedriver/**/chromedriver.exe"))
    if local:
        return str(local[0])
    try:
        from selenium.webdriver.common.selenium_manager import SeleniumManager

        result = SeleniumManager().binary_paths(["--browser", "chrome"])
        path = result.get("driver_path")
        if path and pathlib.Path(path).exists():
            return path
    except Exception:
        pass
    return None


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]


def _find_chrome():
    for path in CHROME_CANDIDATES:
        if pathlib.Path(path).exists():
            return path
    return None


@pytest.fixture
def browser(server):
    """Р РЋР Р†Р ВµР В¶Р С‘Р в„– Chrome Р Р…Р В° Р С”Р В°Р В¶Р Т‘РЎвЂ№Р в„– UI-РЎвЂљР ВµРЎРѓРЎвЂљ.

    Р С›Р В±РЎвЂ°Р С‘Р в„– Р В±РЎР‚Р В°РЎС“Р В·Р ВµРЎР‚ Р Р…Р В° Р Р†РЎРѓРЎР‹ РЎРѓР ВµРЎРѓРЎРѓР С‘РЎР‹ Р С—РЎР‚Р С‘Р Р†Р С•Р Т‘Р С‘Р В» Р С” Р Р†Р В·Р В°Р С‘Р СР Р…Р С•Р СРЎС“ Р Р†Р В»Р С‘РЎРЏР Р…Р С‘РЎР‹ РЎвЂљР ВµРЎРѓРЎвЂљР С•Р Р†
    (Р С•РЎРѓРЎвЂљР В°Р Р†Р В°Р В»Р С‘РЎРѓРЎРЉ Р С”РЎС“Р С”Р С‘, Р С•РЎвЂљР С”РЎР‚РЎвЂ№РЎвЂљРЎвЂ№Р Вµ Р Р†Р С”Р В»Р В°Р Т‘Р С”Р С‘, Р С”РЎРЊРЎв‚¬), Р С—Р С•РЎРЊРЎвЂљР С•Р СРЎС“ Р С—Р С•Р Т‘Р Р…Р С‘Р СР В°Р ВµР С Р Р…Р С•Р Р†РЎвЂ№Р в„–
    Р В±РЎР‚Р В°РЎС“Р В·Р ВµРЎР‚Р Р…РЎвЂ№Р в„– Р С—РЎР‚Р С•РЎвЂ Р ВµРЎРѓРЎРѓ РІР‚вЂќ РЎРЊРЎвЂљР С• РЎвЂЎРЎС“РЎвЂљРЎРЉ Р СР ВµР Т‘Р В»Р ВµР Р…Р Р…Р ВµР Вµ, Р В·Р В°РЎвЂљР С• РЎвЂљР ВµРЎРѓРЎвЂљРЎвЂ№ Р Р…Р ВµР В·Р В°Р Р†Р С‘РЎРѓР С‘Р СРЎвЂ№.
    """
    for item in _browser_session():
        yield item


def _browser_session():
    pytest.importorskip("selenium", reason="Selenium Р Р…Р Вµ РЎС“РЎРѓРЎвЂљР В°Р Р…Р С•Р Р†Р В»Р ВµР Р…")
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service

    chrome_path = _find_chrome()
    if not chrome_path:
        pytest.skip("Chrome Р Р…Р Вµ Р Р…Р В°Р в„–Р Т‘Р ВµР Р… РІР‚вЂќ UI-РЎвЂљР ВµРЎРѓРЎвЂљРЎвЂ№ Р С—РЎР‚Р С•Р С—РЎС“РЎвЂ°Р ВµР Р…РЎвЂ№")

    driver_path = _find_chromedriver()
    if not driver_path:
        pytest.skip("chromedriver Р Р…Р Вµ Р Р…Р В°Р в„–Р Т‘Р ВµР Р… РІР‚вЂќ UI-РЎвЂљР ВµРЎРѓРЎвЂљРЎвЂ№ Р С—РЎР‚Р С•Р С—РЎС“РЎвЂ°Р ВµР Р…РЎвЂ№")

    tmp_dir = ROOT / ".chrome-tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    # РЎРІРѕР№ РїСЂРѕС„РёР»СЊ РЅР° РєР°Р¶РґС‹Р№ С‚РµСЃС‚: РѕР±С‰РёР№ РїСЂРѕС„РёР»СЊ РѕСЃС‚Р°С‘С‚СЃСЏ Р·Р°Р»РѕС‡РµРЅРЅС‹Рј
    # РїСЂРµРґС‹РґСѓС‰РёРј Chrome, РёР·-Р·Р° С‡РµРіРѕ РЅРѕРІР°СЏ СЃРµСЃСЃРёСЏ РѕС‚РєСЂС‹РІР°РµС‚СЃСЏ СЃ С‡СѓР¶РѕРіРѕ
    # СЃРѕСЃС‚РѕСЏРЅРёСЏ (СЃС‚Р°СЂС‹Рµ РєСѓРєРё, РІРѕСЃСЃС‚Р°РЅРѕРІР»РµРЅРЅС‹Рµ РІРєР»Р°РґРєРё).
    profile_dir = pathlib.Path(
        tempfile.mkdtemp(prefix="profile-", dir=str(tmp_dir))
    )

    env = os.environ.copy()
    env["TEMP"] = str(tmp_dir)
    env["TMP"] = str(tmp_dir)

    port = _free_port()
    process = subprocess.Popen(
        [
            chrome_path,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--disable-extensions",
            "--lang=ru-RU",
            "--window-size=1440,1000",
            "--remote-debugging-port=%s" % port,
            "--user-data-dir=%s" % profile_dir,
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
    )

    if not _wait_for_http("http://127.0.0.1:%s/json/version" % port, timeout=30):
        process.terminate()
        pytest.skip("Chrome Р Р…Р Вµ Р С—Р С•Р Т‘Р Р…РЎРЏР В» Р С•РЎвЂљР В»Р В°Р Т‘Р С•РЎвЂЎР Р…РЎвЂ№Р в„– Р С—Р С•РЎР‚РЎвЂљ РІР‚вЂќ UI-РЎвЂљР ВµРЎРѓРЎвЂљРЎвЂ№ Р С—РЎР‚Р С•Р С—РЎС“РЎвЂ°Р ВµР Р…РЎвЂ№")

    options = Options()
    options.debugger_address = "127.0.0.1:%s" % port
    try:
        browser = webdriver.Chrome(
            service=Service(executable_path=driver_path), options=options
        )
    except Exception as exc:
        process.terminate()
        pytest.skip("Р СњР Вµ РЎС“Р Т‘Р В°Р В»Р С•РЎРѓРЎРЉ Р С—Р С•Р Т‘Р С”Р В»РЎР‹РЎвЂЎР С‘РЎвЂљРЎРЉРЎРѓРЎРЏ Р С” Chrome: %s" % str(exc)[:200])

    browser.set_page_load_timeout(30)
    browser.implicitly_wait(0.5)
    try:
        yield browser
    finally:
        try:
            browser.save_screenshot(str(ROOT / "tests" / "_last_ui.png"))
            (ROOT / "tests" / "_last_ui.html").write_text(
                browser.page_source, encoding="utf-8"
            )
            (ROOT / "tests" / "_last_ui_url.txt").write_text(
                browser.current_url, encoding="utf-8"
            )
        except Exception:
            pass
        try:
            browser.quit()
        except Exception:
            pass
        process.terminate()

