/* =========================================
   RY NEWS - GOLD INTELLIGENCE
   Dashboard Controller
========================================= */

"use strict";

const RYDashboard = (() => {

    /* =====================================
       DOM ELEMENTS
    ===================================== */

    const elements = {
        goldPrice: document.getElementById("gold-price"),
        goldChange: document.getElementById("gold-change"),

        marketTrend: document.getElementById("market-trend"),
        trendDescription: document.getElementById("trend-description"),

        upcomingNewsCount: document.getElementById("upcoming-news-count"),

        signalDirection: document.getElementById("signal-direction"),
        signalTime: document.getElementById("signal-time"),
        signalEvent: document.getElementById("signal-event"),
        signalStatus: document.getElementById("signal-status"),
        signalReason: document.getElementById("signal-reason")
    };


    /* =====================================
       DEFAULT STATE
    ===================================== */

    const state = {
        price: null,
        priceChange: null,
        priceTimestamp: null,
        priceSource: null,

        trend: "WAIT",
        upcomingNews: 0,

        signal: {
            direction: "WAIT",
            timestamp: null,
            event: "No active event",
            mode: "WAITING",
            status: "Waiting for analysis",
            reason: "Waiting for verified market and economic news data.",
            score: null,
            source: null
        }
    };


    /* =====================================
       HELPERS
    ===================================== */

    function formatPrice(value) {
        const number = Number(value);

        if (!Number.isFinite(number) || number <= 0) {
            return "Unavailable";
        }

        return new Intl.NumberFormat("en-US", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        }).format(number);
    }


    function formatWIB(timestamp) {
        const date = new Date(timestamp);

        if (Number.isNaN(date.getTime())) {
            return "Unavailable";
        }

        return new Intl.DateTimeFormat("id-ID", {
            timeZone: "Asia/Jakarta",
            day: "2-digit",
            month: "short",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
            hour12: false
        }).format(date) + " WIB";
    }


    function setText(element, value) {
        if (element) {
            element.textContent = String(value);
        }
    }


    function setColor(element, color) {
        if (element) {
            element.style.color = color;
        }
    }


    function getSignalColor(direction) {
        if (direction === "BUY") return "#36c98b";
        if (direction === "SELL") return "#ef6262";

        return "#e9bd55";
    }


    /* =====================================
       MARKET PRICE
    ===================================== */

    function renderPrice() {
        setText(
            elements.goldPrice,
            state.price === null
                ? "Unavailable"
                : `$${formatPrice(state.price)}`
        );

        if (state.priceChange === null) {
            setText(
                elements.goldChange,
                "Waiting for verified data"
            );

            setColor(elements.goldChange, "#e9bd55");
            return;
        }

        const change = Number(state.priceChange);

        if (!Number.isFinite(change)) {
            setText(elements.goldChange, "Unavailable");
            return;
        }

        const prefix = change > 0 ? "+" : "";

        setText(
            elements.goldChange,
            `${prefix}${change.toFixed(2)}%`
        );

        setColor(
            elements.goldChange,
            change > 0 ? "#36c98b" :
            change < 0 ? "#ef6262" :
            "#e9bd55"
        );
    }


    /* =====================================
       MARKET TREND
    ===================================== */

    function renderTrend() {
        setText(elements.marketTrend, state.trend);

        const descriptions = {
            BUY: "Bullish market direction",
            SELL: "Bearish market direction",
            WAIT: "No confirmed market direction"
        };

        setText(
            elements.trendDescription,
            descriptions[state.trend] || descriptions.WAIT
        );

        setColor(
            elements.marketTrend,
            getSignalColor(state.trend)
        );
    }


    /* =====================================
       UPCOMING NEWS
    ===================================== */

    function renderNewsCount() {
        setText(
            elements.upcomingNewsCount,
            state.upcomingNews
        );
    }


    /* =====================================
       MAIN SIGNAL
    ===================================== */

    function renderSignal() {
        const signal = state.signal;

        setText(
            elements.signalDirection,
            signal.direction
        );

        setText(
            elements.signalTime,
            signal.timestamp
                ? formatWIB(signal.timestamp)
                : "Waiting..."
        );

        setText(elements.signalEvent, signal.event);
        setText(elements.signalStatus, signal.status);
        setText(elements.signalReason, signal.reason);

        setColor(
            elements.signalDirection,
            getSignalColor(signal.direction)
        );
    }


    /* =====================================
       MARKET UPDATE
    ===================================== */

    function updateMarket(data = {}) {

        if (
            typeof data.price === "number" &&
            Number.isFinite(data.price) &&
            data.price > 0
        ) {
            state.price = data.price;
        }

        if (
            typeof data.priceChange === "number" &&
            Number.isFinite(data.priceChange)
        ) {
            state.priceChange = data.priceChange;
        }

        if (
            data.timestamp &&
            !Number.isNaN(new Date(data.timestamp).getTime())
        ) {
            state.priceTimestamp = new Date(
                data.timestamp
            ).toISOString();
        }

        if (data.source) {
            state.priceSource = String(data.source);
        }

        if (["BUY", "SELL", "WAIT"].includes(data.trend)) {
            state.trend = data.trend;
        }

        if (
            Number.isInteger(data.upcomingNews) &&
            data.upcomingNews >= 0
        ) {
            state.upcomingNews = data.upcomingNews;
        }

        renderAll();
    }


    /* =====================================
       SIGNAL UPDATE
    ===================================== */

    function updateSignal(data = {}) {

        if (!["BUY", "SELL", "WAIT"].includes(data.direction)) {
            console.warn(
                "RY News: Invalid signal direction."
            );

            return false;
        }

        const timestamp = data.timestamp
            ? new Date(data.timestamp)
            : new Date();

        if (Number.isNaN(timestamp.getTime())) {
            console.warn(
                "RY News: Invalid signal timestamp."
            );

            return false;
        }

        const validModes = [
            "PRE_NEWS",
            "POST_NEWS",
            "WAITING"
        ];

        const mode = validModes.includes(data.mode)
            ? data.mode
            : "WAITING";

        state.signal = {
            direction: data.direction,
            timestamp: timestamp.toISOString(),

            event: String(
                data.event || "No active event"
            ),

            mode,

            status: String(
                data.status || "Analysis completed"
            ),

            reason: String(
                data.reason || "No analysis summary available."
            ),

            score: Number.isFinite(data.score)
                ? data.score
                : null,

            source: data.source
                ? String(data.source)
                : null
        };

        renderSignal();

        return true;
    }


    /* =====================================
       FULL RENDER
    ===================================== */

    function renderAll() {
        renderPrice();
        renderTrend();
        renderNewsCount();
        renderSignal();
    }


    /* =====================================
       INITIALIZE
    ===================================== */

    function initialize() {
        renderAll();

        console.log(
            "RY News: Dashboard controller initialized."
        );
    }


    /* =====================================
       PUBLIC API
    ===================================== */

    return {
        initialize,
        updateMarket,
        updateSignal,
        renderAll,

        getState() {
            return JSON.parse(JSON.stringify(state));
        }
    };

})();


/* =========================================
   START DASHBOARD
========================================= */

document.addEventListener("DOMContentLoaded", () => {
    RYDashboard.initialize();
});
