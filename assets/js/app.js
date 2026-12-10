
/* =========================================
   RY NEWS - GOLD INTELLIGENCE
   Main Application
========================================= */

"use strict";

/* =========================================
   CONFIGURATION
========================================= */

const RY_CONFIG = {
    timezone: "Asia/Jakarta",
    locale: "id-ID",
    updateInterval: 1000,
    analysisInterval: 30 * 60 * 1000
};

/* =========================================
   DOM ELEMENTS
========================================= */

const elements = {
    currentDate: document.getElementById("current-date"),
    currentTime: document.getElementById("current-time"),
    navigationLinks: document.querySelectorAll(".nav-link")
};

/* =========================================
   DATE & TIME - WIB
========================================= */

function updateClock() {
    const now = new Date();

    if (elements.currentDate) {
        elements.currentDate.textContent =
            new Intl.DateTimeFormat(RY_CONFIG.locale, {
                timeZone: RY_CONFIG.timezone,
                weekday: "long",
                day: "2-digit",
                month: "short",
                year: "numeric"
            }).format(now);
    }

    if (elements.currentTime) {
        const time = new Intl.DateTimeFormat("en-GB", {
            timeZone: RY_CONFIG.timezone,
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
            hour12: false
        }).format(now);

        elements.currentTime.textContent = `${time} WIB`;
    }
}

/* =========================================
   NAVIGATION
========================================= */

function initializeNavigation() {
    const links = elements.navigationLinks;

    if (!links.length) return;

    links.forEach(link => {
        link.addEventListener("click", event => {
            const targetId = link.getAttribute("href");

            if (!targetId || !targetId.startsWith("#")) return;

            const target = document.querySelector(targetId);

            if (!target) return;

            event.preventDefault();

            target.scrollIntoView({
                behavior: "smooth",
                block: "start"
            });

            links.forEach(item => {
                item.classList.remove("active");
            });

            link.classList.add("active");

            history.replaceState(null, "", targetId);
        });
    });
}

/* =========================================
   ACTIVE NAVIGATION ON SCROLL
========================================= */

function initializeScrollNavigation() {
    const sections = document.querySelectorAll(
        "main > section, main[id]"
    );

    if (!sections.length || !("IntersectionObserver" in window)) {
        return;
    }

    const observer = new IntersectionObserver(
        entries => {
            entries.forEach(entry => {
                if (!entry.isIntersecting) return;

                const sectionId = entry.target.id;

                elements.navigationLinks.forEach(link => {
                    const isActive =
                        link.getAttribute("href") === `#${sectionId}`;

                    link.classList.toggle("active", isActive);
                });
            });
        },
        {
            root: null,
            threshold: 0,
            rootMargin: "-20% 0px -65% 0px"
        }
    );

    sections.forEach(section => {
        if (section.id) {
            observer.observe(section);
        }
    });
}

/* =========================================
   MODULE STATUS
========================================= */

function checkModuleStatus() {
    const modules = {
        dashboard: typeof RYDashboard !== "undefined",
        newsEngine: typeof RYNewsEngine !== "undefined",
        history: typeof RYHistory !== "undefined"
    };

    console.log("[RY NEWS] Module status:", modules);

    const missingModules = Object.entries(modules)
        .filter(([, loaded]) => !loaded)
        .map(([name]) => name);

    if (missingModules.length) {
        console.warn(
            "[RY NEWS] Modules not loaded:",
            missingModules.join(", ")
        );
    }

    return modules;
}

/* =========================================
   PERIODIC MODULE CHECK
========================================= */

function runPeriodicCheck() {
    console.log(
        "[RY NEWS] Periodic system check:",
        new Date().toISOString()
    );

    checkModuleStatus();
}

/* =========================================
   DASHBOARD INITIALIZATION
========================================= */

function initializeDashboard() {
    console.log("=================================");
    console.log("RY NEWS - GOLD INTELLIGENCE");
    console.log("Dashboard initialized");
    console.log("Timezone: WIB (Asia/Jakarta)");
    console.log("=================================");

    updateClock();

    initializeNavigation();

    initializeScrollNavigation();

    checkModuleStatus();

    setInterval(
        updateClock,
        RY_CONFIG.updateInterval
    );

    setInterval(
        runPeriodicCheck,
        RY_CONFIG.analysisInterval
    );
}

/* =========================================
   APPLICATION START
========================================= */

document.addEventListener("DOMContentLoaded", () => {
    initializeDashboard();
});
