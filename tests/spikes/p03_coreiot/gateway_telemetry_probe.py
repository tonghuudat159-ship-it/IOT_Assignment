"""Test candidate Gateway API with two synthetic, isolated device identities."""

from probe_common import close_client, load_config, log, open_client
from probe_common import publish_checked, report_error

NODES = ("IOT261_P03_TEST_NODE_A", "IOT261_P03_TEST_NODE_B")
PROFILE = "IOT261_P03_TEST_PROFILE"


def main():
    client = None
    connected_nodes = []
    result = 0
    try:
        config = load_config("P03_GATEWAY_TOKEN")
        client, state = open_client(config)
        for node in NODES:
            publish_checked(client, "v1/gateway/connect", {"device": node, "type": PROFILE}, config["timeout"])
            connected_nodes.append(node)
        readings = {
            NODES[0]: [{"p03_test_value": 11, "p03_source": "synthetic_node_a"}],
            NODES[1]: [{"p03_test_value": 22, "p03_source": "synthetic_node_b"}],
        }
        publish_checked(client, "v1/gateway/telemetry", readings, config["timeout"])
        attributes = {node: {"p03_probe": True} for node in NODES}
        publish_checked(client, "v1/gateway/attributes", attributes, config["timeout"])
        log("SERVER_VERIFICATION_REQUIRED", devices=list(NODES), physical_devices=False)
    except (OSError, ValueError, RuntimeError) as error:
        report_error(error)
        result = 1
    finally:
        if client is not None:
            for node in connected_nodes:
                try:
                    publish_checked(client, "v1/gateway/disconnect", {"device": node}, config["timeout"])
                except (OSError, ValueError, RuntimeError) as error:
                    report_error(error)
                    result = 1
            close_client(client)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
