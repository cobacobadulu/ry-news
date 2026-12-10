
/* =========================================
   RY NEWS - GOLD INTELLIGENCE
   Main Application
========================================= */

"use strict";

const RY_CONFIG = {
    timezone: "Asia/Jakarta",
    locale: "id-ID",
    updateInterval: 1000,
    dataRefreshInterval: 15000,
    analysisURL: "data/analysis-state.json",
    calendarURL: "data/news-calendar.json"
};

const elements = {
    currentDate: document.getElementById("current-date"),
    currentTime: document.getElementById("current-time"),
    navigationLinks: document.querySelectorAll(".nav-link")
};

/* =========================================
   CLOCK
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
                    link.classList.toggle(
                        "active",
                        link.getAttribute("href") === `#${sectionId}`
                    );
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
        if (section.id) observer.observe(section);
    });
}

/* =========================================
   JSON FETCH
========================================= */

async function fetchJSON(url) {
    const response = await fetch(
        `${url}?_=${Date.now()}`,
        { cache: "no-store" }
    );

    if (!response.ok) {
        throw new Error(`${url}: HTTP ${response.status}`);
    }

    return response.json();
}

/* =========================================
   WAITING SIGNAL
========================================= */

function displayWaitingSignal(calendar) {
    const events = Array.isArray(calendar?.events)
        ? calendar.events
        : [];

    const now = Date.now();

    const nextEvent = events
        .filter(event => {
            const timestamp = Date.parse(event.event_timestamp);
            return Number.isFinite(timestamp) && timestamp > now;
        })
        .sort((a, b) =>
            Date.parse(a.event_timestamp) -
            Date.parse(b.event_timestamp)
        )[0];

    RYDashboard.updateSignal({
        direction: "WAIT",
        timestamp: null,
        event: nextEvent?.event || "No upcoming event",
        mode: "WAITING",
        status: "Waiting for PRE-NEWS prediction",
        reason: nextEvent
            ? `Menunggu prediksi ${nextEvent.event} sebelum rilis berita.`
            : "Menunggu jadwal berita ekonomi berikutnya."
    });
}

/* =========================================
   DISPLAY LOCKED PRE-NEWS PREDICTION
========================================= */

function displayAnalysis(analysis, calendar) {
    if (
        !analysis ||
        analysis.prediction_locked !== true ||
        String(analysis.mode || "").toUpperCase() !== "PRE_NEWS"
    ) {
        displayWaitingSignal(calendar);
        return;
    }

    const direction = String(
        analysis.direction || analysis.signal || ""
    ).toUpperCase();

    if (!["BUY", "SELL", "WAIT"].includes(direction)) {
        displayWaitingSignal(calendar);
        return;
    }

    const eventTimestamp = Date.parse(
        analysis.eventTimestamp || analysis.event_timestamp
    );

    const predictionTimestamp = Date.parse(
        analysis.prediction_time || analysis.timestamp
    );

    if (
        !Number.isFinite(eventTimestamp) ||
        !Number.isFinite(predictionTimestamp)
    ) {
        displayWaitingSignal(calendar);
        return;
    }

    // Ignore old predictions from previous events.
    // Keep the prediction visible after release for review.
    const now = Date.now();

    if (
        now > eventTimestamp + (6 * 60 * 60 * 1000) ||
        predictionTimestamp > eventTimestamp
    ) {
        displayWaitingSignal(calendar);
        return;
    }

    RYDashboard.updateSignal({
        direction,
        timestamp: new Date(predictionTimestamp).toISOString(),
        event: analysis.event || "Economic News",
        mode: "PRE_NEWS",
        status: analysis.status || "PRE-NEWS LOCKED",
        reason: analysis.reason || "Prediksi PRE-NEWS telah dikunci.",
        score: Number.isFinite(Number(analysis.score))
            ? Number(analysis.score)
            : null,
        source: analysis.source || "RY NEWS"
    });
}

/* =========================================
   REFRESH WEBSITE DATA
========================================= */

async function refreshData() {
    try {
        const [calendarResult, analysisResult] =
            await Promise.allSettled([
                fetchJSON(RY_CONFIG.calendarURL),
                fetchJSON(RY_CONFIG.analysisURL)
            ]);

        const calendar =
            calendarResult.status === "fulfilled"
                ? calendarResult.value
                : null;

        const analysis =
            analysisResult.status === "fulfilled"
                ? analysisResult.value
                : null;

        if (calendarResult.status === "rejected") {
            console.warn(
                "[RY NEWS] Calendar:",
                calendarResult.reason
            );
        }

        if (analysisResult.status === "rejected") {
            console.warn(
                "[RY NEWS] Analysis:",
                analysisResult.reason
            );
        }

        displayAnalysis(analysis, calendar);

    } catch (error) {
        console.error("[RY NEWS] Refresh error:", error);
    }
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
}

/* =========================================
   APPLICATION START
========================================= */

document.addEventListener("DOMContentLoaded", () => {
    console.log("RY NEWS - GOLD INTELLIGENCE");
    console.log("Timezone: Asia/Jakarta");

    updateClock();
    initializeNavigation();
    initializeScrollNavigation();
    checkModuleStatus();

    if (typeof RYHistory !== "undefined") {
        RYHistory.load();
    }

    refreshData();

    setInterval(updateClock, RY_CONFIG.updateInterval);
    setInterval(refreshData, RY_CONFIG.dataRefreshInterval);
});
