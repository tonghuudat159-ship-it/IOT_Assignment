"""Validate C01 exports and their provisional mapping offline, without credentials."""
import argparse
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reject_secrets(value, path="root"):
    """Report field paths only; never include a suspected secret value."""
    if isinstance(value, dict):
        for key, item in value.items():
            field = f"{path}.{key}"
            sensitive = any(part in key.lower() for part in (
                "token", "password", "secret", "provisiondevicekey", "clientkey"))
            require(not sensitive or item in (None, "", False, [], {}),
                    f"Nonempty credential field: {field}")
            reject_secrets(item, field)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            reject_secrets(item, f"{path}[{index}]")


def read_json(path):
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    require(isinstance(value, dict), f"Expected JSON object: {path.name}")
    reject_secrets(value)
    return value


def validate_profile(profile, expected_name):
    require(profile.get("name") == expected_name, "Profile name does not match mapping")
    for field, expected in (("type", "DEFAULT"), ("transportType", "DEFAULT"),
                            ("provisionType", "DISABLED"), ("default", False)):
        require(field in profile and profile[field] == expected,
                f"Unexpected profile setting: {field}")
    data = profile.get("profileData", {})
    require(data.get("transportConfiguration", {}).get("type") == "DEFAULT",
            "Unexpected nested transport configuration")
    require(data.get("provisionConfiguration", {}).get("type") == "DISABLED",
            "Unexpected nested provision configuration")
    require(data.get("alarms") in (None, []), "C01 must not add business alarms")
    for field in ("defaultRuleChainId", "defaultDashboardId", "defaultEdgeRuleChainId",
                  "firmwareId", "softwareId"):
        require(profile.get(field) is None, f"Unexpected C01 association: {field}")


def validate(root):
    root = root.resolve()
    manifest = read_json(root / "coreiot/devices/provisioning_manifest.json")
    require(manifest.get("artifact_kind") == "team_provisioning_manifest",
            "Manifest must be identified as team-maintained")
    require(manifest.get("task") == "C01" and manifest.get("status") == "partial",
            "C01 acceptance is still partial")
    contract = manifest.get("contract", {})
    require(contract.get("commit") == "36d4b72a85b761183efdc3c3b0a956cbcf608748",
            "P04 reference changed; review the mapping and validator together")
    require(contract.get("team_review") == "pending", "Do not imply team approval")
    require(contract.get("approval") == "provisional_user_authorization_2026-12-07",
            "Provisional authorization must remain explicit")
    revision = contract.get("dht20_revision", {})
    require(revision.get("commit") == "247d4f113e9995afe9677471ca7ced1d73067c31"
            and revision.get("interface_review") == "pending_nvviet05",
            "DHT20 proposal and pending interface review must be explicit")
    gateway = manifest.get("gateway", {})
    require(gateway.get("entity_name") is None and gateway.get("profile_name") is None,
            "Gateway naming is pending its owner")
    require(gateway.get("status") == "pending_owner_configuration",
            "Gateway setup has not been verified")
    registration = manifest.get("registration", {})
    require(registration.get("topic") == "v1/gateway/connect"
            and registration.get("device_field") == "device"
            and registration.get("profile_field") == "type"
            and registration.get("qos") == 1, "Gateway registration mapping changed")
    template = manifest.get("template", {})
    require(template.get("name") is None
            and template.get("status") == "blocked_no_compatible_template_applied",
            "Do not claim an uninstalled template")
    expected = {"desk-board": "IoT261 Board", "desk-phone": "IoT261 Phone"}
    devices = manifest.get("devices", [])
    require(isinstance(devices, list) and len(devices) == 2,
            "Expected two downstream mappings")
    names = [device.get("name") for device in devices]
    require(len(set(names)) == 2 and set(names) == set(expected),
            "Duplicate or unexpected downstream identity")
    paths = set()
    for device in devices:
        require(device.get("profile") == expected[device["name"]], "Wrong profile mapping")
        if device["name"] == "desk-board":
            require(device.get("telemetry") == {
                "temperature_c": {"type": "number", "unit": "°C", "range": [-40, 80]},
                "humidity_pct": {"type": "number", "unit": "% RH", "range": [0, 100]},
                "led_on": {"type": "boolean", "unit": None}},
                "Board telemetry must match the proposed DHT20 contract")
            require(device.get("rpc_method") == "setLed"
                    and device.get("optional_telemetry") == {
                        "anomaly_score": {"type": "number", "range": [0, 1]},
                        "inference_us": {"type": "integer", "unit": "µs"}},
                    "Expected board control and the optional TinyML pair")
        else:
            require(device.get("rpc_method") == "setMeasuring"
                    and device["telemetry"].get("measuring") == {"type": "boolean", "unit": None}
                    and all(device["telemetry"][axis]["unit"] == "m/s^2"
                            for axis in ("acc_x", "acc_y", "acc_z")),
                    "Expected phone control and accelerometer readings")
        require(device.get("registration_status") == "pending_gateway_registration",
                "Actual device registration remains unverified")
        relative = Path(device.get("profile_file", ""))
        path = (root / relative).resolve()
        profile_dir = (root / "coreiot/device_profiles").resolve()
        require(not relative.is_absolute() and path.is_relative_to(profile_dir)
                and path.suffix == ".json", "Unsafe profile path")
        require(path not in paths, "Profiles must have separate export files")
        paths.add(path)
        validate_profile(read_json(path), device["profile"])
    return len(paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2],
                        help="Repository root (defaults to this checkout)")
    args = parser.parse_args()
    try:
        count = validate(args.root)
    except (ValueError, OSError, TypeError, KeyError, AttributeError):
        # JSON exceptions can include source text. Keep malformed-input output safe too.
        parser.exit(1, "C01 validation failed: invalid configuration, mapping, path or credential field.\n")
    print(f"PASS: {count} native profiles and provisional manifest validated offline.")
    print("Cloud registration, template application and hardware operation are not tested.")


if __name__ == "__main__":
    main()
