"""Publish one synthetic direct-device reading. Verify storage in CoreIOT UI."""

import argparse

from probe_common import close_client, load_config, log, open_client
from probe_common import publish_checked, report_error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--value", type=int, choices=[25, 80], default=25)
    args = parser.parse_args()
    client = None
    try:
        config = load_config("P03_DIRECT_TOKEN")
        client, state = open_client(config)
        payload = {"p03_test_value": args.value, "p03_test_flag": True}
        publish_checked(client, "v1/devices/me/telemetry", payload, config["timeout"])
        log("SERVER_VERIFICATION_REQUIRED", device="IOT261_P03_TEST_DIRECT")
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        report_error(error)
        return 1
    finally:
        if client is not None:
            close_client(client)


if __name__ == "__main__":
    raise SystemExit(main())
