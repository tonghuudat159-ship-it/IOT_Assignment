"use strict";

const element = (id) => document.getElementById(id);
const lightSamples = [];
const dateFormat = new Intl.DateTimeFormat(undefined, {dateStyle: "short", timeStyle: "medium"});
let lastLightTimestamp = null;
let lastEvents = [];
let selectedCommand = null;
let isBoardOnline = false;
let isSubmitting = false;

async function request(path, options) {
    const response = await fetch(path, {cache: "no-store", ...options});
    const data = await response.json();
    if (!response.ok) {
        const error = new Error(data.error || `HTTP ${response.status}`);
        error.status = response.status;
        throw error;
    }
    return data;
}

function updateButtons() {
    const disabled = !isBoardOnline || isSubmitting || selectedCommand?.status === "pending";
    element("led-on").disabled = disabled;
    element("led-off").disabled = disabled;
}

function updateRemoteStatus(id, label, online, warning = false) {
    const chip = element(id);
    chip.textContent = label;
    chip.classList.toggle("live", online);
    chip.classList.toggle("warning", warning);
}

function redrawLightChart() {
    const canvas = element("light-chart");
    const context = canvas.getContext("2d");
    if (!context) return;
    const {width, height} = canvas.getBoundingClientRect();
    const scale = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    context.scale(scale, scale);
    context.strokeStyle = "#34434c";
    for (const fraction of [0.05, 0.5, 0.95]) {
        const y = height * fraction;
        context.beginPath();
        context.moveTo(0, y);
        context.lineTo(width, y);
        context.stroke();
    }
    context.lineWidth = 2;
    context.strokeStyle = "#77e3c2";
    context.fillStyle = "#77e3c2";
    context.beginPath();
    lightSamples.forEach((reading, index) => {
        const x = lightSamples.length === 1 ? width / 2 : index * width / (lightSamples.length - 1);
        const y = height * (0.95 - reading / 4095 * 0.90);
        if (lightSamples.length === 1) context.arc(x, y, 3, 0, 2 * Math.PI);
        else if (index === 0) context.moveTo(x, y);
        else context.lineTo(x, y);
    });
    if (lightSamples.length === 1) context.fill();
    else context.stroke();
}

function renderCommand(command) {
    const source = command.source === "cloud" ? "CoreIOT" : "Local";
    if (command.status === "pending") {
        element("command-result").textContent = `${source} · waiting for board acknowledgement.`;
    } else if (command.status === "succeeded") {
        const led = command.led_on ? "on" : "off";
        element("command-result").textContent = `${source} · LED ${led} confirmed in ${command.duration_ms} ms.`;
    } else {
        const error = command.error.replaceAll("_", " ");
        element("command-result").textContent = `${source} · ${error}.`;
    }
}

async function refreshPendingCommand(commands) {
    const pending = selectedCommand;
    if (pending?.status !== "pending") return null;

    let current = commands.find((command) => command.id === pending.id);
    if (!current) {
        try {
            current = await request(`/api/local/commands/${encodeURIComponent(pending.id)}`);
        } catch (error) {
            if (error.status !== 404) throw error;
            current = {...pending, status: "unavailable", error: "command_no_longer_in_history"};
        }
    }
    if (selectedCommand !== pending) return null;
    selectedCommand = current;
    return current;
}

function renderState(state, trackedCommand) {
    const board = state.devices[state.board_id];
    const phone = state.devices[state.phone_id];
    isBoardOnline = board?.online === true;
    element("board-id").textContent = state.board_id;
    element("phone-id").textContent = state.phone_id || "phyphox disabled";
    updateRemoteStatus("board-status", isBoardOnline ? "Live" : "Offline", isBoardOnline);
    updateRemoteStatus("phone-status", phone?.online ? "Live" : phone ? "Offline" : "Disabled",
        phone?.online === true);
    updateRemoteStatus("cloud-label", `CoreIOT · ${state.cloud}`, state.cloud === "online",
        !["online", "disabled"].includes(state.cloud));
    const dropped = state.dropped_samples ? ` · ${state.dropped_samples} dropped` : "";
    element("gateway-message").textContent = state.cloud === "disabled" ? "Local mode"
        : `${state.queued_samples} queued for upload${dropped}`;

    const sample = board?.sample;
    if (sample && lastLightTimestamp !== sample.ts) {
        lastLightTimestamp = sample.ts;
        lightSamples.push(sample.values.light_raw);
        if (lightSamples.length > 48) lightSamples.shift();
        redrawLightChart();
    }
    element("light-level").textContent = sample?.values.light_raw ?? "—";
    const led = sample?.values.led_on;
    element("led-state").classList.toggle("lit", led === true);
    element("led-state").querySelector("strong").textContent = led === undefined ? "Unknown"
        : led ? "On" : "Off";

    const motion = state.motion;
    const calibration = motion.status === "calibrating"
        ? ` · ${motion.calibration_windows}/${motion.target_windows} windows` : "";
    element("motion-status").textContent = motion.status + calibration;
    element("motion-status").classList.toggle("active", motion.active === true);
    element("motion-rms").textContent = motion.rms == null ? "—" : `${motion.rms.toFixed(3)} m/s²`;
    element("motion-threshold").textContent = motion.threshold == null
        ? "—" : `${motion.threshold.toFixed(3)} m/s²`;

    const latest = trackedCommand ?? state.commands[0];
    if (latest && !isSubmitting) renderCommand(latest);
    updateButtons();
}

function renderEvents(events) {
    if (events[0]?.id === lastEvents[0]?.id) return;
    lastEvents = events;
    element("download-events").disabled = events.length === 0;
    const rows = events.map((event) => {
        const row = document.createElement("tr");
        const values = [dateFormat.format(event.ts),
            event.kind === "motion_started" ? "Motion detected" : "Motion cleared",
            `${event.rms.toFixed(3)} m/s²`];
        for (const value of values) row.insertCell().textContent = value;
        return row;
    });
    element("event-rows").replaceChildren(...rows);
}

async function update() {
    try {
        const [state, events] = await Promise.all([
            request("/api/local/state"), request("/api/local/events"),
        ]);
        const trackedCommand = await refreshPendingCommand(state.commands);
        renderState(state, trackedCommand);
        renderEvents(events.events);
    } catch {
        isBoardOnline = false;
        updateButtons();
        element("gateway-message").textContent = "Gateway unavailable. Reconnecting…";
    } finally {
        window.setTimeout(update, 850);
    }
}

async function setLed(enabled) {
    isSubmitting = true;
    updateButtons();
    try {
        selectedCommand = await request("/api/local/commands", {
            method: "POST", headers: {"Content-Type": "application/json"},
            body: JSON.stringify({method: "setLed", params: {enabled}}),
        });
        renderCommand(selectedCommand);
    } catch (error) {
        element("command-result").textContent = error.message;
    } finally {
        isSubmitting = false;
        updateButtons();
    }
}

function exportEvents() {
    const rows = lastEvents.map((event) => [new Date(event.ts).toISOString(), event.device,
        event.kind, event.rms, event.threshold].join(","));
    const csv = ["timestamp_utc,device,event,rms_m_per_s2,threshold_m_per_s2", ...rows].join("\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([csv], {type: "text/csv"}));
    link.download = "motion-events.csv";
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

element("led-on").addEventListener("click", () => setLed(true));
element("led-off").addEventListener("click", () => setLed(false));
element("download-events").addEventListener("click", exportEvents);
window.addEventListener("resize", redrawLightChart);
redrawLightChart();
update();
