# IoT Assignment — HK261

## Full demo on YoloUNO

Build the main firmware from `firmware/yolo_uno/src/main.cpp` with the default PlatformIO environment, **yolo_uno**. Arduino calls `setup()` and `loop()` from its FreeRTOS task. The previous `demo_freertos` name is an alias for the same build. Use the shared CoreIOT tenant for this demo. A07 runs separately.

### Setup on Windows

Use a private Wi-Fi network that allows the PC, phone and board to reach each other. In phyphox open **Acceleration (without g)**, enable remote access and disable timed runs. Keep the app open. Check for `acc_time`, `accX`, `accY` and `accZ` in the response from `/get?acc_time&accX&accY&accZ` during measurement.

Run these commands from the repository root. They preserve existing local settings.

```powershell
$fw = "firmware/yolo_uno"
$pio = "$HOME\.platformio\penv\Scripts\pio.exe"
if (!(Test-Path $pio)) { $pio = "pio" }
if (!(Test-Path gateway/.venv/Scripts/python.exe)) { py -3.12 -m venv gateway/.venv }
$python = ".\gateway\.venv\Scripts\python.exe"
& $python -m pip install -r gateway/requirements.txt
& $python "$fw/prepare_model.py"
if (!(Test-Path gateway/config.local.toml)) { Copy-Item gateway/config.example.toml gateway/config.local.toml }
foreach ($part in "e04", "e05", "e06") {
    $file = "$fw/include/${part}_config"
    if (!(Test-Path "$file.local.h")) { Copy-Item "$file.example.h" "$file.local.h" }
}
```

Fill in the ignored local files off camera.

| File | Settings |
| --- | --- |
| `gateway/config.local.toml` | Bind to `0.0.0.0` on the demo LAN, port 8088. Set a random URL-safe `board.token` (16–128 characters) and the phone HTTP address in `phyphox.url`. Enable CoreIOT with host `app.coreiot.io`, TLS on, port 8883 and the token of the approved **Is gateway** entity. |
| `e04_config.local.h` | Enter Wi-Fi, verified I²C pins, LED pin and LED polarity for the actual board. |
| `e05_config.local.h` | Enter the PC LAN IP without a URL scheme, port 8088, `desk-board` and the matching board token. Keep the CoreIOT token on the PC. |
| `e06_config.local.h` | Use an OTA login, a separate password of at least 16 characters and version `demo-v1`. |

### Run and record

```powershell
& $pio run -d $fw -e yolo_uno
& $pio device list
# Check the board, port, pins and 8 MB partition layout before uploading.
& $pio run -d $fw -e yolo_uno -t upload
& $pio device monitor -b 115200
# In another terminal at the repository root
.\gateway\.venv\Scripts\python.exe -m gateway --config gateway/config.local.toml
```

1. Check Serial for the board IP, DHT20, TinyML arena and scores. Compare readings and inference time on the board page and [PC dashboard](http://127.0.0.1:8088/). Check the LED from both pages. If no data arrives, check sensor status, LAN address, inbound TCP 8088 on the private network and the shared board token.
2. Start the phone and keep it still for calibration. Move it, then stop moving. Record the axes, motion transitions and event log. Stop and restart measurement from the PC.
3. Open the existing [21-widget dashboard](https://app.coreiot.io/dashboards/6df991a0-f3f7-11f1-bf78-4164591af315) on the team tenant. Skip the import. Verify that the Gateway registers `desk-board` under `IoT261 Board` and `desk-phone` under `IoT261 Phone`. Confirm the YoloUNO and Smartphone aliases each resolve to the intended device. Check the controls and terminals before sending commands.
4. Run `setLed true` and `setLed false` in the Board terminal, then `setMeasuring true` and `setMeasuring false` in the Phone terminal. Check each RPC reply, Gateway log, reported state and physical device. Check the four buttons separately.
5. Verify the Board profile routes to C03 and check the C04 recipient. Follow [C05](#c05-dht20-integration-runbook) to record the two alarms, inbox messages and clearing. Preserve the phone route and tenant root.
6. For OTA, change the version to `demo-v2` and rebuild **yolo_uno** without USB upload. On the board's `/ota` page select `firmware/yolo_uno/.pio/build/yolo_uno/firmware.bin`. Verify the new version after reboot and repeat the DHT20, inference, LED and Gateway checks. Keep a USB recovery build available.

### TinyML and FreeRTOS

Khang's [model and normalization constants](https://github.com/Thai-Khang-CE/esp32-freertos-tinyml-monitor/blob/08323205e7d0564c1893396d96ccdde187fb1f29/src/dht_anomaly_model.h) come from commit `0832320`. The assignment branches only had a library probe. The preparation script verifies the original header by SHA-256 and caches it locally. Later builds can reuse it offline. Training data and accuracy metrics are unavailable.

The DHT20 task reads every five seconds. A one-sample FreeRTOS queue passes readings to the TinyML task. A second queue supplies the latest result to the web dashboard and the Gateway client. The Wi-Fi task manages connection and retry, and the Gateway task sends telemetry and handles commands. The Web/OTA task owns the shared HTTP server and reboot handling. The default firmware's Arduino loop task sleeps while the application tasks run. The web and Gateway LED controls share a mutex. Gateway command acknowledgements check that the LED still matches the requested state. Three int8 dense layers use per-channel weight scales and single rounding. A logistic score of at least 0.5 shows **Anomaly**. The C03 thresholds are independent.

On startup the board checks two internal inputs against LiteRT results within one output step (1/256). Neither sample is published. A failed check disables inference and leaves raw reporting available. Look for errors on Serial. The Gateway forwards `anomaly_score` and `inference_us` together when available. E05 and E06 builds can still send the three required fields.

## Original setup and component notes

This is the shared repository for the HCMUT Internet of Things assignment. Phase 02B set up the PlatformIO layout, optional libraries, and compile/link probes. Use the `serial_smoke` environment for the Serial check. Importing a library alone does not establish a rubric claim or verify a feature on hardware. P03 and P05 are tracked separately.

The PC Gateway receives data from YoloUNO and phyphox, hosts a local control dashboard, detects motion, and connects to CoreIOT through the MQTT Gateway API.

## System architecture

The system uses one YoloUNO ESP32-S3 with an I²C DHT20 sensor and an LED, a smartphone running phyphox as an independent sensor node, a PC Gateway, and CoreIOT. A07 runs separately. ESP-NOW would require a second board and team approval. The PC Gateway collects data from both nodes and routes commands to YoloUNO. Confirm GPIO assignments and tenant settings before deployment.

## Repository layout

```text
firmware/yolo_uno/
  boards/yolo_uno.json    ESP32-S3 Serial build profile
  include/               Firmware declarations and configuration
  lib/                   Six optional vendored libraries + library_inventory.json
  src/main.cpp           Main FreeRTOS firmware entry point
  test/serial_boot/      Phase 00 serial heartbeat
  test/                  Firmware compile/link probes, never upload
  library_deps.ini       Exact optional registry pins
  platformio.ini         Main firmware and compatibility environments
gateway/
  config.example.toml    Example configuration
  requirements.txt       Paho MQTT dependency for CoreIOT
  ui/                    PC dashboard and event history
tests/test_gateway.py   HTTP, simulated MQTT, and motion model tests
tests/test_dashboard.js Dashboard command state tests
coreiot/                 Sanitized configuration artifacts later
README.md                Shared setup guide
```

Khang works on firmware and hardware, Viet works on the PC Gateway and AI, and Dat works on CoreIOT, QA, and report assembly. Use the tracker to confirm task ownership. Organize directories by component. Add root-level directories such as `contracts/`, `shared/`, and `scripts/` when they have content. Keep embedded probes in firmware `test/` and system and cloud integration tests, including the P03 probes, in root `tests/`. Phase documents and evidence are kept outside this repository in `../Development_Docs/`.

## Requirements and verification status

- Git, Python 3.12 or newer, and PlatformIO Core. The setup was checked with PlatformIO Core 6.1.19. VS Code is optional.
- The ESP32 platform is pinned to `platformio/espressif32@6.12.0` with Arduino ESP32 2.0.17. The default firmware uses the pinned TinyML library. Optional probe dependencies are listed below.
- Board profile settings include a 240 MHz ESP32-S3, 80 MHz QIO, an 8 MB flash layout, native USB CDC, and PSRAM disabled. The framework's `esp32s3` variant supports Serial. Confirm the YoloUNO pin map before wiring the sensor or LED.
- The current board profile replaced the old ATOMS3 variant. The [OhStem PlatformIO example](https://wiki.ohstem.vn/orc_bot/arduino_platformio/cau_hinh_project) uses an 8 MB layout, and the [product page](https://ohstem.vn/san-pham/yolo-uno/) gives different flash specifications. Check the physical module and flash capacity before uploading.
- Use a data-capable USB-C cable. Confirm the actual serial port before uploading.

## Clone and set up PlatformIO

```powershell
git clone https://github.com/tonghuudat159-ship-it/IOT_Assignment.git
cd IOT_Assignment
```

Use your existing PlatformIO installation. In VS Code, install **PlatformIO IDE** from the PlatformIO publisher and use Open Project to open `firmware/yolo_uno`. If `pio` is missing from PATH, use the PlatformIO terminal or the existing executable.

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe" --version
```

If you need PlatformIO, install the CLI in a Python 3.12 virtual environment.

```powershell
py -3.12 -m venv .venv-pio
.\.venv-pio\Scripts\python.exe -m pip install platformio==6.1.19
.\.venv-pio\Scripts\pio.exe run -d firmware/yolo_uno -e serial_smoke
```

Git ignores the `.venv-pio/` environment. Keep Python environments out of commits.

## Serial heartbeat check

Use the `serial_smoke` environment to check USB and Serial independently. Use the [main firmware steps](#full-demo-on-yolouno) to run the integrated application.

```powershell
pio run -d firmware/yolo_uno -e serial_smoke
pio device list
```

Before flashing, unplug and reconnect the board to identify its COM port. Check the board revision and flash size. Coordinate with whoever is using the board because uploading replaces the current firmware. Select the board's port and replace `COMx` with that value.

```powershell
pio run -d firmware/yolo_uno -e serial_smoke -t upload --upload-port COMx
pio device monitor --port COMx --baud 115200
```

If the board fails to enter the bootloader, hold BOOT, press and release RESET, then release BOOT and retry the upload. Check whether the port changed. Open the monitor and press RESET to see the expected output.

```text
[BOOT] IoT Assignment Phase 00 baseline
[BASELINE] Target: YoloUNO ESP32-S3; serial smoke test
[HEARTBEAT] baseline running
```

Expect one heartbeat every five seconds. `setup()` waits up to two seconds for Serial, so a monitor opened later may miss the boot message. This probe only uses Serial.

## E01, E04, and E05 DHT20, web, and Gateway firmware

The standalone `e05_gateway` build combines DHT20 sampling every five seconds with the YoloUNO web endpoints `/`, `GET /api/status`, and `POST /api/led`. The board sends temperature, humidity, and LED state to the PC Gateway, polls for `setLed` commands, and acknowledges them. The web server and Gateway share the same sensor and LED objects. Both dashboards show °C and % RH. Use `e01_dht20_live` to check DHT20 and LED behavior over Serial, `e04_web` for the web interface, and `serial_smoke` for the standalone heartbeat.

Copy `firmware/yolo_uno/include/e01_dht20_pins.example.h`, `e04_config.example.h`, and `e05_config.example.h` to matching `.local.h` files. Enter the verified I²C1 and LED GPIOs, Wi-Fi settings, Gateway LAN IP, and bearer token. Git ignores these local files. The [OhStem DHT20 module](https://docs.ohstem.vn/en/latest/module/cam-bien/dht20.html) uses 3.3 V I²C, and the [YoloUNO example](https://docs.ohstem.vn/en/latest/yolo_uno/smart_home_uno/dht20.html) uses I2C1. Verify the actual GPIO numbers before wiring.

```powershell
pio run -d firmware/yolo_uno -e e01_dht20_live
pio run -d firmware/yolo_uno -e e04_web
pio run -d firmware/yolo_uno -e e05_gateway
```

Check the board's flash and pin assignments before uploading. On the PC, open `http://<board-ip>/` for temperature, humidity, and LED state, and open `http://127.0.0.1:8088/` for the Gateway. E05 sends JSON such as `{"temperature_c":26.4,"humidity_pct":58.2,"led_on":false}` to the P04 endpoint and skips invalid DHT20 samples. The board polls for commands every 0.5 seconds, sends telemetry every two seconds, and retries failed acknowledgements. Verify board-to-PC communication and LED control on hardware.

The HTTP client follows the timeout, authorization, and connection cleanup examples in [the earlier project's HTTP client](https://github.com/Thai-Khang-CE/esp32-freertos-tinyml-monitor/blob/08323205e7d0564c1893396d96ccdde187fb1f29/src/ce_http_client.cpp). It uses the P04 endpoints and command format with DHT20 telemetry. On Windows, `HttpClient.h` from ArduinoHttpClient and `HTTPClient.h` from ESP32 differ only in capitalization. The E05 environment uses `lib_ignore = ArduinoHttpClient` to select the ESP32 library.

## E06 Wi-Fi firmware updates from the YoloUNO web interface

The `e06_web_ota` environment combines DHT20, the board dashboard, and Gateway support with an update page at `http://<board-ip>/ota`. From a PC on the same LAN, open the page, sign in with the OTA account, and select the PlatformIO `firmware.bin` file. The board writes the image to the other OTA slot, returns a result, and reboots after two seconds. Both `/ota` and `GET /api/ota/status` show the running version, detected flash capacity, and slot size. The board dashboard links to **Firmware update**. Install the first OTA-capable firmware over USB. Subsequent updates go directly from the browser to the board over Wi-Fi.

The board profile uses Arduino-ESP32's `default_8MB.csv`, with two `0x330000`-byte (3,342,336-byte) slots, `ota_0` and `ota_1`, and an `otadata` partition. E06 checks that both slots fit within the detected flash, verifies the upload size and byte count, and checks the result of `Update.end()`. The original E06 compile/link check produced an 820,416-byte image before hardware testing. The [ESP32-S3 datasheet](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf) lists several flash variants, and [OhStem's YoloUNO guide](https://wiki.ohstem.vn/yolo_uno/yolo_uno_khoi_lenh/gioi_thieu_yolo_uno) lists 16 MB. Check the physical module and use `esptool flash_id` before the initial USB flash. Boards with less than 8 MB need a different board profile and partition layout.

Copy `e06_config.example.h` to `firmware/yolo_uno/include/e06_config.local.h`. Set the username, a unique password of at least 16 characters, and `E06_FIRMWARE_VERSION`. Keep the local file out of Git. The browser uses Basic authentication over HTTP, so use a controlled demo LAN and keep the OTA port off the Internet. The upload endpoint requires a same-origin request from the OTA page. Invalid files, oversized or incomplete uploads, and flash errors leave the current firmware running.

```powershell
# 1. Check the flash, I²C and LED pins, and the e04/e05/e06 local configuration.
pio run -d firmware/yolo_uno -e e06_web_ota
pio run -d firmware/yolo_uno -e e06_web_ota -t upload --upload-port COMx
pio device monitor --port COMx --baud 115200

# 2. Change E06_FIRMWARE_VERSION from e06-v1 to e06-v2 and rebuild.
pio run -d firmware/yolo_uno -e e06_web_ota
# Open http://<board-ip>/ota and select firmware/yolo_uno/.pio/build/e06_web_ota/firmware.bin.
```

After OTA, reopen `/ota` and confirm version v2. Check the board dashboard, DHT20, LED, and Gateway again. Keep the Serial log, screenshots of both versions, binary size, partition table, and Wi-Fi upload video for A09/T14. If the new version fails to boot, recover over USB with the saved v1 image. E06 uses manual USB recovery. Verify v1 → v2 on hardware before claiming T14.

## Run the PC Gateway

Run these commands from the repository root.

```powershell
py -3.12 -m venv gateway/.venv
.\gateway\.venv\Scripts\python.exe -m pip install -r gateway/requirements.txt
if (!(Test-Path gateway/config.local.toml)) { Copy-Item gateway/config.example.toml gateway/config.local.toml }
.\gateway\.venv\Scripts\python.exe -c "from secrets import token_urlsafe; print(token_urlsafe(24))"
```

Put the generated token in `board.token` in `gateway/config.local.toml` and in the firmware's local configuration. To connect over Wi-Fi, set `server.bind = "0.0.0.0"` and use the PC's LAN IP as the Gateway address in the firmware. The local dashboard is still accessible over loopback. Place the board, phone, and PC on a demo network where they can reach one another.

1. In phyphox, open **Acceleration (without g)**, enable **Allow remote access**, and start the experiment. Copy the HTTP address shown by the app into `phyphox.url`. Leave the phone still for the first 12 windows, about 12 seconds with the example configuration. [phyphox Remote Interface](https://phyphox.org/docs/remote-interface/)
2. For CoreIOT, select a device with **Is gateway** enabled. Fill in the verified broker host, port, Gateway access token, and TLS settings. Match the two device IDs and profile names to the team's CoreIOT setup. Use `coreiot.enabled = false` for PC-only testing. [ThingsBoard Gateway API](https://thingsboard.io/docs/reference/gateway-api/overview/)
3. Start the Gateway from the repository root and open `http://127.0.0.1:8088/`.

```powershell
.\gateway\.venv\Scripts\python.exe -m gateway --config gateway/config.local.toml
.\gateway\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --test tests/test_dashboard.js
```

The local Gateway and Python tests use the standard library. Dashboard tests use Node.js. With CoreIOT enabled, install the Paho MQTT version pinned in `requirements.txt`, which matches the P03 probe. Git ignores the local configuration and default SQLite database.

## P04 Gateway v1 interface

The proposed default IDs are `desk-board` and `desk-phone`. The team reviews the IDs, profiles, GPIO assignments, broker, and widget timeouts before sharing a configuration. The firmware configuration defines the GPIO assignments.

| Direction | Interface | Data or result |
|---|---|---|
| YoloUNO → PC | `POST /api/v1/devices/{board-id}/telemetry` | Example JSON `{"temperature_c":26.4,"humidity_pct":58.2,"led_on":false}`. Valid ranges are −40 to 80 °C and 0 to 100% RH. HTTP 202 returns the PC timestamp `ts` in Unix milliseconds. |
| PC → YoloUNO | The board calls `GET /api/v1/devices/{board-id}/commands/next` | HTTP 204 means no command is queued. HTTP 200 returns `{"id":"…","method":"setLed","params":{"enabled":true}}`. The recommended poll interval is 250–500 ms. |
| YoloUNO → PC | `POST /api/v1/devices/{board-id}/commands/{id}/ack` | Return `{"ok":true,"led_on":true}` after applying the requested state or `{"ok":false}` if it fails. Polls can return the same ID until the board acknowledges it or it expires. Repeating the same ID and state should be safe. |
| CoreIOT → desk-phone | Two-way RPC `setMeasuring` | Send boolean `true` to start or `false` to stop. The Gateway calls [phyphox](https://phyphox.org/docs/remote-interface/) via `/control?cmd=start` or `/control?cmd=stop` and checks `/get` for the requested measuring state. The reply includes `success` and either `measuring` plus `duration_ms` or an error. |
| PC → phyphox | `GET /get?acc_time&accX&accY&accZ` | Read the latest sample from each buffer while the experiment is running. `acc_x`, `acc_y`, and `acc_z` are in m/s². `phone_elapsed_s` is experiment-relative time. The PC sets the cloud timestamp. |
| PC → CoreIOT | QoS 1, `v1/gateway/connect`, `v1/gateway/telemetry`, `v1/gateway/disconnect` | The Gateway sends `device` and `type` when it receives fresh data and disconnects nodes that time out. Telemetry is grouped by ID as `{"desk-board":[{"ts":…,"values":{…}}],"desk-phone":[…]}`. |
| CoreIOT ↔ PC | Two-way `v1/gateway/rpc` | The widget sends `setLed` with a boolean or an object containing `enabled`. The Gateway matches the original `device` and `id`. After acknowledgement, it returns `{"success":true,"led_on":true,"duration_ms":…}` or an error such as `{"success":false,"error":"device_timeout"}`. |

Board routes require `Authorization: Bearer <board.token>`. POST requests use `Content-Type: application/json`. HTTP 401 indicates missing or invalid authentication, 400 an invalid body, 404 an unknown ID, and 409 an expired command or mismatched acknowledgement. The default command timeout is five seconds. Set the widget timeout to at least ten seconds. Commands set an absolute LED state, so retrying the same ID is safe.

The Gateway measures latency from queueing a command to receiving its acknowledgement. The configured ID and profile identify each node. The Gateway connects a node when it receives fresh data and disconnects it after `offline_timeout` (six seconds by default). New data reconnects the node. After MQTT reconnects, the Gateway announces nodes that still have fresh samples. The in-memory upload queue holds up to 1,000 samples. Samples from offline nodes wait for recovery while online nodes continue publishing. Retries keep the original timestamps. The dropped counter tracks overflow. Verify node status and chart data on the CoreIOT tenant.

## C01: CoreIOT profiles and provisional device mapping

C01 is **partial; peer review is pending**. On 7 December 2026, we created and reopened two profiles in the assignment CoreIOT tenant: `IoT261 Board` and `IoT261 Phone`. Their native exports are in `coreiot/device_profiles/`. Both use `DEFAULT` transport, disabled standalone provisioning, and no custom alarms, dashboard or rule chain. The tenant default and P03 profiles were preserved.

`coreiot/devices/provisioning_manifest.json` records the provisional mapping from [P04 PR #54](https://github.com/tonghuudat159-ship-it/IOT_Assignment/pull/54), pinned to `36d4b72a85b761183efdc3c3b0a956cbcf608748`. Dat authorized using this proposal temporarily; team approval is still pending. This file is a team-maintained handoff manifest, not an importable CoreIOT export.

| Component | Proposed device name | Saved profile | Registration |
|---|---|---|---|
| YoloUNO ESP32-S3 | `desk-board` | `IoT261 Board` | Pending Gateway registration |
| Smartphone / phyphox | `desk-phone` | `IoT261 Phone` | Pending Gateway registration |
| PC Gateway | Pending Viet's configuration | Pending | Not created in C01 |

P04 connects downstream identities using `v1/gateway/connect`, with `device` set to the device name and `type` set to its profile name. Viet must configure the real Gateway, its access token, TLS connection and server-side registration checks in G02/G03. Avoid manually creating duplicate downstream devices. The Gateway token is the MQTT username and belongs only in ignored local configuration. Keep certificate verification enabled. These profile exports contain no credentials.

The [CoreIOT catalog](https://app.coreiot.io/solutionTemplates) showed 18 solution templates on 12 December 2026. The closest options would provision a separate application with its own devices, data keys, and alarms.

| Template | Why it does not fit C01 |
| --- | --- |
| Classroom air | Creates three room sensors and alarms for CO₂ and fine dust. Temperature and humidity are only part of its schema. |
| Cold storage | Creates freezer and chiller devices and an energy meter. Its alarms use cold-room temperature ranges and door state. |
| Weather station | Adds wind, rain, UV, and other weather measurements, plus simulated data. Its alarm rules include wind, heat, and UV. |
| Smart home, Smart office, and Smart garden | Add separate demo devices, simulated data or controls for other equipment. Smart home uses shared-attribute controls, while the assignment uses `setLed` RPC. |

ThingsBoard's [Temperature & Humidity sensors template](https://thingsboard.io/iot-hub/solution-templates/temperature-sensors/) is closer to the measurements, but it was absent from the CoreIOT catalog. The documented [IoT Hub install workflow](https://thingsboard.io/docs/iot-hub/user-guides/solution-templates/) uses the ThingsBoard IoT Hub catalog. I found no supported full-solution import path for that template in this CoreIOT tenant. It also provisions demo devices and a low-humidity alarm. The project needs to retain `desk-board`, `desk-phone`, `temperature_c`, `humidity_pct`, and the existing high-temperature and high-humidity behavior.

C01 solution-template application remains open. The existing Board and Phone profile exports and the [C06 setup package](https://github.com/tonghuudat159-ship-it/IOT_Assignment/blob/feat/dat-c06-coreiot-package/README.md#c06-coreiot-setup-package) are available for setup. Production registration still needs the team Gateway credentials and device checks.

Validate the checked-in artifacts offline with Python 3.10 or later:

```powershell
python tests/coreiot/validate_c01_configs.py
```

The validator checks JSON structure, mappings, profile settings, safe paths and nonempty credential fields. It does not contact CoreIOT. For a fresh tenant, inspect its existing profiles first, then use the native device-profile import action for the two profile JSON files if available; otherwise recreate the exported fields through the UI. Reopen and export each profile to confirm the result. Restore/import execution has not been tested. Never import the handoff manifest as a platform template.

Before/after exports, screenshots, test records, restore instructions and the handoff are stored outside Git at `Development_Docs/03_C01_CoreIOT_Devices_Templates/` in Dat's assignment workspace. This local path is not a shared evidence link; arrange an agreed sharing location for peer review. Git merge or revert does not apply or roll back cloud changes. Only the two new profiles were created; existing devices, dashboards, assets and P03 resources were preserved. This C01 section describes the current cloud preparation; the earlier baseline section describes Phase 00.


### C01 DHT20 review update

The branch includes the DHT20 Gateway adapter, optional TinyML fields and phone controls. Both device profiles are unchanged. Review and live registration remain pending.

## Demo and evidence collection

| Criterion | What to record | Evidence for the report |
|---|---|---|
| E03 / G03 | Disable timed runs in phyphox. Use Start measurement and Stop measurement on the PC, then repeat through CoreIOT. A paused phone reports `measuring=false` and stays reachable for the next start. | Record the phone screen and Gateway log with the device and RPC ID. |
| T08 | Show data from both nodes in CoreIOT. Use a widget to turn the LED on and off and show the physical LED and RPC result. | Video, both telemetry streams, acknowledgements, and a timeout log with the board disconnected. |
| T09 | Keep the phone still through calibration, move it, then stop. Check `motion_event` and `motion_active` on the cloud dashboard. | Baseline state, learned threshold, event timestamps, and CoreIOT records. The model uses RMS over five samples and median/MAD learned from 12 baseline windows. |
| T10 | Show the DHT20 readings and control the LED from the PC. | Record readings, LED and Gateway acknowledgement. |
| T15 | Open the CoreIOT Gateway and match both nodes by ID and timestamp. Stop one node until it times out, leave the Gateway running, then restore data. Repeat after reconnecting MQTT. | Tenant status and data before and after recovery, plus Gateway connect/disconnect logs. |
| N06 (optional) | Trigger a phone event, restart the Gateway, check that history remains, and export the CSV. | Video of detection and persisted history, plus the exported CSV. |

Repeat each hardware test at least three times for the report. Use `duration_ms` for command latency and record the network conditions and measurement endpoints. Label simulated MQTT and live hardware/CoreIOT footage clearly. Keep credentials out of recordings.

## C02: DHT20 monitoring and control dashboard

On 13 December 2026 we backed up the 13-widget [cloud dashboard](https://app.coreiot.io/dashboards/6df991a0-f3f7-11f1-bf78-4164591af315) and used **Dashboard details → Upload new version** to update it in place. All 13 original widget IDs and both aliases were preserved. The eight additions cover two health cards, phone start and stop, a phone RPC terminal, measurement state, the TinyML score and inference time. After reload, all 21 widgets fit without overlapping at widths of 598 and 1366 pixels. The [checked-in JSON](coreiot/dashboards/monitoring_control_dashboard.json) is the native export downloaded after the update.

A native export of the previous light configuration was saved before changes. Direct editing left copied humidity widgets outside the grid and native dragging did not resolve their positions. That editor draft is retained at the previous dashboard ID `9e030b00-f30d-11f1-8f3c-9d5fb269b645`, named `Archive — C02 DHT20 editor draft (2026-12-09)`. It is not the active dashboard or a clean rollback copy. The validated configuration was imported as the replacement above. The two older P03/lab dashboards were not edited. Use the new active URL for integration and review.

No production readings or physical LED actions were verified. The cards display no data, health remains Unknown, and controls show that no target is configured. These are expected incomplete states; deployment does not establish C02/T11 acceptance.

The name filters are provisional. Bind the aliases to the exact devices before sending RPC. The terminals show only their own commands.

Validate with `python tests/coreiot/validate_c02_dashboard.py` (Python 3.10+). It checks DHT20 units, active data sources, aliases, two-way boolean requests and layout geometry offline. It preserves native widget structure and unused static-card metadata; there is no generated live source. Offline PASS does not mean cloud or hardware PASS.

For a clean tenant, follow the C06 setup steps below. For an existing dashboard, export a backup first and use **Upload new version** on the intended dashboard. To roll back the team dashboard, use the 13-widget backup from this update and verify the original ID after reload. The export contains no devices or credentials. Git changes have no effect on the tenant.

C01 PR #55 is updated separately for the same mapping. C01 solution-template acceptance, production registration, live/physical evidence, peer review and agreed evidence sharing remain pending. Local records are under `Development_Docs/04_C02_CoreIOT_Dashboard/`; see `DHT20_Cloud_Deployment.md` and the DHT20 revision note before older phase records.

### C02 device health configuration

The C06 configuration added a YoloUNO health card and a Phone health card. Each reads the CoreIOT Device State `active` attribute for its device alias. A missing status displays Unknown. The cards show activity separately from the DHT20 and acceleration readings. [Device State attribute reference](https://thingsboard.io/docs/user-guide/connectivity-status/)

At verification time the tenant had only lab and P03 test devices. The shared dashboard has no production RPC target until the Gateway registers both nodes. Keep the test devices separate from the demo.

## Optional libraries and compatibility builds

The PlatformIO layout and selected dependencies were adapted from [Khang's firmware](https://github.com/Thai-Khang-CE/esp32-freertos-tinyml-monitor/tree/08323205e7d0564c1893396d96ccdde187fb1f29) at commit `08323205e7d0564c1893396d96ccdde187fb1f29`. Phase 02B reused the structure and library choices. See `lib/library_inventory.json` and each package's license for provenance, versions, and licensing.

| Library | Prepared version / method | License | Status |
|---|---|---|---|
| ArduinoJson |6.21.5 local|MIT|Network probe, inactive baseline|
| ArduinoHttpClient |0.5.0 local|Apache-2.0|Chosen to satisfy SDK constraint instead of reference0.6.1|
| DHT20 |0.2.2 local|MIT|Peripheral probe, no sensor initialization|
| TBPubSubClient |2.9.3 local|MIT|Single PubSubClient.h provider; replaces reference2.8|
| ThingsBoard |0.12.2 upstream local|MIT|Optional SDK; no production CoreIOT contract implied|
| ElegantOTA |3.1.7 local|AGPL-3.0|Sync/async probes; no OTA service|
| Adafruit NeoPixel |1.15.1 registry|LGPL-3.0|Optional peripheral probe, no LED initialization|
| ESPAsyncWebServer + AsyncTCP |3.7.3 +3.3.7 registry|LGPL-3.0|Only async probe|
| TensorFlowLite_ESP32 |1.0.0 registry|Apache-2.0|Candidate only: header probe compiled, full build/link fails on Windows CreateProcess; not ready for integration|
| LCD |Not imported|License missing|BLOCKED; exact upstream found without redistribution grant|

The framework already provides WiFi, WebServer, Update, Wire, and FreeRTOS. The pins in `library_deps.ini` apply only to the matching environments. The vendored SDK and ElegantOTA dependency metadata avoids obsolete registry names, duplicate providers, and unpinned transitive installs. Use the local PubSubClient and ArduinoJson packages.

Running `pio run -d firmware/yolo_uno` builds the integrated `yolo_uno` application. The following compatibility probes only compile and link.

```powershell
pio run -d firmware/yolo_uno -e serial_smoke -j 2
pio run -d firmware/yolo_uno -e compat_network -e compat_peripherals -e compat_ota_sync -e compat_ota_async -j 2
pio run -d firmware/yolo_uno -e compat_tinyml -j 1
```

The source filter with `src_dir=.` selects one entry point, either `src/main.cpp` or a test group. `compat_network` uses deep dependency discovery for conditional SDK includes. The probes reference APIs behind a volatile false guard, leaving networking, sensors, OTA, and inference inactive. The baseline, network, peripherals, and synchronous and asynchronous OTA probes compiled and linked. The optional TFLite 1.0.0 dependency resolved and the header probe compiled, but Windows GCC failed with a CreateProcess error on C sources during the full library build. See the external Phase 02B notes for LCD and TFLite limitations. The default firmware uses the integration described above.

Before adding a library, identify the task it supports and check its upstream source, version, license, transitive dependencies, and possible duplicate headers. Pin the dependency, run a focused compile/link probe, and enable it in the reviewed implementation that needs it. Preserve license notices when using or distributing the library. Confirm the P04 schema, IDs, errors, and timeouts before integration.

## Run the P03 technical spike

Use the probes in `tests/spikes/p03_coreiot/` with test entities prefixed `IOT261_P03_TEST_`. Run the commands from the repository root.

```powershell
py -3.12 -m venv tests/spikes/p03_coreiot/.venv
.\tests\spikes\p03_coreiot\.venv\Scripts\python.exe -m pip install -r tests/spikes/p03_coreiot/requirements.txt
Copy-Item tests/spikes/p03_coreiot/.env.example tests/spikes/p03_coreiot/.env
```

Enter the verified endpoint and test device or Gateway credentials in the ignored `.env` file. TLS and certificate verification are enabled by default. Leaving the CA field blank uses the system trust store. Confirm the test profile and entities, then run each probe separately.

```powershell
.\tests\spikes\p03_coreiot\.venv\Scripts\python.exe tests/spikes/p03_coreiot/mqtt_device_probe.py --value 25
.\tests\spikes\p03_coreiot\.venv\Scripts\python.exe tests/spikes/p03_coreiot/gateway_telemetry_probe.py
.\tests\spikes\p03_coreiot\.venv\Scripts\python.exe tests/spikes/p03_coreiot/gateway_rpc_probe.py
```

When the RPC probe prints `RPC_READY`, send `p03Echo` from the test widget to `IOT261_P03_TEST_NODE_A`. Use `--ignore-response` to skip the reply and disconnect while testing timeouts. Exit code 0 confirms the probe's protocol checks. Verify telemetry or RPC results in CoreIOT when `SERVER_VERIFICATION_REQUIRED` appears. Run one Gateway probe at a time per credential. The feasibility matrix and evidence are outside the repository in `../Development_Docs/01_P03_CoreIOT_Feasibility/`.

## Coding conventions

- Prefer simple, readable code with one responsibility per module. Use English identifiers and brief English comments that explain why. Use four spaces, UTF-8, and LF.
- Prefer explicit calls, `constexpr`, `const`, `enum class`, and typed configuration. Use preprocessing for framework or platform needs and include guards. Avoid function-like macros and macros that call tasks or register modules.
- Show initialization order in the entry point. Give each task a named entry function, clear dependencies, and an explicit creation call. Create tasks outside constructors and synchronize shared data.
- Include dependencies directly and keep mutable globals to a minimum. Avoid catch-all headers, circular dependencies, and including `.cpp` files. Shared modules should be independent of member-specific modules.
- Keep pure algorithms separate from hardware I/O, Wi-Fi, MQTT, CoreIOT, and FreeRTOS. Separate declarations and implementations when it helps readability.
- Remove dead and commented-out code. Avoid nested ternaries, unnecessary design patterns, and placeholders that report success.
- Use a dependency manager and check the source, version, license, and compatibility before reuse. Keep upstream conventions in vendored code.

## Git collaboration and review

Use English in repository documentation, UI labels, commit messages, issues, and pull requests.

Use `main` as the stable baseline. Start a task branch from the latest `main`.

```powershell
git status --short
git fetch origin
git switch -c feat/dat-<task-id>-<short-description> origin/main
```

Replace placeholders and verify the working tree, base branch, dependencies, and GitHub account. Use one branch per task, such as `feat/khang-<task-id>-<short-description>`, `feat/viet-<task-id>-<short-description>`, or `fix/<short-description>`. Confirm dependencies before stacking a branch, and coordinate edits to a teammate's branch. Use commit prefixes such as `chore(setup): ...`, `feat(firmware): ...`, `feat(gateway): ...`, `feat(coreiot): ...`, `test(...): ...`, or `fix(...): ...` and include the task ID in the commit message. Commit under your own identity and preserve shared history. Before opening a PR, review the diff, build, evidence, and credentials. Describe the owner, reviewer, task, objective, changed flows or interfaces, tests, limitations, AI use, and integration requirements in English. Use peer review before merging. Khang uses `Thai-Khang-CE`, and Viet uses `nvviet05`. The team contracts were recorded as v0.1 drafts pending approval.

## Testing, contracts, and secrets

Track tasks, owners, and dependencies on the [team board](https://github.com/users/tonghuudat159-ship-it/projects/1). Confirm approval of production interfaces and C01 acceptance with the team. Full contracts and evidence are outside the repository in `Development_Docs`. Share them through a location the team can access.

Choose build, unit, module, contract, integration, and hardware tests as appropriate. Record the expected result, actual result, status, evidence, and limitations. Label mocks, runtime checks, and hardware tests clearly. Store evidence, logs, screenshots, reports, ZIP files, and AI records outside Git. Mark a task done after acceptance, tests, evidence, and review, and make sure the owner can explain the result. Get producer and consumer review for contract changes and version them through P04.

## P05 development and collaboration draft

The Development Contract v0.1 is ready for team review. It covers coding, Git collaboration, testing and evidence, interface reviews, and changes to the contract. The three approvals are pending. Dat prepared `Development_Contracts_v0.1_Review.zip` outside Git, and the team is tracking where to share it in [P05 issue #6](https://github.com/tonghuudat159-ship-it/IOT_Assignment/issues/6).

The [team board](https://github.com/users/tonghuudat159-ship-it/projects/1) tracks Backlog, Ready, In Progress, In Review, Blocked, and Done. The [GitHub issues](https://github.com/tonghuudat159-ship-it/IOT_Assignment/issues) map the 50 tracker tasks to their owners, reviewers, planned dates, dependencies, and acceptance evidence. Keep task allocation and scoring aligned with the tracker. Confirm the phone setup owner with the team. B01 and B02 remain as references to the superseding A03 and A04 tasks. The P03 probes have their own [PR #1](https://github.com/tonghuudat159-ship-it/IOT_Assignment/pull/1).

### Coding and interface review

Use lowerCamelCase for C/C++ functions and locals, PascalCase for types, and snake_case for files. In Python, use snake_case for functions and variables, PascalCase for types, and UPPER_SNAKE_CASE for constants. Use explicit timeouts for network calls and report input, connection, timeout, hardware, and internal failures clearly. Keep existing code formatting unless the task calls for a change.

P04 provides the current Gateway baseline. Viet coordinates interface changes with the producer and consumer. Record the reason, affected modules, compatibility impact, contract version, tests, and integration evidence before updating an interface. Put reviewed technical artifacts under `contracts/` when needed. Keep DHT20 integration pending Viet's Gateway review.

### PRs and acceptance evidence

Document open dependencies and the intended integration order in the PR. Use `Refs #issue` for work that still has open acceptance criteria. Review the changed behavior, interfaces, tests, and evidence with the assigned reviewer before merging. Record team approval separately from implementation status. The proposal to protect `main` still needs team agreement.

Choose tests that match the task. Record the test ID, environment, input, expected and actual results, status, and limitations. Label mock and synthetic results. Keep evidence outside Git and record the source commit, owner, time zone, clock source, and video timestamp where relevant. For acceptance, check the agreed contract, required build and hardware results, secrets, peer review, and AI-assisted work.

## Local configuration and secrets

The Gateway uses `gateway/config.example.toml` as a template with blank credentials. Commit sanitized examples. Keep real settings in ignored `.env`, `*.local.*`, or `secrets.*` files. Keep credentials out of build flags, Serial output, CoreIOT exports, commits, screenshots, and videos. Check `git diff --cached` and `git ls-files` before committing. Review all exports under `coreiot/` before staging them.

## Test scope

The original compatibility builds and their hardware limitations are documented in PR #53. The default build now uses the integrated firmware described above. Gateway tests use local HTTP with simulated MQTT, sensor data, and browser behavior. Hardware and CoreIOT acceptance require a physical YoloUNO, a phone running phyphox, and the live tenant.

## C03 DHT20 thresholds

This RuleChain stores telemetry and checks each DHT20 reading independently. It uses these provisional demo thresholds.

| Telemetry | Create or update | Severity | Clear |
| --- | --- | --- | --- |
| `temperature_c` | ≥ 35 °C | Major | Valid reading < 35 °C |
| `humidity_pct` | ≥ 80 % RH | Minor | Valid reading < 80 % RH |

Missing readings and values outside the sensor range leave the corresponding alarm unchanged. The filters check the values received by the RuleChain. For the isolated direct MQTT test, CoreIOT converted the numeric string `"25"` to the number `25` before evaluation. Keep numeric type validation at the Gateway. Thresholds are evaluated per message without hysteresis.

The saved chain is available at [IoT261 DHT20 Thresholds](https://app.coreiot.io/ruleChains/fb9a9560-f58a-11f1-bf78-4164591af315). The JSON here is its native export. It is a non-root chain and is currently unassigned. When commissioning, confirm the exact Board profile and DHT20 Gateway mapping before routing that profile to the chain. Record the profile's previous rule-chain assignment so it can be restored. The current main Gateway still expects `light_raw`. The DHT20 revision is on Khang's branch at `247d4f1`. See [C04 alarm notifications](#c04-alarm-notifications) for delivery setup.

Run `node --test tests/coreiot/test_c03_rulechain.js` from the repository root. It checks the exported graph, both thresholds, alarm types and severities, and missing or invalid inputs at the rule node.

CoreIOT created the correct Major and Minor alarms when the isolated P03 device published synthetic readings at both boundaries. Repeated high values kept one active alarm per type. Out-of-range and missing inputs left both alarms active, and a separately submitted normal sample cleared both. The debug pane showed incoming telemetry and outgoing alarm creation. A fast replay left both alarms active until a later normal sample, so the test does not establish processing order for rapid updates. Use separate samples and observe each state before sending the next one. The temporary test profile route was restored, the root and restored profile exports match their backups, and no active test alarms remained.

Production acceptance still needs readings from the physical DHT20 through the Gateway.

## C04 alarm notifications

In [CoreIOT Notification Center](https://app.coreiot.io/notification/rules), the enabled rule `IoT261 C04 DHT20 Alarm Created` uses the Alarm trigger and the Alarm created event. Its alarm type filter contains `IoT261 Temperature High` and `IoT261 Humidity High`. It uses `IOT261_P03_TEST_SELF` as its only recipient, with one delivery stage.

The `IoT261 C04 DHT20 Web Alert` template uses the Web channel. Set the subject to `IoT261 C04 | ${alarmType}` and the message to `${alarmOriginatorName} raised ${alarmType} (${alarmSeverity}). Check CoreIOT Alarms for the current status.`

Cloud test on 2026-12-12. The isolated device `IOT261_P03_TEST_DIRECT` sent 35.0 °C and 80.0 % RH over MQTT while its profile was routed through C03. The CoreIOT inbox showed two C04 messages at 12:19:10 (tenant display time), one for the Major temperature alarm and one for the Minor humidity alarm. A second reading of 34.9 °C and 79.9 % RH cleared both alarms. The inbox still showed exactly two C04 messages, and the test profile was restored to its original rule chain.

A physical DHT20 test through the Gateway is still pending. C04 delivery for the Board will begin once the Board profile is routed through C03.

## C05 DHT20 integration runbook

[C05 issue #25](https://github.com/tonghuudat159-ship-it/IOT_Assignment/issues/25) covers the command round trip, alarm handling, and configuration export. The runbook is based on C04 at `c5f2737`, which includes the C03 rule chain at `b29e20c`. The PC Gateway on `main` at `19d2a5c` still requires the original light payload. Wait for Viet to review and integrate the DHT20 change before commissioning.

### Checks on 12 December 2026

| Check | Observed result |
| --- | --- |
| DHT20 telemetry to CoreIOT | A software board posted `temperature_c=26.4`, `humidity_pct=58.2`, and `led_on` over loopback HTTP to Khang's DHT20 Gateway candidate at `247d4f1`. HTTP returned 202. The isolated P03 Gateway forwarded the sample over MQTT, and CoreIOT stored both readings under `IOT261_P03_TEST_NODE_A`. |
| CoreIOT command round trip | The isolated CoreIOT terminal sent `setLed true` and `setLed false`. The Gateway correlated RPC IDs 3 and 4 with distinct board command IDs, the simulated board polled and ACKed both through HTTP, and CoreIOT displayed successful replies for both. Latest telemetry reported `led_on=false` after the OFF request. The terminal sends a quoted JSON argument as a string, which correctly returned `invalid_params` in the first run. Use boolean parameters in that terminal. |
| C03 and C04 alarm handling | Reopened the live evidence from the C04 threshold test. The synthetic 35.0 °C and 80.0% RH sample on `IOT261_P03_TEST_DIRECT` created the Major temperature and Minor humidity alarms and delivered two Web notifications. Both history entries show Cleared after the separate 34.9 °C and 79.9% RH sample. |
| Configuration exports | Downloaded the live Board and Phone profiles, DHT20 dashboard, and C03 rule chain. All four matched their Git copies byte for byte on C01, C02, and C03. The existing C01/C02 validators and five C03 checks passed against these downloads. C04 notification settings are recorded in the C04 section. |

The cloud replay used an existing test Gateway and a simulated board. The production dashboard had empty DHT20 cards and no RPC target, the tenant inventory had no `desk-board` or `desk-phone`, and this workstation found only Bluetooth serial ports. Physical LED and phone control, production DHT20 telemetry, and production alarm delivery are pending. Screenshots, JSON exports, the SHA-256 comparison, and traces are stored with the local C05 evidence outside Git.

### Run the physical demo after G03 and E05 are ready

1. Verify Viet's reviewed Gateway accepts `temperature_c`, `humidity_pct`, and boolean `led_on` from Khang's YoloUNO firmware. Confirm the local Gateway settings, approved CoreIOT Gateway credentials, and the exact downstream device names `desk-board` and `desk-phone` with profiles `IoT261 Board` and `IoT261 Phone`. Configure credentials locally. Export the current profiles, dashboard, and rule chain before editing, and record the Board profile's current rule-chain assignment.
2. Start the Gateway and phyphox. Confirm that both devices connect and that the C02 dashboard shows DHT20 values from the board and acceleration from the phone. Verify the exact Board RPC target, route its profile through C03, and confirm the intended C04 recipient.
3. Send LED ON and OFF through the C02 dashboard. For each request, record the CoreIOT response, Gateway RPC ID, board command ID and HTTP ACK, next reported `led_on` sample, and the visible LED state. Repeat for the phone with `setMeasuring` and record both acknowledgements.
4. Starting below both thresholds, use separate controlled DHT20 readings at or above 35 °C and 80% RH to exercise each alarm. Record the reading, alarm type, severity, and C04 inbox timestamp. Bring both values below their thresholds and verify Cleared in the alarm list without an extra C04 notification.
5. Re-export the final profiles, dashboard, and rule chain. Run the offline validators and record the source SHA and export hashes with the demo traces. Record local and tenant time zones. If a configuration change has to be rolled back, restore the previous profile route and reapply the saved export to the verified entity, then reopen it to check the result.

## C06 CoreIOT setup package

This package uses the DHT20 configuration from C01–C05. CoreIOT's Solution templates page offers catalog installations. The package uses individual CoreIOT exports and setup instructions to recreate the assignment configuration.

| File | Use |
| --- | --- |
| [Board and Phone profiles](coreiot/device_profiles/) | Import the two native device-profile JSON files. |
| [Provisioning manifest](coreiot/devices/provisioning_manifest.json) | Look up downstream device names, profiles, and telemetry keys. |
| [DHT20 rule chain](coreiot/rule_chains/dht20_threshold_rulechain.json) | Import the native C03 rule chain. |
| [Monitoring and control dashboard](coreiot/dashboards/monitoring_control_dashboard.json) | Import the C02 dashboard with Board and Phone device health cards. |
| [DHT20 notification setup](coreiot/notifications/dht20_web_setup.json) | Recreate the C04 Web template and rule using the values in the file. Choose the recipient in the target tenant. |

### Set up a clean tenant

1. Open **Device profiles → + → Import device profile** and import `iot261_board.json` and `iot261_phone.json`. Reuse an existing profile only after checking that its settings match the export.
2. Open **Rule chains → + → Import rule chain** and import the DHT20 thresholds chain. Keep it non-root, then select it as the default rule chain for `IoT261 Board`. Preserve the tenant's existing root and the Phone profile's routing.
3. Configure a Gateway entity with **Is gateway** enabled. After team review, configure its access token locally and use MQTT over TLS. Let the Gateway register `desk-board` with `IoT261 Board` and `desk-phone` with `IoT261 Phone`. Use the names in the manifest to avoid duplicate devices. The Board sends `temperature_c`, `humidity_pct`, and `led_on`. The phone supplies `acc_x`, `acc_y`, and `acc_z`.
4. Use **Dashboards → + → Import dashboard** with the C02 JSON. After the downstream devices have registered, bind the YoloUNO and Smartphone aliases to the exact devices. Target `desk-board` for LED controls and Board diagnostics. Target `desk-phone` for measurement controls and Phone diagnostics. Save the dashboard. [CoreIOT dashboard import guide](https://coreiot.io/docs/tong-quan-ve-dashboard/)
5. In **Notification center**, add the Alarm template with Web delivery and fill its subject and message from the setup JSON. Add one Alarm rule using that template. Select the **Alarm created** event and the two listed alarm types, choose the intended tenant recipient, and enable the rule.
6. To update an existing tenant, export the original assets before editing and record the previous Board profile route, dashboard target, and notification settings. Keep credentials in ignored local Gateway configuration. Use the [C05 runbook](#c05-dht20-integration-runbook) when integration testing resumes.
