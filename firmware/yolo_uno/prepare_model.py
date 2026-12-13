"""Fetch only Khang's pinned model and normalization constants for the demo."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

REVISION = "08323205e7d0564c1893396d96ccdde187fb1f29"
URL = ("https://raw.githubusercontent.com/Thai-Khang-CE/esp32-freertos-tinyml-monitor/"
       f"{REVISION}/src/dht_anomaly_model.h")
SHA256 = "7430b7057996f45d30be3cedb9bab473a5353f497f38d5396e6c5ed836bbb919"
HEADER = Path(__file__).parent / "include/dht_anomaly_model.local.h"


def prepare():
    if HEADER.exists():
        data = HEADER.read_bytes()
    else:
        with urlopen(URL, timeout=20) as response:
            data = response.read(32000)
    data = data.replace(b"\r\n", b"\n")
    if sha256(data).hexdigest() != SHA256:
        raise ValueError("Unexpected model header. Check the source before replacing the local file.")
    if not HEADER.exists():
        HEADER.write_bytes(data)
    print(f"Verified DHT20 model header from {REVISION[:7]}")


if __name__ == "__main__":
    prepare()
