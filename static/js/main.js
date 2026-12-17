document.addEventListener("DOMContentLoaded", () => {
    // 1. Mobile navbar toggle
    const navToggle = document.getElementById("navToggle");
    const navLinks = document.getElementById("navLinks");
    if (navToggle && navLinks) {
        navToggle.addEventListener("click", () => {
            navLinks.classList.toggle("open");
        });
    }

    // 2. Dismissible flash alerts
    document.querySelectorAll(".alert-close").forEach((btn) => {
        btn.addEventListener("click", () => {
            btn.closest(".alert").remove();
        });
    });

    // 3. Dashboard Tab Switching (persists active tab in sessionStorage per page)
    const tabButtons = document.querySelectorAll(".tab-btn[data-tab]");
    const tabPanels = document.querySelectorAll(".tab-panel[data-tab-panel]");
    const pageKey = "tb_active_tab_" + window.location.pathname;

    function activateTab(tabName) {
        tabButtons.forEach((btn) => {
            btn.classList.toggle("active", btn.dataset.tab === tabName);
        });
        tabPanels.forEach((panel) => {
            panel.classList.toggle("active", panel.dataset.tabPanel === tabName);
        });
        try {
            sessionStorage.setItem(pageKey, tabName);
        } catch (e) {
            // Ignore storage errors
        }
    }

    if (tabButtons.length > 0) {
        tabButtons.forEach((btn) => {
            btn.addEventListener("click", () => activateTab(btn.dataset.tab));
        });

        let initialTab = tabButtons[0].dataset.tab;
        try {
            const saved = sessionStorage.getItem(pageKey);
            if (saved && document.querySelector(`.tab-btn[data-tab="${saved}"]`)) {
                initialTab = saved;
            }
        } catch (e) {
            // Ignore
        }
        activateTab(initialTab);
    }

    // 4. Demo credential autofill buttons on Login page
    document.querySelectorAll("[data-demo-email]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const emailInput = document.getElementById("email");
            const passInput = document.getElementById("password");
            if (emailInput && passInput) {
                emailInput.value = btn.dataset.demoEmail;
                passInput.value = btn.dataset.demoPassword;
            }
        });
    });

    // 5. Registration password match validation
    const regForm = document.getElementById("registerForm");
    if (regForm) {
        regForm.addEventListener("submit", (e) => {
            const pw = document.getElementById("password").value;
            const cpw = document.getElementById("confirm_password").value;
            if (pw !== cpw) {
                e.preventDefault();
                alert("Passwords do not match. Please re-enter.");
            }
        });
    }
});
