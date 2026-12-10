
/* =========================================
   RY NEWS - GOLD INTELLIGENCE
   Main Application + PRE-NEWS Integration
========================================= */

"use strict";

/* =========================================
   CONFIGURATION
========================================= */

const RY_CONFIG = {
    timezone: "Asia/Jakarta",
    locale: "id-ID",
    updateInterval: 1000,
    dataRefreshInterval: 30 * 60 * 1000,

    calendarURL: "data/news-calendar.json",
    marketURL: "data/market-state.json",
    analysisURL: "data/analysis-state.json"
};

/* =========================================
   DOM ELEMENTS
========================================= */

const elements = {
    currentDate: document.getElementById("current-date"),
    currentTime: document.getElementById("current-time"),
    navigationLinks: document.querySelectorAll(".nav-link"),
    newsList: document.getElementById("news-list")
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
   HELPERS
========================================= */

function formatWIB(timestamp) {
    const date = new Date(timestamp);

    if (Number.isNaN(date.getTime())) {
        return "Unavailable";
    }

    return new Intl.DateTimeFormat("id-ID", {
        timeZone: RY_CONFIG.timezone,
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false
    }).format(date) + " WIB";
}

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
   ECONOMIC CALENDAR
========================================= */

function renderEconomicCalendar(calendar) {
    if (!elements.newsList) return;

    const events = Array.isArray(calendar?.events)
        ? [...calendar.events]
        : [];

    if (!events.length) {
        elements.newsList.innerHTML = `
            <div class="empty-state">
                No economic events available.
            </div>
        `;
        return;
    }

    const now = Date.now();

    events.sort((a, b) =>
        new Date(a.event_timestamp) - new Date(b.event_timestamp)
    );

    const upcomingEvents = events.filter(event =>
        new Date(event.event_timestamp).getTime() > now
    );

    RYDashboard.updateMarket({
        upcomingNews: upcomingEvents.length
    });

    elements.newsList.replaceChildren();

    events.forEach(event => {
        const eventDate = new Date(event.event_timestamp);

        if (Number.isNaN(eventDate.getTime())) return;

        const isUpcoming = eventDate.getTime() > now;

        let status = "Released";

        if (isUpcoming) {
            status = "Upcoming";
        } else if (event.actual !== null && event.actual !== undefined) {
            status = "Actual available";
        } else {
            status = "Awaiting actual";
        }

        const row = document.createElement("div");
        row.className = "news-row";

        const name = document.createElement("span");
        name.className = "news-event";
        name.textContent = event.event || "Economic event";

        const date = document.createElement("span");
        date.textContent = formatWIB(event.event_timestamp);

        const impact = document.createElement("span");
        impact.className = "impact-high";
        impact.textContent = String(
            event.importance || "High"
        ).toUpperCase();

        const state = document.createElement("span");
        state.className = "news-status";
        state.textContent = status;

        row.append(name, date, impact, state);
        elements.newsList.appendChild(row);
    });
}

/* =========================================
   GOLD MARKET DATA
========================================= */

function processMarketData(market) {
    if (!market || market.status !== "fresh") {
        throw new Error("Gold market data is not fresh.");
    }

    const priceData = market.price;
    const intraday = market.intraday;

    if (
        !priceData ||
        priceData.status !== "fresh" ||
        !Number.isFinite(Number(priceData.price))
    ) {
        throw new Error("Invalid gold spot price.");
    }

    const points = Array.isArray(intraday?.points)
        ? intraday.points
            .filter(point =>
                Number.isFinite(Number(point.price)) &&
                Number.isFinite(Number(point.unix_time))
            )
            .sort((a, b) => a.unix_time - b.unix_time)
        : [];

    let priceChange = null;
    let trend = "WAIT";

    if (points.length >= 2) {
        const first = Number(points[0].price);
        const latest = Number(points[points.length - 1].price);

        if (first > 0) {
            priceChange = ((latest - first) / first) * 100;
        }

        const referenceIndex = Math.max(0, points.length - 13);
        const referencePrice = Number(points[referenceIndex].price);

        if (referencePrice > 0) {
            const shortChange =
                ((latest - referencePrice) / referencePrice) * 100;

            if (shortChange > 0.05) {
                trend = "BUY";
            } else if (shortChange < -0.05) {
                trend = "SELL";
            }
        }
    }

    RYDashboard.updateMarket({
        price: Number(priceData.price),
        priceChange,
        timestamp: priceData.timestamp,
        source: "XAUS",
        trend
    });

    console.log("[RY NEWS] Gold market updated:", {
        price: priceData.price,
        trend,
        source: market.source,
        timestamp: priceData.timestamp
    });
}

/* =========================================
   PRE-NEWS ANALYSIS
========================================= */

function displayAnalysis(analysis) {
    if (!analysis || analysis.prediction_locked !== true) {
        return false;
    }

    const direction = String(
        analysis.direction || ""
    ).toUpperCase();

    if (!["BUY", "SELL", "WAIT"].includes(direction)) {
        console.warn("[RY NEWS] Invalid analysis direction.");
        return false;
    }

    const predictionTime =
        analysis.prediction_time ||
        analysis.timestamp ||
        new Date().toISOString();

    const eventTime = analysis.eventTimestamp
        ? formatWIB(analysis.eventTimestamp)
        : "Time unavailable";

    RYDashboard.updateSignal({
        direction,
        timestamp: predictionTime,
        event: analysis.event || "Economic news",
        mode: "PRE_NEWS",
        status: direction === "WAIT"
            ? "PRE-NEWS LOCKED - WAIT"
            : "PRE-NEWS PREDICTION LOCKED",
        reason: analysis.reason ||
            "PRE-NEWS analysis has been locked.",
        source: analysis.source || "RY_NEWS",
        score: analysis.score,
        bias: analysis.bias,
        predictionLocked: true,
        predictionTime,
        eventTimestamp: analysis.eventTimestamp,
        eventTime
    });

    console.log("[RY NEWS] Locked PRE-NEWS analysis loaded:", {
        event: analysis.event,
        direction,
        score: analysis.score,
        predictionTime,
        eventTime
    });

    return true;
}

/* =========================================
   DEFAULT SIGNAL
========================================= */

function displayWaitingSignal(calendar) {
    const now = Date.now();

    const upcoming = Array.isArray(calendar?.events)
        ? calendar.events
            .filter(event =>
                new Date(event.event_timestamp).getTime() > now
            )
            .sort((a, b) =>
                new Date(a.event_timestamp) -
                new Date(b.event_timestamp)
            )
        : [];

    const nextEvent = upcoming[0];

    RYDashboard.updateSignal({
        direction: "WAIT",
        timestamp: new Date().toISOString(),
        event: nextEvent
            ? nextEvent.event
            : "No upcoming event",
        mode: "WAITING",
        status: "WAITING FOR VALID ANALYSIS",
        reason:
            "No locked PRE-NEWS prediction is available yet. " +
            "The system will wait for the scheduled H-5 analysis. " +
            "No BUY or SELL signal will be fabricated.",
        source: "RY_NEWS"
    });
}

/* =========================================
   DATA REFRESH CYCLE
========================================= */

async function refreshData() {
    console.log("[RY NEWS] Refreshing market, calendar and analysis...");

    let calendar = null;
    let analysis = null;

    /* ECONOMIC CALENDAR */

    try {
        calendar = await fetchJSON(RY_CONFIG.calendarURL);
        renderEconomicCalendar(calendar);

        console.log(
            "[RY NEWS] Calendar loaded:",
            calendar.count,
            "events"
        );
    } catch (error) {
        console.error("[RY NEWS] Calendar error:", error.message);

        if (elements.newsList) {
            elements.newsList.innerHTML = `
                <div class="empty-state">
                    Economic calendar temporarily unavailable.
                </div>
            `;
        }
    }

    /* GOLD MARKET DATA */

    try {
        const market = await fetchJSON(RY_CONFIG.marketURL);
        processMarketData(market);
    } catch (error) {
        console.error("[RY NEWS] Market error:", error.message);
    }

    /* LOCKED PRE-NEWS ANALYSIS */

    try {
        analysis = await fetchJSON(RY_CONFIG.analysisURL);
    } catch (error) {
        console.log(
            "[RY NEWS] No analysis file available:",
            error.message
        );
    }

    /* NEVER OVERWRITE A VALID LOCKED PREDICTION */

    const hasLockedAnalysis = displayAnalysis(analysis);

    if (!hasLockedAnalysis) {
        displayWaitingSignal(calendar);
    }

    console.log("[RY NEWS] Data refresh completed.");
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

    return modules;
}

/* =========================================
   DASHBOARD INITIALIZATION
========================================= */

function initializeDashboard() {
    console.log("=================================");
    console.log("RY NEWS - GOLD INTELLIGENCE");
    console.log("PRE-NEWS Analysis Integration");
    console.log("Timezone: WIB (Asia/Jakarta)");
    console.log("=================================");

    updateClock();

    initializeNavigation();
    initializeScrollNavigation();
    checkModuleStatus();

    refreshData();

    setInterval(
        updateClock,
        RY_CONFIG.updateInterval
    );

    setInterval(
        refreshData,
        RY_CONFIG.dataRefreshInterval
    );
}

/* =========================================
   APPLICATION START
========================================= */

document.addEventListener("DOMContentLoaded", () => {
    initializeDashboard();
});
