"use strict";

const element = (id) => document.getElementById(id);
const dateFormat = new Intl.DateTimeFormat(undefined, {dateStyle: "short", timeStyle: "medium"});
let lastEvents = [];
let selectedCommand = null;
let isBoardOnline = false;
let isSubmitting = false;
let phonePending = false;
let phoneOnline = false;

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
    element("phone-start").disabled = element("phone-stop").disabled = !phoneOnline || phonePending;
    element("led-on").disabled = disabled;
    element("led-off").disabled = disabled;
}

function updateRemoteStatus(id, label, online, warning = false) {
    const chip = element(id);
    chip.textContent = label;
    chip.classList.toggle("live", online);
    chip.classList.toggle("warning", warning);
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
    element("temperature-level").textContent = sample
        ? sample.values.temperature_c.toFixed(1) : "—";
    element("humidity-level").textContent = sample
        ? sample.values.humidity_pct.toFixed(1) : "—";
    element("board-sample-time").textContent = sample
        ? `Last sample received ${dateFormat.format(sample.ts)}` : "Waiting for a sensor sample.";
    const score = sample?.values.anomaly_score;
    element("tinyml-result").textContent = isBoardOnline && Number.isFinite(score)
        ? `TinyML · ${score >= 0.5 ? "Anomaly" : "Normal"} · score ${score.toFixed(4)} · ${sample.values.inference_us} µs`
        : "TinyML unavailable";
    const led = sample?.values.led_on;
    element("led-state").classList.toggle("lit", led === true);
    element("led-state").querySelector("strong").textContent = led === undefined ? "Unknown"
        : led ? "On" : "Off";

    phoneOnline = phone?.online === true;
    const axes = phone?.sample?.values;
    element("phone-axes").textContent = phoneOnline && axes?.measuring
        ? [axes.acc_x, axes.acc_y, axes.acc_z].map(value => value.toFixed(2)).join(" / ") : "—";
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
        isBoardOnline = phoneOnline = false;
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

async function setMeasuring(enabled) {
    phonePending = true;
    updateButtons();
    const label = element("phone-result");
    label.textContent = "Waiting for phyphox…";
    try {
        const result = await request("/api/local/phone", {
            method: "POST", headers: {"Content-Type": "application/json"},
            body: JSON.stringify({method: "setMeasuring", params: enabled}),
        });
        label.textContent = `Phone confirmed ${result.measuring ? "start" : "stop"} in ${result.duration_ms} ms.`;
    } catch (error) {
        label.textContent = error.message.replaceAll("_", " ");
    } finally {
        phonePending = false;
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

element("phone-start").addEventListener("click", () => setMeasuring(true));
element("phone-stop").addEventListener("click", () => setMeasuring(false));
element("led-on").addEventListener("click", () => setLed(true));
element("led-off").addEventListener("click", () => setLed(false));
element("download-events").addEventListener("click", exportEvents);
update();
