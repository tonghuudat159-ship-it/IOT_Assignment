"""Load and validate workstation-specific settings from TOML."""

import re
import tomllib
from dataclasses import dataclass
from ipaddress import IPv4Address, ip_address
from pathlib import Path
from urllib.parse import urlsplit

DEVICE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}")


@dataclass(frozen=True)
class CoreIotSettings:
    host: str
    port: int
    token: str
    tls_enabled: bool
    ca_file: Path | None
    publish_timeout: float = 3.0


@dataclass(frozen=True)
class PhoneSettings:
    url: str
    device_id: str
    profile: str
    interval: float


@dataclass(frozen=True)
class Settings:
    bind: str
    port: int
    board_id: str
    board_profile: str
    device_token: str
    event_database: Path
    command_timeout: float
    offline_timeout: float
    phone: PhoneSettings | None
    coreiot: CoreIotSettings | None


def _table(config, key):
    value = config.get(key, {})
    if not isinstance(value, dict):
        raise ValueError(f"{key} must be a TOML table")
    return value


def _string(table, key, default=None):
    value = table.get(key, default)
    if not isinstance(value, str):
        raise ValueError(f"{key} must be a string")
    return value.strip()


def _number(table, key, default, lower, upper):
    value = table.get(key, default)
    if type(value) not in (int, float) or not lower <= value <= upper:
        raise ValueError(f"{key} must be between {lower} and {upper}")
    return value


def _port(table, default):
    value = _number(table, "port", default, 1, 65535)
    if type(value) is not int:
        raise ValueError("port must be an integer")
    return value


def _flag(table, key, default):
    value = table.get(key, default)
    if type(value) is not bool:
        raise ValueError(f"{key} must be true or false")
    return value


def _device_id(table, default):
    value = _string(table, "id", default)
    if not DEVICE_ID.fullmatch(value):
        raise ValueError(f"Invalid device ID: {value!r}")
    return value


def _profile(table, default):
    value = _string(table, "profile", default)
    if not value or len(value) > 64:
        raise ValueError("profile must contain between 1 and 64 characters")
    return value


def _load_phone(table):
    url = _string(table, "url", "").rstrip("/")
    if not url:
        return None
    parts = urlsplit(url)
    if (parts.scheme != "http" or not parts.hostname or parts.username or parts.password
            or parts.path or parts.query or parts.fragment):
        raise ValueError("phyphox.url must be the HTTP origin displayed by the app")
    if parts.port == 0:
        raise ValueError("phyphox.url must have a usable port")
    return PhoneSettings(
        url, _device_id(table, "desk-phone"), _profile(table, "IoT261 Phone"),
        _number(table, "interval", 0.2, 0.1, 2),
    )


def _load_coreiot(table, directory):
    if not _flag(table, "enabled", False):
        return None
    host = _string(table, "host", "")
    token = _string(table, "token", "")
    if not host or any(character.isspace() or character in "/:@\\"
                       for character in host) or not token:
        raise ValueError("CoreIOT requires a broker hostname and a Gateway token")
    tls_enabled = _flag(table, "tls_enabled", True)
    ca_name = _string(table, "ca_file", "")
    ca_file = directory / ca_name if ca_name else None
    if ca_file and (not tls_enabled or not ca_file.is_file()):
        raise ValueError("CoreIOT CA file must exist and requires TLS")
    return CoreIotSettings(host, _port(table, 8883 if tls_enabled else 1883),
                           token, tls_enabled, ca_file)


def load_settings(path: Path) -> Settings:
    with path.open("rb") as file:
        document = tomllib.load(file)
    server = _table(document, "server")
    board = _table(document, "board")
    bind = _string(server, "bind", "127.0.0.1")
    if not isinstance(ip_address(bind), IPv4Address):
        raise ValueError("server.bind must be an IPv4 address")
    device_token = _string(board, "token", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", device_token):
        raise ValueError("Set board.token to a URL-safe token of 16–128 characters")
    device_id = _device_id(board, "desk-board")
    phone = _load_phone(_table(document, "phyphox"))
    if phone and phone.device_id == device_id:
        raise ValueError("Board and phone must have different device IDs")
    database = _string(server, "event_database", "gateway.local.sqlite3")
    if not database:
        raise ValueError("server.event_database must be a file path")
    return Settings(
        bind, _port(server, 8088), device_id, _profile(board, "IoT261 Board"),
        device_token, path.parent / database,
        _number(server, "command_timeout", 5, 1, 30),
        _number(server, "offline_timeout", 6, 2, 60), phone,
        _load_coreiot(_table(document, "coreiot"), path.parent),
    )
