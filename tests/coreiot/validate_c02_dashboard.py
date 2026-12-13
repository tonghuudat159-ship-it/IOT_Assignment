"""Validate the saved C02 dashboard offline; this does not prove live operation."""
import argparse
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reject_credentials(value):
    if isinstance(value, dict):
        for key, item in value.items():
            sensitive = any(word in key.lower() for word in (
                "token", "password", "secret", "clientkey"))
            require(not sensitive or item in (None, "", False, [], {}),
                    "Nonempty credential field")
            reject_credentials(item)
    elif isinstance(value, list):
        for item in value:
            reject_credentials(item)


def validate_layout(widgets, layout):
    positions = layout["widgets"]
    require(set(positions) == set(widgets), "Layout/widget references differ")
    columns = layout["gridSettings"]["columns"]
    rectangles = []
    for identifier, box in positions.items():
        x, y, width, height = (box[field] for field in ("col", "row", "sizeX", "sizeY"))
        require(all(type(n) in (int, float) for n in (x, y, width, height)),
                "Invalid layout coordinates")
        require(x >= 0 and y >= 0 and width > 0 and height > 0 and x + width <= columns,
                "Widget outside grid")
        for previous in rectangles:
            px, py, pw, ph = previous
            overlap = x < px + pw and px < x + width and y < py + ph and py < y + height
            require(not overlap, "Overlapping widgets")
        rectangles.append((x, y, width, height))


def validate(data):
    reject_credentials(data)
    require(data["title"] == "IoT261 — Monitoring & Control", "Unexpected dashboard title")
    config = data["configuration"]
    aliases = config["entityAliases"]
    expected_aliases = {"YoloUNO": "desk-board", "Smartphone": "desk-phone"}
    require(len(aliases) == 2, "Expected two provisional aliases")
    by_name = {}
    for identifier, alias in aliases.items():
        name = alias["alias"]
        require(name in expected_aliases and name not in by_name, "Unexpected alias")
        filt = alias["filter"]
        require(filt == {"type": "entityName", "resolveMultiple": False,
                         "entityType": "DEVICE", "entityNameFilter": expected_aliases[name]},
                "Alias filter changed; review production targets before control")
        require(alias["id"] == identifier, "Alias identifier mismatch")
        by_name[name] = identifier
    window = config["timewindow"]
    require(window["selectedTab"] == 0 and window["realtime"]["timewindowMs"] == 900000,
            "Expected last fifteen minutes")
    require(window["aggregation"]["type"] == "NONE", "Unexpected aggregation")
    widgets = config["widgets"]
    require(len(widgets) == 21, "Expected 21 demo widgets")
    latest, charts, commands, terminals, static, health = [], [], [], [], [], []
    expected_keys = {"temperature_c": ("YoloUNO", "°C"), "humidity_pct": ("YoloUNO", "% RH"), "led_on": ("YoloUNO", ""),
                     "measuring": ("Smartphone", ""), "anomaly_score": ("YoloUNO", ""),
                     "inference_us": ("YoloUNO", "µs"),
                     "acc_x": ("Smartphone", "m/s²"), "acc_y": ("Smartphone", "m/s²"),
                     "acc_z": ("Smartphone", "m/s²")}
    for identifier, widget in widgets.items():
        require(widget["id"] == identifier, "Widget identifier mismatch")
        c = widget["config"]
        kind = widget["type"]
        if kind in ("latest", "timeseries"):
            require(c["showTitle"] is True, "Data cards need visible titles when empty")
            sources = c["datasources"]
            require(len(sources) == 1 and sources[0]["type"] == "entity",
                    "Live widgets must use entity data, not generated values")
            keys = sources[0]["dataKeys"]
            if kind == "latest" and len(keys) == 1 and keys[0]["type"] == "attribute":
                key = keys[0]
                require(widget["typeFullFqn"] == "system.cards.value_card"
                        and key["name"] == "active" and not key.get("funcBody")
                        and key.get("usePostProcessing") is True and key.get("postFuncBody"),
                        "Health card must display the CoreIOT device-state attribute")
                require(c.get("noDataDisplayMessage", "").startswith("Unknown")
                        and c["settings"]["showDate"] is True,
                        "Missing status must display Unknown with a last-update field")
                health.append(sources[0]["entityAliasId"])
                continue
            for key in keys:
                require(key["type"] == "timeseries" and key["name"] in expected_keys,
                        "Unexpected telemetry key")
                alias, units = expected_keys[key["name"]]
                require(sources[0]["entityAliasId"] == by_name[alias], "Wrong device binding")
                require(not key.get("funcBody") and not key.get("usePostProcessing"),
                        "Unreviewed data generation or transformation")
                actual_units = c.get("units", "") if kind == "latest" else key.get("units", "")
                require(actual_units == units, "Wrong measurement units")
            if kind == "latest":
                require(len(keys) == 1 and c["settings"]["showDate"] is True,
                        "Latest card must retain last-update display")
                latest.append(keys[0]["name"])
            else:
                require(c.get("useDashboardTimewindow") is True, "Chart overrides default window")
                charts.append(tuple(sorted(key["name"] for key in keys)))
        elif kind == "rpc":
            target = c["targetDevice"]
            alias = target.get("entityAliasId")
            require(target == {"type": "entity", "entityAliasId": alias}
                    and alias in by_name.values(), "Unrecognized RPC target")
            settings = c["settings"]
            require(settings["requestTimeout"] == 10000 and not settings["requestPersistent"],
                    "Unexpected RPC timeout or persistence")
            if widget["typeFullFqn"] == "system.control_widgets.rpcbutton":
                method = "setLed" if alias == by_name["YoloUNO"] else "setMeasuring"
                require(settings["methodName"] == method
                        and settings["oneWayElseTwoWay"] is False and settings["showError"] is True,
                        "Check target, two-way RPC and error display")
                params = json.loads(settings["methodParams"])
                if method == "setLed":
                    require(isinstance(params, dict) and set(params) == {"enabled"},
                            "LED requires an enabled field")
                    params = params["enabled"]
                require(type(params) is bool, "RPC requires a boolean state")
                commands.append((method, params))
            else:
                require(widget["typeFullFqn"] == "system.control_widgets.rpc_debug_terminal",
                        "Unexpected control widget")
                terminals.append(alias)
        elif kind == "static":
            require(widget["typeFullFqn"] == "system.cards.html_card", "Unexpected static widget")
            html = c["settings"]["cardHtml"]
            require("Unknown" in html and "No suitable solution template applied" in html
                    and "No live DHT20 telemetry or physical RPC verified" in html,
                    "Keep incomplete-state notice explicit")
            require("<script" not in html.lower(), "Static overview must not execute scripts")
            # CoreIOT includes an unused sample datasource in this native static-card export.
            # It is not a live subscription, is not rendered as readings and is preserved unchanged.
            static.append(identifier)
        else:
            raise ValueError("Unexpected widget type")
    require(sorted(health) == sorted(by_name.values()), "Health cards must cover both devices")
    require(sorted(latest) == sorted(expected_keys), "Latest-value coverage differs")
    require(sorted(charts) == [("acc_x", "acc_y", "acc_z"), ("humidity_pct",), ("temperature_c",)],
            "Keep temperature, humidity and acceleration histories separate")
    expected_controls = [(method, flag) for method in ("setLed", "setMeasuring")
                         for flag in (False, True)]
    require(sorted(commands) == expected_controls and sorted(terminals) == sorted(by_name.values())
            and len(static) == 1,
            "Unexpected command, diagnostic or overview coverage")
    require(data.get("resources") == [], "Review embedded dependencies before importing")
    validate_layout(widgets, config["states"]["default"]["layouts"]["main"])
    return len(widgets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=Path(__file__).resolve().parents[2]
                        / "coreiot/dashboards/monitoring_control_dashboard.json")
    args = parser.parse_args()
    try:
        data = json.loads(args.path.read_text(encoding="utf-8-sig"))
        count = validate(data)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        parser.exit(1, "C02 validation failed: invalid export, binding, layout or credential field.\n")
    print(f"PASS: {count} widgets, DHT20 bindings, device health, RPC configuration and layout checked offline.")
    print("This offline check does not establish cloud rendering, real data, exact targets, physical RPC or restore.")


if __name__ == "__main__":
    main()
