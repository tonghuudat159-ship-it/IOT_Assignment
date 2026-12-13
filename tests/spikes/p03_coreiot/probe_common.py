"""Small shared transport helpers for isolated P03 experiments, not a gateway."""

import json
import os
from pathlib import Path
import ssl
import threading
from datetime import datetime, timezone
import uuid

import paho.mqtt.client as mqtt


def log(event, **details):
    record = {"time_utc": datetime.now(timezone.utc).isoformat(), "event": event}
    record.update(details)
    print(json.dumps(record, ensure_ascii=True), flush=True)


def load_config(token_key):
    values = {}
    env_path = Path(__file__).with_name(".env")
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                key, separator, value = line.partition("=")
                if not separator:
                    raise ValueError("Invalid local configuration line")
                values[key.strip()] = value.strip()
    for key, value in os.environ.items():
        if key.startswith("P03_"):
            values[key] = value
    if not values.get("P03_MQTT_HOST") or not values.get(token_key):
        raise ValueError("Missing endpoint or isolated test credential")
    port = int(values.get("P03_MQTT_PORT", "8883"))
    timeout = float(values.get("P03_TIMEOUT_SECONDS", "20"))
    wait = float(values.get("P03_RPC_WAIT_SECONDS", "180"))
    if not 1 <= port <= 65535 or not 1 <= timeout <= 60 or not 1 <= wait <= 300:
        raise ValueError("Port or timeout outside allowed range")
    tls_value = values.get("P03_MQTT_TLS", "true").lower()
    if tls_value not in {"true", "false"}:
        raise ValueError("P03_MQTT_TLS must be true or false")
    ca = values.get("P03_CA_FILE", "")
    if ca:
        ca = str((env_path.parent / ca).resolve())
    return {
        "host": values["P03_MQTT_HOST"], "port": port,
        "token": values[token_key], "tls": tls_value == "true",
        "ca": ca or None, "timeout": timeout, "rpc_wait": wait,
    }


def on_connect(client, state, flags, reason_code, properties):
    state["accepted"] = not reason_code.is_failure
    log("CONNACK", reason=str(reason_code))
    state["connected"].set()


def open_client(config, on_message=None, extra_state=None):
    state = {"connected": threading.Event(), "accepted": False}
    if extra_state:
        state.update(extra_state)
    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="IOT261_P03_TEST_" + uuid.uuid4().hex[:12],
        protocol=mqtt.MQTTv311, clean_session=True,
        reconnect_on_failure=False, userdata=state,
    )
    client.on_connect = on_connect
    client.on_message = on_message
    client.username_pw_set(config["token"])
    client.connect_timeout = config["timeout"]
    if config["tls"]:
        context = ssl.create_default_context(cafile=config["ca"])
        client.tls_set_context(context)
    log("CONNECTING", host=config["host"], port=config["port"], tls=config["tls"])
    try:
        client.connect(config["host"], config["port"], keepalive=30)
        client.loop_start()
        if not state["connected"].wait(config["timeout"]):
            raise TimeoutError("No CONNACK before deadline")
        if not state["accepted"]:
            raise ConnectionError("Broker rejected test authentication")
        return client, state
    except Exception:
        close_client(client)
        raise


def publish_checked(client, topic, payload, timeout):
    message = client.publish(topic, json.dumps(payload), qos=1)
    if message.rc != mqtt.MQTT_ERR_SUCCESS:
        raise ConnectionError("Publish was not accepted by client transport")
    message.wait_for_publish(timeout=timeout)
    if not message.is_published():
        raise TimeoutError("No PUBACK before deadline")
    log("PUBACK", topic=topic, payload=payload)


def close_client(client):
    try:
        client.disconnect()
    finally:
        client.loop_stop()
    log("DISCONNECTED")


def report_error(error):
    # Exception type is enough for safe triage; credentials never enter output.
    log("PROBE_FAILED", error_type=type(error).__name__)
