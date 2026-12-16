# IoT Assignment — YoloUNO Desk Monitoring

A YoloUNO ESP32-S3 measures temperature and humidity with a DHT20 and controls an LED. A phone running phyphox supplies acceleration. A Python PC Gateway displays both devices locally and connects them to CoreIOT for remote monitoring, control, and alerts. The default firmware runs sensor acquisition, TinyML, Wi-Fi, Gateway, and web/OTA as FreeRTOS tasks.

## What you need

- A YoloUNO, compatible DHT20 and LED wiring, a USB data cable, and a phone with [phyphox](https://phyphox.org/).
- Git, Python 3.12 or newer, and PlatformIO Core. The firmware pins the Espressif platform and inference library in `firmware/yolo_uno`.
- A private demo network. The board and phone need to reach the PC over the LAN. The PC needs access to CoreIOT.
- Access to the team CoreIOT tenant for cloud features. The local board and PC dashboards can also be used with `coreiot.enabled = false`.

## Prepare the demo on Windows

From PowerShell:

```powershell
git clone https://github.com/tonghuudat159-ship-it/IOT_Assignment.git
Set-Location IOT_Assignment

$fw = 'firmware/yolo_uno'
$pio = "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe"
if (!(Test-Path $pio)) { $pio = 'pio' }

if (!(Test-Path gateway/.venv/Scripts/python.exe)) {
    py -3.12 -m venv gateway/.venv
}
$python = '.\gateway\.venv\Scripts\python.exe'
& $python -m pip install -r gateway/requirements.txt
& $python "$fw/prepare_model.py"

if (!(Test-Path gateway/config.local.toml)) {
    Copy-Item gateway/config.example.toml gateway/config.local.toml
}
foreach ($part in 'board_network', 'gateway_connection', 'ota_settings') {
    $file = "$fw/include/$part"
    if (!(Test-Path "$file.local.h")) {
        Copy-Item "$file.example.h" "$file.local.h"
    }
}
```

Already cloned the repository? Start at the variable definitions. Copy values from your existing local settings into the named files below when moving from an older checkout. Keep Wi-Fi credentials, the board bearer token, and the CoreIOT Gateway token in these ignored files. Keep them out of screen recordings.

| Local file | What to enter |
| --- | --- |
| `firmware/yolo_uno/include/board_network.local.h` | Board Wi-Fi SSID and password, verified DHT20 SDA/SCL GPIOs, LED GPIO and LED polarity. The demo board used SDA 11, SCL 12 and an active-high LED on GPIO 48. Check your board and wiring before flashing. [OhStem DHT20 wiring example](https://docs.ohstem.vn/en/latest/yolo_uno/smart_home_uno/dht20.html) |
| `firmware/yolo_uno/include/gateway_connection.local.h` | Set `GATEWAY_HOST` to the PC's IPv4 address on the demo LAN, `GATEWAY_PORT` to `8088`, `GATEWAY_DEVICE_ID` to `desk-board`, and `GATEWAY_DEVICE_TOKEN` to the same random bearer token as `board.token` below. Use the PC's LAN address, which can change when the PC changes Wi-Fi. |
| `firmware/yolo_uno/include/ota_settings.local.h` | Set `OTA_USERNAME`, a unique `OTA_PASSWORD` of at least 16 characters, and `OTA_FIRMWARE_VERSION` to `demo-v1` for the initial flash. |
| `gateway/config.local.toml` | Set `server.bind = "0.0.0.0"` and `server.port = 8088` for LAN access. Set `board.token` to the matching board token (16–128 URL-safe characters). Leave the device IDs and profile names as in the sample. Set `phyphox.url` to the HTTP URL shown by the app. For cloud use, set `coreiot.enabled = true`, the tenant MQTT host and port, TLS, and the token of the approved Gateway device. |

In phyphox open **Acceleration (without g)**, enable **Allow remote access**, disable timed runs if enabled, and start the experiment. From the PC open the address shown by the app and keep the phone still until the Gateway shows **Learned threshold**. The Gateway reads the `acc_time`, `accX`, `accY`, and `accZ` buffers. [phyphox remote interface](https://phyphox.org/docs/remote-interface/)

### Before each test

Use `ipconfig` to find the PC's IPv4 address on the demo LAN, and check the current URL shown by phyphox.

| If this changed | Update | Then |
| --- | --- | --- |
| Board Wi-Fi network or password | `BOARD_WIFI_SSID` and `BOARD_WIFI_PASSWORD` in `firmware/yolo_uno/include/board_network.local.h` | Rebuild `yolo_uno` and flash the board. |
| PC Gateway IPv4 address | `GATEWAY_HOST` in `firmware/yolo_uno/include/gateway_connection.local.h` | Rebuild `yolo_uno` and flash the board. |
| phyphox remote-access URL | `phyphox.url` in `gateway/config.local.toml` | Restart the PC Gateway. The board can keep its current firmware. |

Reuse the existing settings if these values are unchanged.

## Build, flash, and start the Gateway

Close any Serial Monitor already using the board's port. Confirm the detected port with PlatformIO and use your actual port in the commands. The demo machine used `COM5`. Check the flash capacity before the first upload. The configuration uses the Arduino 8 MB layout with two 3,342,336-byte OTA app slots.

```powershell
& $pio device list
& $pio run -d $fw -e yolo_uno
if ($LASTEXITCODE -ne 0) { throw 'Firmware build failed' }
& $pio run -d $fw -e yolo_uno -t upload --upload-port COM5
if ($LASTEXITCODE -ne 0) { throw 'USB upload failed' }
& $pio device monitor --port COM5 --baud 115200
```

In another PowerShell window from the repository root, start the Gateway:

```powershell
.\gateway\.venv\Scripts\python.exe -m gateway --config gateway/config.local.toml
```

Record the board IP printed on Serial, then open `http://<board-ip>/` and the [PC Gateway dashboard](http://127.0.0.1:8088/). Use the board IP for its web interface and OTA page. Use the PC's loopback address to open the PC dashboard.

## Run the full demo

1. **Embedded web and TinyML.** Show current temperature and humidity on the board page. Toggle the physical LED from the board page, and show the score and inference time on the page or on Serial. The reused model and normalization constants are pinned by the model preparation script. Training data and accuracy metrics are unavailable. [Original model source](https://github.com/Thai-Khang-CE/esp32-freertos-tinyml-monitor/blob/08323205e7d0564c1893396d96ccdde187fb1f29/src/dht_anomaly_model.h)
2. **PC Gateway.** Confirm both nodes are online. Test LED on/off and phone start/stop locally. After motion calibration, move the phone and set it down. Check **Motion detected** and **Motion cleared** in the event log and use **Export CSV**. To check persistence, restart the Gateway and look for the previous rows.
3. **CoreIOT Dashboard.** Open the team dashboard and select Realtime. Check recent timestamps under **Latest telemetry** for `desk-board` and `desk-phone`. Temperature, humidity, and acceleration each have a chart. In the Board terminal, run `setLed true` and `setLed false`. In the Phone terminal, run `setMeasuring false` and `setMeasuring true`. Enter plain booleans. Check the RPC reply and the physical state. [Team dashboard](https://app.coreiot.io/dashboards/6df991a0-f3f7-11f1-bf78-4164591af315)
4. **Threshold alerts.** Confirm that `IoT261 Board` routes to the DHT20 threshold rule chain. With an authorized Web recipient configured, generate a valid DHT20 reading at or above **35 °C** for a **Major** temperature alarm or **80% RH** for a **Minor** humidity alarm. Record the new reading, active alarm from `desk-board`, and Web message in the recipient's Inbox. A valid reading below the threshold clears that alarm. Retest each threshold separately.
5. **Wi-Fi OTA.** Show `demo-v1` at `http://<board-ip>/ota`. To prepare the second image, change only `OTA_FIRMWARE_VERSION` to `demo-v2` and run the build command without a USB upload. Select `firmware/yolo_uno/.pio/build/yolo_uno/firmware.bin` on the OTA page. Keep power on through the reboot. On reconnect, show `demo-v2` and a new telemetry timestamp. Save the v1 firmware before building v2 if you want to rehearse and restore.

## Configure a clean CoreIOT tenant

Use the team's existing configuration for the shared demo. The repository contains a custom DHT20 dashboard and separate configuration exports.

1. Import the Board and Phone device profiles from [device_profiles](coreiot/device_profiles/) and the DHT20 threshold rule chain from [rule_chains](coreiot/rule_chains/). Set this non-root rule chain as **Default rule chain** on `IoT261 Board`. Keep the Phone profile on its existing route.
2. Configure the CoreIOT entity with **Is gateway** enabled. Put its credential only in the Gateway's local configuration. The Gateway registers `desk-board` with `IoT261 Board` and `desk-phone` with `IoT261 Phone`. [Device mapping](coreiot/devices/provisioning_manifest.json)
3. Import the [monitoring dashboard](coreiot/dashboards/monitoring_control_dashboard.json). Bind the Board alias to `desk-board` and the Phone alias to `desk-phone`. Reopen the dashboard and verify the target in each terminal.
4. Set up the Web template and rule from the [notification configuration](coreiot/notifications/dht20_web_setup.json). Select **Alarm created** for the two DHT20 alarm types and choose the correct recipient for your tenant. The recipient opens **Notification Center → Inbox**.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| USB upload cannot open the port | Close the Serial Monitor and verify the board port with `pio device list`. |
| Serial shows HTTP status `-1` | Board and PC LAN access, PC IPv4 in `GATEWAY_HOST`, port 8088, and inbound access on the private demo network. |
| The board sends data but CoreIOT is empty | Confirm `desk-board` is online in the PC Gateway, MQTT is online, and the cloud dashboard uses the right alias and Realtime window. |
| The phone shows no data | Check the current remote-access URL, measurement state, and LAN reachability from the PC. |
| Alarm without a Web message | Check the recipient and an **Alarm created** event. Updates to an already active alarm do not create a new notification. |
| OTA reports insufficient slot space | Confirm the detected flash and slot size on the OTA page. Use the application `firmware.bin` from the target build. Keep a USB recovery image available. |

## Source layout

| Path | Purpose |
| --- | --- |
| `firmware/yolo_uno/src/main.cpp` | Integrated FreeRTOS firmware entry point. |
| `firmware/yolo_uno/src/` | Board web interface, OTA, Gateway client, DHT20, LED and inference. |
| `gateway/` | Python LAN gateway, CoreIOT MQTT, phyphox client, local dashboard, and SQLite event history. |
| `coreiot/` | Device profiles, dashboard, threshold rule chain, and notification settings. |
| `docker/thingsboard/` | Optional [separate local ThingsBoard CE setup](docker/thingsboard/setup.md). |

The main build is `yolo_uno`, with `demo_freertos` available as an alias. The `board_web`, `board_gateway`, and `board_web_ota` environments build the standalone variants. Vendored library versions and licenses are recorded in [the library inventory](firmware/yolo_uno/lib/library_inventory.json).

Khang led device firmware and wiring. Viet led the Python Gateway and device contracts. Dat led CoreIOT, integration verification, and report assembly. Use the [team tracker](https://github.com/users/tonghuudat159-ship-it/projects/1) for the complete planning records.
