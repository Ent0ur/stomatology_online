/* Небольшой прогрессивный скрипт: меню, закрытие уведомлений,
   демо-доступы и имя выбранного CSV-файла. */
(function () {
    "use strict";

    const navToggle = document.getElementById("nav-toggle");
    const mainNav = document.getElementById("main-nav");
    if (navToggle && mainNav) {
        navToggle.addEventListener("click", function () {
            const isOpen = mainNav.classList.toggle("open");
            navToggle.setAttribute("aria-expanded", String(isOpen));
        });
        mainNav.querySelectorAll("a").forEach(function (link) {
            link.addEventListener("click", function () {
                mainNav.classList.remove("open");
                navToggle.setAttribute("aria-expanded", "false");
            });
        });
    }

    document.querySelectorAll(".flash-close").forEach(function (button) {
        button.addEventListener("click", function () {
            const flash = button.closest(".flash");
            if (flash) {
                flash.style.display = "none";
            }
        });
    });

    /* Демо-кнопки: логин берём из data-login, пароль — из подписи
       «login / password». Так пароль не дублируется в атрибутах. */
    document.querySelectorAll(".demo-btn").forEach(function (button) {
        button.addEventListener("click", function () {
            const loginInput = document.getElementById("input-login");
            const passwordInput = document.getElementById("input-password");
            if (!loginInput || !passwordInput) return;
            const caption = button.querySelector("span");
            const parts = (caption ? caption.textContent : "").split("/");
            loginInput.value = button.dataset.login || "";
            passwordInput.value = (parts[1] || "").trim();
            passwordInput.focus();
        });
    });

    const fileInput = document.getElementById("csv-file");
    const fileName = document.getElementById("csv-file-name");
    if (fileInput && fileName) {
        fileInput.addEventListener("change", function () {
            fileName.textContent = fileInput.files && fileInput.files.length
                ? fileInput.files[0].name
                : "";
        });
    }
})();