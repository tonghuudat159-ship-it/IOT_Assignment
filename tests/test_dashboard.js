"use strict";

const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {test} = require("node:test");
const vm = require("node:vm");

const dashboardSource = readFileSync(join(__dirname, "../gateway/ui/ui.js"), "utf8");
const localCommand = {id: "local-command", status: "pending", source: "local"};
const detailPath = "/api/local/commands/local-command";

async function pausedDashboard() {
    const elements = new Map();
    const requests = [];
    const state = {
        board_id: "desk-board", phone_id: null, devices: {"desk-board": {online: true}},
        cloud: "online", queued_samples: 0, dropped_samples: 0, motion: {status: "waiting"},
        commands: [],
    };
    const responses = new Map([
        ["/api/local/state", {status: 200, body: state}],
        ["/api/local/events", {status: 200, body: {events: []}}],
        ["/api/local/commands", {status: 202, body: localCommand}],
    ]);
    const context = vm.createContext({
        document: {
            getElementById(id) {
                if (!elements.has(id)) {
                    elements.set(id, {
                        addEventListener() {}, classList: {toggle() {}},
                        getContext: () => null, querySelector: () => ({}),
                        disabled: false, textContent: "",
                    });
                }
                return elements.get(id);
            },
        },
        window: {addEventListener() {}, setTimeout() {}},
        fetch: async (path) => {
            requests.push(path);
            const {status, body} = responses.get(path);
            return {ok: status < 400, status, json: async () => body};
        },
    });
    vm.runInContext(dashboardSource, context);
    await new Promise(setImmediate);
    await vm.runInContext("setLed(true)", context);
    assert.equal(elements.get("led-on").disabled, true);
    assert.equal(elements.get("led-off").disabled, true);

    state.commands = Array.from({length: 12}, (_, index) => ({
        id: `cloud-${index}`, status: "expired", source: "cloud", error: "device_timeout",
    }));

    return {
        elements, requests, responses,
        refresh: () => vm.runInContext("update()", context),
    };
}

function assertButtons(dashboard, disabled) {
    assert.equal(dashboard.elements.get("led-on").disabled, disabled);
    assert.equal(dashboard.elements.get("led-off").disabled, disabled);
}

test("a resumed tab fetches the final state of a command outside the recent list", async () => {
    const dashboard = await pausedDashboard();
    dashboard.responses.set(detailPath, {status: 200, body: {
        ...localCommand, status: "succeeded", led_on: true, duration_ms: 45,
    }});

    await dashboard.refresh();

    assert.ok(dashboard.requests.includes(detailPath));
    assertButtons(dashboard, false);
    assert.match(dashboard.elements.get("command-result").textContent, /LED on confirmed/);
});

test("a missing command releases the buttons after a 404", async () => {
    const dashboard = await pausedDashboard();
    dashboard.responses.set(detailPath, {status: 404, body: {error: "not_found"}});

    await dashboard.refresh();

    assertButtons(dashboard, false);
    assert.match(dashboard.elements.get("command-result").textContent, /no longer in history/);
    await dashboard.refresh();
    assert.equal(dashboard.requests.filter((path) => path === detailPath).length, 1);
});

test("a transient lookup error leaves the command pending for the next poll", async () => {
    const dashboard = await pausedDashboard();
    dashboard.responses.set(detailPath, {status: 503, body: {error: "unavailable"}});
    await dashboard.refresh();
    assertButtons(dashboard, true);

    dashboard.responses.set(detailPath, {status: 200, body: localCommand});
    await dashboard.refresh();
    assertButtons(dashboard, true);

    dashboard.responses.set(detailPath, {status: 200, body: {
        ...localCommand, status: "expired", error: "device_timeout",
    }});
    await dashboard.refresh();
    assertButtons(dashboard, false);
    assert.match(dashboard.elements.get("command-result").textContent, /device timeout/);
});
