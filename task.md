# Khang's tasks for IoT 261

> Plan updated 2026-12-09. This checklist tracks planned implementation. Work in order, and submit the diff, test results, and evidence for review after each step. Mark a box `[x]` once that step meets its acceptance criteria.

**Decision on 2026-12-09.** Khang switched the main sensor from light to the **DHT20 temperature and humidity sensor over I²C**. Review `feat/khang-dht20-app` for E01, E04, E05, and DHT20 Gateway changes based on Viet's P04, then `feat/khang-e06-ota` for OTA. These replaced seven implementation branches. P02 and E02 remain separate until hardware is available. At this date, hardware acceptance and T07, T08, T04, and T14 were pending.

**Next steps.** (1) Have Viet review the DHT20 contract and merge `feat/khang-dht20-app` after P04. (2) Review and merge `feat/khang-e06-ota`. (3) Verify I²C1 and LED pins and flash capacity when the board arrives, then run P02 and E01 on hardware. (4) Check E04, E05, and E06 from board to PC and update OTA from v1 to v2. (5) Return to E02 and E03 for phyphox and phone RPC. (6) Continue TinyML on a separate branch. Collect logs, photos, or video before signing off each step.

**DHT20 PR checks.** All 10 Gateway tests and all three dashboard tests passed on Viet's P04 baseline. PlatformIO compiled and linked `e01_dht20_live`, `e04_web`, and `e05_gateway` with a temporary build-only configuration that was removed afterward. Flashing and live board, phone, and CoreIOT tests were pending.

## 1. Requirements and scope

- **Official requirements.** Pages 1–4 of [the project announcement](../Project_Annoucement_IoT%20(1).pdf) call for CoreIOT and an ESP32-S3 YoloUNO, multiple devices running together, and evidence for each claimed T or N item. Submit the required PDF and GitHub source. The recommended video length is 5–10 minutes. Include a technology self-assessment, team assignments, references, and an AI-use statement. The official deadline is in **week 16 on the LMS**. Check the LMS for the exact time.
- **Team assignments.** Use the `Team Tasks`, `Scoring & Evidence`, `Report Checklist`, and `Video & Git Evidence` sheets in the [assignment and evidence tracker](../IoT%20261%20%E2%80%94%20Task%20Assignment%20%26%20Evidence%20Tracker.xlsx). The [P04-aligned copy](../outputs/p04/IoT%20261%20-%20Task%20Assignment%20%26%20Evidence%20Tracker%20-%20P04%20aligned.xlsx) updates E05, Q01, and the Chapter 3 entry. Keep the original for reference. Confirm the 26 November–13 December internal milestones with the team and check the official deadline on the LMS.
- **Khang's scope.** Build the firmware, phone evidence, embedded HTTP interface, OTA, protocol tests, related report sections, and demo for one YoloUNO ESP32-S3 with DHT20 and LED and an independent phyphox phone node on Wi-Fi. Viet and Dat cover the PC Gateway and CoreIOT. Khang also reviews the related work in section 4.
- **Rubric items with evidence.** T07 covers the embedded web server, T08 includes the device side of Viet's PC Gateway, and T14 covers OTA. Claim T04 after an exported TinyML model runs on the board. Viet owns T05. T06 requires a second ESP-NOW peer, and optional T03 requires actual BLE data transfer.
- **Status at the initial review.** The repository had a Serial firmware baseline, while runtime Gateway dependencies and CoreIOT configuration were still pending. Check current evidence against the tracker before changing a task status.

## 2. Working order

1. Keep each step small enough to review. Record changed files, test instructions, expected and actual results, evidence as needed, and remaining limitations. Use acceptance evidence to change task or rubric status.
2. Keep the Serial baseline in `firmware/yolo_uno/src/main.cpp` until the relevant implementation starts. Use a separate branch for each of Khang's implementation or documentation tasks, such as `feat/khang-<id>-<description>` or a docs or test branch. Review Viet's P04 directly. Separate code, tests, and documentation commits where useful. Report when a task is ready for review. Base dependent work on integrated changes or document the branch dependency. Commit under the actual author's identity and keep credentials, private data, and raw media out of Git.
3. Start dependent steps after reviewing the required input from Viet or Dat. If a board, phone, CoreIOT account, or model export is missing, record `Blocked` and identify the missing input. Code and mock checks can proceed while hardware acceptance remains pending.
4. Store evidence outside the repository using the team's agreed location. Check access to evidence links and source permalinks before adding them to a PR or report. Record AI assistance in the `AI Use Register`.

## 3. Khang's implementation checklist

### 01. P02 — Hardware inventory and verification (P0)

**Status on 2026-12-09.** Hardware was pending, so Khang requested moving on to P04. Branch `feat/khang-p02-hardware-inventory` has commits `7ee91ec` for the Serial probe and `f90b404` for instructions. Both `hardware_inventory` and the baseline compiled. Only Bluetooth COM4/COM5 were visible. OhStem lists 16 MB and 4 MB in different places, while the repository profile uses 8 MB. Flashing, pin verification, sensor and LED checks, and phone tests remained pending.

- [ ] **01.1** Record the YoloUNO model and revision, measured flash and PSRAM, and correct I²C1 pins. Inventory the DHT20, LED, data cable, power supply, and phone. Photograph the hardware and bill of materials.
- [ ] **01.2** Build the Serial baseline with PlatformIO, identify the board's port, flash the board, and save `[BOOT]` and `[HEARTBEAT]` logs. Coordinate use of the board and save recovery firmware.
- [ ] **01.3** Read the DHT20 over Serial, vary temperature or humidity, and record at least two valid readings. Check LED on and off. Put the phone and PC on the same LAN and verify that phyphox returns acceleration data when the phone moves.
- **Reviewer:** Viet. **Acceptance:** Firmware runs on the board, the sensor and LED respond, and the phone returns live data. Save the parts list, wiring photos, Serial log, phyphox screen, and HTTP response. Verify the YoloUNO GPIOs separately from the Serial profile.

### 02. P04 — Review Viet's data contract (required before implementation)

**Review complete on Viet's branch.** All seven local tests passed. Khang chose board-initiated telemetry and command polling, while keeping phone start and stop RPC. E05 and Q01 were updated in the P04 tracker copy. Viet and Dat still needed to confirm implementation details and the CoreIOT tenant before team approval.

- [x] **02.1** Check the data flow and schema for one board and one phone. Review distinct device IDs, units, types, timestamps, errors, timeouts, LAN addresses, uplink and downlink directions, LED commands, and phone start and stop.
- [ ] **02.2** Confirm endpoints, HTTP methods, JSON responses, acknowledgements, errors, and authentication before E04 and E05. Save a versioned P04 contract in the repository. Document unresolved CoreIOT Gateway and RPC details if Dat has not verified them in P03.
- **Reviewer:** Khang. **Acceptance:** Viet and Khang can implement against the same contract and record team approval.

### 03. E01 — DHT20 and LED drivers (P0)

**Branch snapshot.** Commit `ad45e4e` on `feat/khang-dht20-app` adds the DHT20 and LED drivers, local SDA/SCL settings, connection and range checks, a five-second sample interval, and `e01_dht20_live`. It compiled and linked with temporary GPIO values. Flashing and sensor and LED tests were pending.

- [ ] **03.1** Verify I²C1 pins and voltage on the actual YoloUNO. Wire the DHT20 and LED and record the wiring and default LED state.
- [ ] **03.2** Read °C and % RH using `e01_dht20_live`. Log sensor readiness and disconnection, and check the LED independently of Wi-Fi.
- [ ] **03.3** Safely vary temperature or humidity, record at least two valid samples, and capture the physical LED changing state. Save photos and timestamped logs.
- **Dependencies:** P02 and P04. **Reviewer:** Viet. **Acceptance:** Observe physical sensor values and LED state. The tracker associates E01 with T06, which requires a separate ESP-NOW test.

### 04. E02–E03 — phyphox phone and PC commands (P0)

**E02 in progress.** Commits `5187a0c` and `0ac6dd0` on `feat/khang-e02-phyphox-setup` add the probe and instructions. The HTTP mock returned two samples. Live phone testing was waiting for app setup. Start E03 on a separate branch after obtaining live E02 measurements.

- [ ] **04.1 / E02** Start a phyphox accelerometer experiment and enable remote access. Document the IP, LAN setup, and actual endpoints in `phone/phyphox_setup.md`. Call `/get` from the PC while the phone is still and while it moves. Save JSON responses and video.
- [ ] **04.2 / E03** Work with Viet on `gateway/phyphox_client.py` under P04. Call `/control?cmd=start`, `/control?cmd=stop`, and `/get`. Handle timeouts and errors, use a distinct phone device ID, and check the phone screen.
- **Dependencies:** E02 follows E01 in the tracker, and E03 follows E02. **Reviewer:** Viet. **Acceptance:** The PC reads and controls the phone over Wi-Fi. Cloud RPC is verified separately.

### 05. R02 — Draft Chapter 2 (P0)

- [ ] **05.1** Draw the architecture with one YoloUNO, a phone, a PC Gateway, and CoreIOT. Show telemetry and command flows and list the Fxx features agreed in P01 and P04.
- [ ] **05.2** Map Fxx features to T07, T08, T14, and T04 or T05 where applicable. Identify the team's implementation, the reused phyphox app, and unverified features. Use P02 and E01 to document hardware and wiring.
- **Dependencies:** P04 and E02. **Reviewer:** Dat. **Acceptance:** Every claimed code has a feature, an implemented component, and a matching test.

### 06. E04 — Web server hosted on YoloUNO (T07, P0)

**Branch snapshot.** Commit `5d760de` on `feat/khang-dht20-app` serves `/`, `GET /api/status`, and `POST /api/led` from the YoloUNO. The responsive dashboard displays °C, % RH, and LED state in English. Wi-Fi retries back off by 10, 20, 40, then 60 seconds. `e04_web` compiled and linked with a temporary configuration that was removed afterward. The preview under `../outputs/dht20_ui/` shows simulated data. Verify web, sensor, and LED behavior on the board for T07.

- [ ] **06.1** Select the API and web server in line with the contract. Add secret-free example Wi-Fi settings and serve a simple HTML page from the board IP.
- [ ] **06.2** Display live °C and % RH and LED state. Verify the on-page control changes the physical LED. Keep handlers, sensing, and actuation separate from the entry point.
- [ ] **06.3** Test from a PC browser on the LAN. Observe the readings when the sensor changes, try LED on and off, and capture screenshots or video.
- **Dependencies:** E01 and P04. **Reviewer:** Dat. **Acceptance:** The ESP32 serves the page and controls the physical LED for T07.

### 07. E05 — Connect YoloUNO to the PC Gateway over HTTP (T08 integration, P0)

**Branch snapshot.** `feat/khang-dht20-app` includes firmware commit `96f40c5` and Gateway commits `cd6c1a5` and `0f7b8a6`. The board sends `temperature_c`, `humidity_pct`, and `led_on` every two seconds, polls every 0.5 seconds, and retries acknowledgements after one second. It uses a bearer token, a one-second timeout, and the same LED object as the web interface. The P04 Gateway accepts the DHT20 schema and includes Viet's fixes. All 10 Python and three dashboard tests passed. `e05_gateway` compiled and linked. The physical round trip, LED, and cloud RPC remained pending for T08.

- [ ] **07.1** Under P04, use `POST /api/v1/devices/{board-id}/telemetry`, `GET /api/v1/devices/{board-id}/commands/next`, and `POST /api/v1/devices/{board-id}/commands/{id}/ack`. Use a bearer token, JSON with `temperature_c`, `humidity_pct`, and `led_on`, and explicit timeout and error handling. Share LED state between the local web interface and Gateway commands. Integrate the firmware and Gateway branches before reviewing the shared contract.
- [ ] **07.2** Send live sensor data from the board to the PC over Wi-Fi. Receive `setLed`, acknowledge it after the physical LED changes, and replay the same command ID to verify a stable LED state. Viet integrates G01 and G03 and treats the phone as a separate node.
- **Dependencies:** E04 and P04. **Reviewer:** Viet. **Acceptance:** The PC receives board data over LAN and controls the board through polling and acknowledgement. Save HTTP logs and LED video. The P04 tracker copy reflects E05 and keeps it after E04.

### 08. E06 → A09 — Wi-Fi OTA on YoloUNO (T14, P0/P1)

**Status on 2026-12-09.** `feat/khang-e06-ota` adds authenticated browser upload of `.bin` files at `/ota` and a version and slot endpoint at `GET /api/ota/status`. It checks both OTA partitions, detected flash, file size, and byte count before reboot. The dashboard links to **Firmware update**. `e06_web_ota` compiled and linked with temporary settings, producing an 820,416-byte image for a 3,342,336-byte slot. Live flash capacity and v1-to-v2 OTA still needed verification. OhStem lists 16 MB and the repository profile uses an 8 MB layout. See the README for setup.

- [ ] **08.1 / E06** Verify flash capacity and room in both A/B partitions. Prepare v1 and v2 test images, USB recovery, and an upload endpoint limited to a controlled network. Build before flashing.
- [ ] **08.2 / E06** Integrate OTA into the E04 and E05 firmware and test an upload. Handle upload failures, image size, and reboot. Recheck the sensor, web interface, and LED.
- [ ] **08.3 / A09** Record a v1-to-v2 Wi-Fi upload without flashing over USB. Show both versions on the web page or Serial before and after reboot and save the binary, build log, partition layout, and recovery steps.
- **Dependencies:** E06 follows E03, E04, and E05. A09 follows E04 and E06. **Reviewer:** Viet. **Acceptance:** The board runs the new version after a Wi-Fi firmware upload for T14.

### 09. Q01 — Protocol and round-trip tests (P0)

- [ ] **09.1** After Viet's G03, test phone `/get` and `/control` and the board telemetry, command poll, and acknowledgement flow. Cover success, invalid input, timeout, retry, and request/response correlation.
- [ ] **09.2** Use a physical board and phone. Record expected and actual results and logs. When CoreIOT is ready, verify cloud-to-PC-to-board LED commands and cloud-to-PC-to-phone start and stop, including acknowledgements.
- **Dependencies:** E03 and G03. Coordinate with C05. **Reviewer:** Viet. **Acceptance:** Save test output and live device evidence for T08. Q01 was aligned in the P04 tracker copy.

### 10. R04 — Draft Khang's Chapter 3 sections (P0)

- [ ] **10.1** Write sections 3.1–3.3 on the board, GPIO and wiring, DHT20 and LED drivers, phyphox, web server and JSON API, and v1-to-v2 OTA. Include TinyML if step 11 is accepted.
- [ ] **10.2** Include hardware photos, requests and responses, logs, source permalinks, and video timestamps. Credit the earlier repository and phyphox, describe the project's changes, and list current limitations.
- **Dependencies:** E01, E04, E05, E06, and A09. **Reviewer:** Dat. **Acceptance:** Each technical claim has source code and live evidence. Send the draft to Dat for report assembly.

### 11. A01 → A02 — TinyML on YoloUNO (T04, conditional P2)

- [ ] **11.1 / A01 review** Verify the source of the earlier temperature and humidity model, including data, labels, train/test split, metrics, export version, normalization, and outputs. The reference repository contains an embedded TFL3 model and sample runtime. Coordinate missing dataset, training, and metrics evidence with Viet before claiming T05.
- [ ] **11.2 / A02** Build and link the TinyML runtime and exported model on a separate firmware branch. Measure firmware size, RAM, and tensor arena and compare them with the OTA layout. Integrate after validating the build.
- [ ] **11.3 / A02** Read the physical DHT20 and run inference on the ESP32-S3. Log class, score, and inference time. Vary temperature or humidity and demonstrate changes in output. Share results through the API or Gateway if the P04 contract calls for it.
- **Dependencies:** A01 and E01 after the web server, OTA, and P0 work are stable. **Reviewer:** Viet. **Acceptance:** Hardware video, Serial results, model export, and metrics agree. The original `compat_tinyml` probe did not complete a full TFLite build and link. Verify the runtime separately.

### 12. D01 — Record the demo and index the video (P0)

- [ ] **12.1** After Q02 and C05, prepare a 5–10 minute shot list for the board and phone, T07 web and LED, T08 Gateway and RPC, T14 OTA, and T04 TinyML if accepted. Coordinate T09–T13 footage with Viet and Dat.
- [ ] **12.2** Record physical reactions and live values. Log the exact time for each T or N item and verify that the video link is playable and accessible.
- **Dependencies:** Q02 and C05. **Reviewer:** Dat. Khang reviews Viet's D02. **Acceptance:** Match each claimed item to video, source, and evidence in the report.

### 13. Q03 and A05 after the core work (optional P2)

- [ ] **13.1 / Q03** After G04 and Q01, test board reset, loss of power, Wi-Fi loss, and Gateway restart. Record time to fail and recover and check the safe LED state. Save a fault test report. T06 requires two ESP32 peers.
- [ ] **13.2 / A05** Attempt T03 only with suitable BLE hardware and an agreed rubric interpretation. Transfer actual sensor data over BLE and capture GATT notifications, coexistence traces, and video. The phyphox connection uses REST over Wi-Fi.
- **Reviewer:** Dat. R04 and D01 can proceed independently.

## 4. Tasks Khang reviews or supports

| Task | Owner | What Khang checks |
| --- | --- | --- |
| P04, G01 | Viet | The contract's IDs, schema, and HTTP behavior match the firmware. The Gateway reads the physical board and phone. |
| A01 | Viet | Temperature and humidity data, training, export, and metrics support the model used in A02. |
| G08 | Viet | The PC interface is separate from the ESP32 web server and controls the physical LED. |
| C02, C05 | Dat | Dashboard and RPC checks use live data and devices, with logs consistent with Q01. |
| R06 | Dat | Chapter 4 uses repeated measurements with trial counts and raw CSV. Q03 is optional. |
| D02 | Viet | The video has timestamps, Git history records three real authors, and a teammate reproduced the README instructions. |

## 5. Reuse from earlier projects

Reference [Thai-Khang-CE/Logic-design-project](https://github.com/Thai-Khang-CE/Logic-design-project) at `05d8d7a`, checked 2026-12-09. Credit the source and commit and describe the changes in the report. Reuse only the parts needed in the new firmware.

| Task | Reference files | What to check or adapt |
| --- | --- | --- |
| E04/E05 web | `src/mainserver.cpp`, `include/mainserver.h`, `data/index.html`, `data/script.js`, `data/styles.css` | The old project uses `WebServer`, `/toggle`, `/sensors`, a DHT sensor, and global state. Separate handlers and use the DHT20, LED, and P04 API. Keep prior AP credentials and settings out of the new project. |
| E06/A09 OTA | The mostly commented ElegantOTA example in `LOGIC_DESIGN_PROJECT-main/src/task_webserver.cpp` | Use it as an API reference. Verify the library version, partition layout, binary size, and a live v1-to-v2 upload. The original repository probe only checked compilation. |
| A02 TinyML | `src/tinyml.cpp`, `include/tinyml.h`, `include/dht_anomaly_model.h` | The earlier model uses temperature and humidity. Verify model provenance, normalization, operations, RAM, and the full build and runtime. Treat the 8 KB `tensor_arena` as an initial estimate. |

The direct TinyML reference is [Thai-Khang-CE/esp32-freertos-tinyml-monitor](https://github.com/Thai-Khang-CE/esp32-freertos-tinyml-monitor) at `08323205e7d0564c1893396d96ccdde187fb1f29`. It contains an embedded TFL3 model and DHT20 example. No training files, dataset, or metrics were found in that review. The example hardcodes GPIO 11/12 and skips sensor errors. The new firmware uses local pin configuration and checks read errors.

## 6. Tracker updates to confirm with the team

- E01, E04, E05, A01/A02, R04, and the device diagrams still describe a light sensor in the tracker. After confirmation, update them to DHT20 and `temperature_c`/`humidity_pct`. The earlier P04-aligned copy updated only the protocol direction.

- E01 and Q03 reference T06, and `Milestones` still references ESP-NOW. Align these with the single-board design in `Overview` and `Risk Register`. A T06 claim requires a peer board and radio test.
- `Team Tasks` assigns E02/E03 to Khang, and `21-Day Lean Plan` gives Dat part of phone setup. Follow `Team Tasks` until the team agrees on any ownership change.
- E05 is dated 2 December but depends on E04 on 3 December. Keep E04 before E05 and confirm any date adjustment with the team.
- R04 depends on A09. Draft the core sections after OTA and add TinyML if A02 passes.
- The 9–14 December internal milestones were close when this plan was written. Prioritize evidence for P02, E01, E04/E05, and E06/A09, then finish documentation and video. Check the LMS before confirming a revised schedule.
