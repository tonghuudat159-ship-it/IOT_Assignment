"""Wait a bounded time for p03Echo and send a correlated synthetic response."""

import argparse
import json
import threading

from probe_common import close_client, load_config, log, open_client
from probe_common import publish_checked, report_error

NODES = ("IOT261_P03_TEST_NODE_A", "IOT261_P03_TEST_NODE_B")


def on_subscribe(client, state, message_id, reason_codes, properties):
    state["subscribed_ok"] = bool(reason_codes) and all(not code.is_failure for code in reason_codes)
    state["subscribed"].set()


def on_message(client, state, message):
    try:
        request = json.loads(message.payload)
        device = request.get("device")
        data = request.get("data", {})
        request_id = data.get("id")
        if device not in NODES or data.get("method") != "p03Echo" or not isinstance(request_id, int):
            log("IGNORED_NON_TEST_RPC")
            return
        log("RPC_REQUEST", device=device, request_id=request_id, method="p03Echo")
        if state["ignore_response"]:
            log("RPC_INTENTIONALLY_NOT_ANSWERED", request_id=request_id)
        else:
            response = {"device": device, "id": request_id, "data": {"p03_echo": True, "physical_action": False}}
            # No blocking wait inside a network-thread callback.
            state["response_message"] = client.publish("v1/gateway/rpc", json.dumps(response), qos=1)
            log("RPC_RESPONSE_QUEUED", device=device, request_id=request_id)
        state["received"].set()
    except (ValueError, TypeError, AttributeError):
        log("MALFORMED_RPC_REJECTED")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ignore-response", action="store_true", help="Exercise the server timeout path")
    args = parser.parse_args()
    client = None
    registered = []
    result = 0
    try:
        config = load_config("P03_GATEWAY_TOKEN")
        extra = {"received": threading.Event(), "subscribed": threading.Event(), "subscribed_ok": False,
                 "ignore_response": args.ignore_response, "response_message": None}
        client, state = open_client(config, on_message=on_message, extra_state=extra)
        client.on_subscribe = on_subscribe
        client.subscribe("v1/gateway/rpc", qos=1)
        if not state["subscribed"].wait(config["timeout"]) or not state["subscribed_ok"]:
            raise TimeoutError("RPC subscription not acknowledged")
        for node in NODES:
            publish_checked(client, "v1/gateway/connect", {"device": node, "type": "IOT261_P03_TEST_PROFILE"}, config["timeout"])
            registered.append(node)
        log("RPC_READY", method="p03Echo", wait_seconds=config["rpc_wait"])
        if not state["received"].wait(config["rpc_wait"]):
            raise TimeoutError("No matching RPC received")
        response = state["response_message"]
        if response is not None:
            response.wait_for_publish(timeout=config["timeout"])
            if not response.is_published():
                raise TimeoutError("RPC response PUBACK missing")
            log("RPC_RESPONSE_PUBACK")
        log("SERVER_RPC_RESULT_VERIFICATION_REQUIRED")
    except (OSError, ValueError, RuntimeError) as error:
        report_error(error)
        result = 1
    finally:
        if client is not None:
            for node in registered:
                try:
                    publish_checked(client, "v1/gateway/disconnect", {"device": node}, config["timeout"])
                except (OSError, ValueError, RuntimeError) as error:
                    report_error(error)
                    result = 1
            close_client(client)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
