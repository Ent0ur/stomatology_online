"""Проверка, что CSS действительно применился и элементы видны."""

import os
import pathlib
import socket
import subprocess
import tempfile
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
os.environ["STOM_DB"] = str(ROOT / "tests" / "test_project.db")

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

BASE = "http://127.0.0.1:5057"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
DRIVER = str(ROOT / ".tools" / "chromedriver" / "win64" / "158.0.8127.91" / "chromedriver.exe")
TMP = ROOT / ".chrome-tmp"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


port = free_port()
prof = tempfile.mkdtemp(prefix="chk-", dir=str(TMP))
env = os.environ.copy()
env["TEMP"] = str(TMP)
env["TMP"] = str(TMP)
proc = subprocess.Popen(
    [CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--window-size=1440,1000",
     "--remote-debugging-port=%s" % port, "--user-data-dir=%s" % prof, "about:blank"],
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

try:
    d.get(BASE + "/")
    time.sleep(1)

    checks = d.execute_script(
        """
        function info(sel) {
            const el = document.querySelector(sel);
            if (!el) return null;
            const s = getComputedStyle(el);
            const r = el.getBoundingClientRect();
            return {w: Math.round(r.width), h: Math.round(r.height),
                    display: s.display, color: s.color, bg: s.backgroundColor,
                    font: s.fontFamily.split(',')[0], fs: s.fontSize};
        }
        return {
          header: info('header.site-header'),
          h1: info('h1'),
          cta: info('#btn-book-hero'),
          card: info('.service-card'),
          footer: info('footer'),
          bodyFont: getComputedStyle(document.body).fontFamily.split(',')[0],
          cssLoaded: Array.from(document.styleSheets).some(s => (s.href||'').includes('style.css')),
          errors: window.__errors || []
        };
        """
    )
    print("CSS подключён:", checks["cssLoaded"])
    print("шрифт body  :", checks["bodyFont"])
    for key in ("header", "h1", "cta", "card", "footer"):
        v = checks[key]
        if v:
            print(
                "  %-7s %4dx%-4d display=%-6s bg=%-22s fs=%s"
                % (key, v["w"], v["h"], v["display"], v["bg"], v["fs"])
            )
        else:
            print("  %-7s НЕ НАЙДЕН" % key)

    # размеры и отсутствие горизонтального скролла
    overflow = d.execute_script(
        "return {sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth}"
    )
    print("горизонтальный скролл:", "ЕСТЬ" if overflow["sw"] > overflow["cw"] + 2 else "нет",
          "(%s vs %s)" % (overflow["sw"], overflow["cw"]))

    # проверяем мобильную вёрстку
    d.set_window_size(390, 844)
    time.sleep(0.8)
    mob = d.execute_script(
        "return {sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,"
        " navVisible: getComputedStyle(document.getElementById('nav-toggle')).display}"
    )
    print("мобильный 390px: переполнение =",
          "ЕСТЬ" if mob["sw"] > mob["cw"] + 2 else "нет",
          "| кнопка меню:", mob["navVisible"])
finally:
    try:
        d.quit()
    except Exception:
        pass
    proc.terminate()