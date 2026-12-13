"""Run the PC gateway with `python -m gateway --config PATH`."""

import argparse
import logging
import sqlite3
from pathlib import Path

from .config import load_settings
from .coreiot import create_bridge
from .events import EventStore
from .http_api import GatewayServer
from .phyphox import PhyphoxWorker
from .state import GatewayState

LOG = logging.getLogger("gateway")


def run(config):
    settings = load_settings(config)
    events = EventStore(settings.event_database)
    phone_id = settings.phone.device_id if settings.phone else None
    state = GatewayState(
        settings.board_id, phone_id, settings.command_timeout,
        settings.offline_timeout, cloud_enabled=settings.coreiot is not None,
    )
    devices = {settings.board_id: settings.board_profile}
    workers = []
    phone = None
    if settings.phone:
        devices[phone_id] = settings.phone.profile
        phone = PhyphoxWorker(settings.phone, state, events)
        workers.append(phone)
    if settings.coreiot:
        workers.append(create_bridge(settings.coreiot, devices, state, phone))
    with GatewayServer(settings, state, events, phone=phone) as server:
        started = []
        try:
            for worker in workers:
                worker.start()
                started.append(worker)
            LOG.info("Dashboard http://127.0.0.1:%s/ (listening on %s)",
                     settings.port, settings.bind)
            server.serve_forever(poll_interval=0.2)
        except KeyboardInterrupt:
            LOG.info("Gateway stopping")
        finally:
            for worker in reversed(started):
                worker.close()


def main():
    parser = argparse.ArgumentParser(description="Run the IoT course project PC gateway")
    parser.add_argument("--config", required=True, type=Path, help="Local TOML configuration")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        run(args.config)
    except (OSError, ValueError, sqlite3.Error) as error:
        LOG.error("Gateway startup failed: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
