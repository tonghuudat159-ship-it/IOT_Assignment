"""HTTP endpoints for the YoloUNO and the workstation dashboard."""

import json
import logging
import math
import re
import socket
import sqlite3
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .state import CommandError, parse_led_request

LOG = logging.getLogger(__name__)
UI_DIR = Path(__file__).with_name("ui")
UI_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/ui.css": ("ui.css", "text/css; charset=utf-8"),
    "/ui.js": ("ui.js", "text/javascript; charset=utf-8"),
}
DEVICE_ROUTE = re.compile(
    r"/api/v1/devices/([A-Za-z0-9_-]+)/"
    r"(telemetry|commands/next|commands/([0-9a-f]{32})/ack)"
)
LOCAL_COMMAND = re.compile(r"/api/local/commands/([0-9a-f]{32})")


class HttpError(ValueError):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code


def _board_values(body):
    temperature = body.get("temperature_c")
    humidity = body.get("humidity_pct")
    led = body.get("led_on")
    if (type(temperature) not in (int, float) or not -40 <= temperature <= 80
            or not math.isfinite(temperature)
            or type(humidity) not in (int, float) or not 0 <= humidity <= 100
            or not math.isfinite(humidity) or type(led) is not bool):
        raise HttpError(400, "invalid_telemetry")
    values = {"temperature_c": float(temperature), "humidity_pct": float(humidity), "led_on": led}
    if "anomaly_score" in body or "inference_us" in body:
        score, elapsed = body.get("anomaly_score"), body.get("inference_us")
        if (type(score) not in (float, int) or not 0 <= score <= 1
                or type(elapsed) is not int or not 0 <= elapsed <= 0xffffffff):
            raise HttpError(400, "invalid_inference")
        values.update(anomaly_score=score, inference_us=elapsed)
    return values


class GatewayServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(self, settings, state, events, address=None, phone=None):
        self.phone = phone
        self.state = state
        self.events = events
        self.token = ("Bearer " + settings.device_token).encode("ascii")
        super().__init__(address or (settings.bind, settings.port), GatewayHandler)


class GatewayHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(3)
        self._body_read = False
        super().setup()

    def log_message(self, format, *args):
        LOG.debug("HTTP %s: %s", self.client_address[0], format % args)

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def _dispatch(self, method):
        try:
            path = urlsplit(self.path).path
            device_route = DEVICE_ROUTE.fullmatch(path)
            if device_route:
                return self._device(method, device_route)
            if path in UI_FILES or path.startswith("/api/local/"):
                self._require_local()
                return self._local(method, path)
            raise HttpError(404, "not_found")
        except HttpError as error:
            if method == "POST" and not self._body_read:
                self._discard_small_body()
            self._json(error.status, {"error": error.code})
        except CommandError as error:
            statuses = {
                "unknown_command": 404, "device_timeout": 409, "state_mismatch": 409,
                "ack_conflict": 409, "command_queue_full": 429,
            }
            self._json(statuses.get(error.code, 400), {"error": error.code})
        except (ConnectionError, socket.timeout):
            return
        except (OSError, ValueError, sqlite3.Error):
            LOG.exception("HTTP request failed")
            self._json(500, {"error": "gateway_error"})

    def _require_local(self):
        host = self.headers.get("Host", "")
        allowed = {f"localhost:{self.server.server_port}", f"127.0.0.1:{self.server.server_port}"}
        if self.server.server_port == 80:
            allowed.update(("localhost", "127.0.0.1"))
        if self.client_address[0] != "127.0.0.1" or host not in allowed:
            raise HttpError(403, "dashboard_is_local")
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{host}":
            raise HttpError(403, "invalid_origin")

    def _device(self, method, route):
        device, action, command_id = route.groups()
        supplied = self.headers.get("Authorization", "").encode("utf-8")
        if not compare_digest(supplied, self.server.token):
            raise HttpError(401, "device_authentication_required")
        state = self.server.state
        if device != state.board_id:
            raise HttpError(404, "unknown_device")
        if method == "POST" and action == "telemetry":
            timestamp = state.record(device, _board_values(self._body()))
            return self._json(202, {"ts": timestamp})
        if method == "GET" and action == "commands/next":
            command = state.next_command()
            if command is None:
                return self._respond(204, b"", None)
            return self._json(200, {
                "id": command["id"], "method": command["method"],
                "params": {"enabled": command["enabled"]},
            })
        if method == "POST" and command_id:
            return self._json(200, state.acknowledge(command_id, self._body()))
        raise HttpError(405, "method_not_allowed")

    def _local(self, method, path):
        state = self.server.state
        if method == "GET" and path in UI_FILES:
            name, content_type = UI_FILES[path]
            return self._respond(200, (UI_DIR / name).read_bytes(), content_type)
        if method == "GET" and path == "/api/local/state":
            return self._json(200, state.snapshot())
        if method == "GET" and path == "/api/local/events":
            return self._json(200, {"events": self.server.events.recent()})
        if method == "POST" and path == "/api/local/phone":
            if not self.server.phone:
                raise HttpError(409, "phone_disabled")
            result = self.server.phone.control(self._body())
            try:
                reply = result.result(timeout=6)
            except TimeoutError:
                result.cancel()
                raise HttpError(504, "device_timeout") from None
            return self._json(200 if reply["success"] else 502, reply)
        if method == "POST" and path == "/api/local/commands":
            return self._json(202, state.submit(parse_led_request(self._body())))
        command_path = LOCAL_COMMAND.fullmatch(path)
        if method == "GET" and command_path:
            command = state.command(command_path[1])
            if command is not None:
                return self._json(200, command)
        raise HttpError(404, "not_found")

    def _body(self):
        if self.headers.get_content_type() != "application/json":
            raise HttpError(415, "json_required")
        raw_length = self.headers.get("Content-Length", "")
        if not raw_length.isascii() or not raw_length.isdecimal() or len(raw_length) > 6:
            raise HttpError(400, "invalid_length")
        length = int(raw_length)
        if length > 4096:
            raise HttpError(413, "payload_too_large")
        self._body_read = True
        try:
            body = json.loads(self.rfile.read(length))
        except (ValueError, RecursionError):
            raise HttpError(400, "invalid_json") from None
        if not isinstance(body, dict):
            raise HttpError(400, "json_object_required")
        return body

    def _discard_small_body(self):
        length = self.headers.get("Content-Length", "")
        if len(length) <= 4 and length.isascii() and length.isdecimal() and int(length) <= 4096:
            try:
                # Windows may reset the connection if we close with incoming data unread.
                self.rfile.read(int(length))
            except (OSError, ValueError):
                return

    def _json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        return self._respond(status, body, "application/json; charset=utf-8")

    def _respond(self, status, body, content_type):
        try:
            self.send_response(status)
            if content_type:
                self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            if body:
                self.wfile.write(body)
        except (ConnectionError, socket.timeout):
            return
