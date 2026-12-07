# IoT Assignment — HK261

Baseline dùng chung cho bài tập lớn Internet of Things, HCMUT. Phase 02B chuẩn bị layout PlatformIO, optional libraries và compile/link probes; firmware mặc định vẫn chỉ Serial baseline. Không claim technology element, hardware hoặc production feature từ việc import thư viện. P03/P05 PR còn chờ review riêng.

## Kiến trúc định hướng

Một YoloUNO ESP32-S3 với cảm biến ánh sáng và LED, một smartphone phyphox làm sensor node độc lập, PC Gateway và CoreIOT. Local ThingsBoard chỉ là bonus riêng, chưa triển khai. Không dùng ESP-NOW khi chưa có board thứ hai và quyết định của nhóm. GPIO, topics, payload, IDs, RPC và authentication contracts chờ các chủ nhiệm P01–P04 thống nhất.

## Cấu trúc hiện có

```text
firmware/yolo_uno/
  boards/yolo_uno.json    ESP32-S3 Serial build profile
  include/               Firmware declarations/configuration khi có nội dung thật
  lib/                   Six optional vendored libraries + library_inventory.json
  src/main.cpp           Serial boot/heartbeat baseline, unchanged
  test/                  Firmware compile/link probes, never upload
  library_deps.ini       Exact optional registry pins
  platformio.ini         Default baseline and compatibility environments
gateway/requirements.txt PC Gateway dependency manifest, unchanged
coreiot/                 Sanitized configuration artifacts later
README.md                Shared setup guide
```

Firmware/hardware do Khang phát triển; PC Gateway/AI do Nguyễn Văn Viết phát triển; CoreIOT/QA/tổng hợp report do Đạt phụ trách theo tracker. Đây chỉ là định hướng trách nhiệm. Không tạo folder theo tên người. Root `contracts/`, `shared/`, `tests/`, `scripts/` chỉ thêm khi có nội dung thật. Firmware `test/` dành cho embedded probes; root `tests/` dành cho system/cloud integration, gồm P03 spikes khi PR riêng được review/merge. Tài liệu phase và evidence nằm ngoài repository trong `../Development_Docs/`.

## Yêu cầu và tình trạng xác minh

- Git; Python 3.12 trở lên; PlatformIO Core 6.1.19 đã chạy trên máy setup; VS Code tùy chọn.
- ESP32 platform được pin `platformio/espressif32@6.12.0`, Arduino ESP32 2.0.17. Default baseline không kích hoạt thư viện application bên ngoài; optional packages được quản lý riêng phía dưới.
- Board profile: ESP32-S3 240 MHz, QIO 80 MHz, flash profile 8 MB, USB native CDC, PSRAM chưa bật. Variant `esp32s3` của framework chỉ phục vụ Serial, **không phải mapping GPIO YoloUNO**. Không sử dụng các pin mặc định của variant này để nối sensor/LED.
- Cấu hình cũ dùng variant ATOMS3 đã được thay. [Ví dụ OhStem](https://wiki.ohstem.vn/orc_bot/arduino_platformio/cau_hinh_project) nêu profile 8 MB; [trang sản phẩm](https://ohstem.vn/san-pham/yolo-uno/) có thông số flash không thống nhất. Cần kiểm tra module và flash thật trước upload. Build thành công không xác nhận revision board, flash hay PSRAM thực tế.
- Chưa nhận diện YoloUNO USB trên máy setup và chưa flash. Cần board, cáp USB-C truyền dữ liệu; sensor/LED/phone chỉ cần cho phase sau.

## Clone và thiết lập PlatformIO

```powershell
git clone https://github.com/tonghuudat159-ship-it/IOT_Assignment.git
cd IOT_Assignment
```

Tái sử dụng PlatformIO đã có. Với VS Code, cài extension **PlatformIO IDE** từ publisher PlatformIO trong marketplace, rồi mở `firmware/yolo_uno` bằng Open Project. Nếu `pio` chưa nằm trong PATH, dùng PlatformIO terminal trong VS Code hoặc executable hiện có:

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe" --version
```

Máy chưa có PlatformIO có thể cài CLI riêng bằng Python 3.12:

```powershell
py -3.12 -m venv .venv-pio
.\.venv-pio\Scripts\python.exe -m pip install platformio==6.1.19
.\.venv-pio\Scripts\pio.exe run -d firmware/yolo_uno
```

Môi trường `.venv-pio/` đã được ignore. Không commit môi trường Python.

## Build, flash và Serial Monitor

Các lệnh sau dùng `pio` từ PlatformIO terminal (hoặc thay `pio` bằng executable đầy đủ ở trên):

```powershell
pio run -d firmware/yolo_uno -e yolo_uno
pio device list
```

Trước flash, xác định đúng board/COM bằng cách rút/cắm cáp, kiểm tra flash/revision và xin phép người đang sử dụng board vì upload ghi đè firmware hiện tại. Không chọn cổng Bluetooth. Thay `COMx` bằng cổng thực tế:

```powershell
pio run -d firmware/yolo_uno -e yolo_uno -t upload --upload-port COMx
pio device monitor --port COMx --baud 115200
```

Nếu không vào bootloader: giữ BOOT, nhấn/thả RESET, thả BOOT rồi upload lại; cổng có thể đổi. Mở monitor rồi nhấn RESET để thấy:

```text
[BOOT] IoT Assignment Phase 00 baseline
[BASELINE] Target: YoloUNO ESP32-S3; serial smoke test
[HEARTBEAT] baseline running
```

Heartbeat dự kiến mỗi 5 giây. `setup()` chỉ đợi Serial tối đa 2 giây; monitor mở muộn có thể bỏ lỡ boot message. Không có tác động GPIO, sensor, Wi-Fi, MQTT hoặc cloud.

## Python virtual environment cho Gateway

Tại root repository:

```powershell
py -3.12 -m venv gateway/.venv
.\gateway\.venv\Scripts\python.exe -m pip install -r gateway/requirements.txt
.\gateway\.venv\Scripts\python.exe -m pip check
.\gateway\.venv\Scripts\python.exe -c "import sys; print(sys.version); assert sys.prefix != sys.base_prefix; print('Virtual environment active')"
```

Không cần activate nên không phải sửa PowerShell execution policy. Manifest hiện chỉ có comments vì smoke test dùng standard library. Gateway server, phyphox/MQTT clients, RPC routing, AI và UI chưa được triển khai.


## Optional libraries và compatibility builds

Reference: [Khang firmware](https://github.com/Thai-Khang-CE/esp32-freertos-tinyml-monitor/tree/08323205e7d0564c1893396d96ccdde187fb1f29), commit `08323205e7d0564c1893396d96ccdde187fb1f29`. Kế thừa PlatformIO layout và library choices có kiểm tra; không copy application tasks, credentials, GPIO, backend endpoints hoặc model cũ. Full provenance/license/version decisions nằm trong `lib/library_inventory.json` và license/copyright của từng package; source bên thứ ba không phải thuật toán nhóm tự viết.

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

WiFi, WebServer, Update, Wire và FreeRTOS dùng framework hiện có; không tải bản trùng. Các exact registry pins ở `library_deps.ini` chỉ active trong matching env. Vendored SDK/ElegantOTA dependency metadata được chỉnh để tránh obsolete registry coordinates, duplicate providers và transitive latest installs; source library không sửa. Không thêm knolleary PubSubClient/ArduinoJson registry song song với bản local.

Default `pio run -d firmware/yolo_uno` chỉ build `yolo_uno`. Các probes chỉ compile/link; **không upload**:

```powershell
pio run -d firmware/yolo_uno -e yolo_uno -t clean
pio run -d firmware/yolo_uno -e yolo_uno -j 2
pio run -d firmware/yolo_uno -e compat_network -e compat_peripherals -e compat_ota_sync -e compat_ota_async -j 2
pio run -d firmware/yolo_uno -e compat_tinyml -j 1
```

`src_dir=.` cùng source filter chọn đúng một entry point (src/main.cpp hoặc test group), không chạy probe trong firmware mặc định. `compat_network` dùng deep dependency discovery cho SDK conditional framework includes. Probes giữ API references bằng volatile false guard, không kết nối network/đọc sensor/bật OTA/inference. Baseline, network, peripherals và OTA sync/async đã compile/link PASS. TFLite1.0.0 resolve được và header probe object có, nhưng full library build/link chưa PASS (Windows gcc CreateProcess ở C sources); không gọi là compatible/runtime-ready. Header/link PASS không runtime/hardware PASS. LCD và TFLite limitations không được che bằng library source filters hoặc tắt warnings; kết quả chi tiết ngoài repo trong Phase02B docs.

Khi thêm library: xác định task/nhu cầu, upstream/version/license/transitives, kiểm duplicate headers/providers, pin rõ ràng, compile/link probe phù hợp, rồi mới activate trong task implementation đã review. Không include tất cả libraries trong main. Giữ notices và review nghĩa vụ license khi dùng/phân phối; không tự nâng latest. P04 chốt production interface/schema/IDs/error/timeout trước integration.

## Coding conventions bắt buộc

- Readability first, giải pháp đơn giản; mỗi module một trách nhiệm. English identifiers; comments ngắn giải thích lý do. Bốn spaces, UTF-8, LF.
- Không function-like macro, macro gọi task/hàm hoặc tự đăng ký module. Dùng explicit function calls, `constexpr`, `const`, `enum class` và typed configuration. Chỉ cho phép preprocessor cần cho framework/platform/include guards.
- Entry point phải thể hiện thứ tự khởi tạo. Task tương lai phải có entry function, tên, dependencies và lời gọi tạo task rõ ràng; không tạo task trong constructor, không phụ thuộc chồng chéo; đồng bộ shared data phù hợp.
- Không `global.h` gom mọi thứ, umbrella header, circular dependency hay include `.cpp`. Chỉ include dependency cần thiết; hạn chế mutable globals. Shared module không phụ thuộc module riêng của thành viên.
- Tách thuật toán thuần khỏi hardware I/O, Wi-Fi, MQTT, CoreIOT và FreeRTOS khi bản chất thuật toán không cần chúng. Tách khai báo/triển khai khi có ích.
- Không nested ternary khó đọc, dead code, comment-out code cũ, design pattern thừa hoặc placeholder trả thành công giả.
- Dùng dependency manager; kiểm tra compatibility, version, license và nguồn trước tái sử dụng. Không sửa third-party macro chỉ vì convention của nhóm.

## Git collaboration và review

`main` là baseline ổn định. Tạo branch từ main mới nhất:

```powershell
git status --short
git fetch origin
git switch -c feat/dat-<task-id>-<short-description> origin/main
```

Thay placeholders trước khi chạy; xác minh default/dependencies/base/account và working tree. Một task một branch riêng. Không sửa branch người khác hoặc kéo PR chưa review vào base âm thầm. Đổi tên nhánh theo người thực hiện: `feat/khang-<task-id>-<short-description>`, `feat/viet-<task-id>-<short-description>` hoặc `fix/<short-description>`. Commit dùng `chore(setup): ...`, `feat(firmware): ...`, `feat(gateway): ...`, `feat(coreiot): ...`, `test(...): ...`, `fix(...): ...`; đưa task ID thực tế vào nội dung commit. Mỗi người dùng danh tính thật và commit thay đổi của mình. Không giả tác giả, backdate, force-push hoặc rewrite history chung. Review diff/build/evidence/secrets trước PR; dùng danh tính thật. PR ghi owner/reviewer/task, objective, changed files/flow/interfaces, actual tests/evidence/limitations/AI usage và integration requirements. Không tự approve/merge, không tạo fake/empty commits. Khang: Thai-Khang-CE; Viết: nvviet05 (user confirmed). Team Contracts vẫn v0.1 Draft/Pending, không tự coi conventions hoặc library choices đã được ba người approve.

## Testing, contracts và secrets

Theo dõi task/owner/dependencies trên [team board](https://github.com/users/tonghuudat159-ship-it/projects/1). P01/P04 và production interfaces vẫn chờ xác nhận; C01 chưa Ready. Full contracts/evidence ở Development_Docs ngoài repo, cần kênh chia sẻ được nhóm chấp thuận; không giả định đồng đội truy cập được đường dẫn máy Đạt.

Chọn build/unit/module/contract/integration/hardware test phù hợp task. Record có expected/actual/status/evidence/limitations; phân biệt mock/real và compile/runtime/hardware. Evidence/results/AI records nằm ngoài repo; không commit log/ảnh/report/ZIP. Done cần acceptance/tests/evidence/review thật và owner giải thích được; build/import PASS không task/rubric Done. Contract changes cần producer/consumer review và versioning theo P04; không tự nâng draft thành approved.

## Local configuration và secrets

Chưa cần runtime configuration nên Phase 00 không định nghĩa schema hay keys giả. Khi triển khai, chỉ commit template `.env.example` hoặc `secrets.example.json` với giá trị trống/placeholder; cấu hình thật dùng `.env`, `*.local.*` hoặc `secrets.*` đã ignore. Không đưa credentials vào build flags, Serial, export JSON, Git history, screenshot hay video. Xem `git diff --cached` và `git ls-files` trước commit; `.gitignore` không bảo vệ file đã tracked. Rà soát exports trong `coreiot/` trước thêm vào Git.

## Phạm vi baseline

Đã chuẩn bị build configuration, firmware Serial, dependency manifest Python, chỗ lưu CoreIOT artifacts và quy ước cộng tác. Chưa triển khai P01/P03/P04, nghiệp vụ firmware/Gateway/CoreIOT, FreeRTOS tasks của nhóm, OTA, TinyML, RuleChain, notification, local ThingsBoard, report hoặc video. Không suy diễn build PASS thành hardware PASS hay điểm số assignment. Các kết quả phần cứng và đăng nhập cloud phải được xác minh riêng.

## C01: CoreIOT profiles and provisional device mapping

C01 is **partial; peer review is pending**. On 7 December 2026, we created and reopened two profiles in the assignment CoreIOT tenant: `IoT261 Board` and `IoT261 Phone`. Their native exports are in `coreiot/device_profiles/`. Both use `DEFAULT` transport, disabled standalone provisioning, and no custom alarms, dashboard or rule chain. The tenant default and P03 profiles were preserved.

`coreiot/devices/provisioning_manifest.json` records the provisional mapping from [P04 PR #54](https://github.com/tonghuudat159-ship-it/IOT_Assignment/pull/54), pinned to `36d4b72a85b761183efdc3c3b0a956cbcf608748`. Dat authorized using this proposal temporarily; team approval is still pending. This file is a team-maintained handoff manifest, not an importable CoreIOT export.

| Component | Proposed device name | Saved profile | Registration |
|---|---|---|---|
| YoloUNO ESP32-S3 | `desk-board` | `IoT261 Board` | Pending Gateway registration |
| Smartphone / phyphox | `desk-phone` | `IoT261 Phone` | Pending Gateway registration |
| PC Gateway | Pending Viết's configuration | Pending | Not created in C01 |

P04 connects downstream identities using `v1/gateway/connect`, with `device` set to the device name and `type` set to its profile name. Viết must configure the real Gateway, its access token, TLS connection and server-side registration checks in G02/G03. Avoid manually creating duplicate downstream devices. The Gateway token is the MQTT username and belongs only in ignored local configuration. Keep certificate verification enabled. These profile exports contain no credentials.

The inspected Smart Home and Smart Office solution templates add unrelated devices, simulated data and control/schema assumptions that do not match P04. No solution template was installed. Template application, live authentication, telemetry, physical control and full T11 acceptance remain unverified. C02 readiness depends on resolving C01 and verifying G02/G03.

Validate the checked-in artifacts offline with Python 3.10 or later:

```powershell
python tests/coreiot/validate_c01_configs.py
```

The validator checks JSON structure, mappings, profile settings, safe paths and nonempty credential fields. It does not contact CoreIOT. For a fresh tenant, inspect its existing profiles first, then use the native device-profile import action for the two profile JSON files if available; otherwise recreate the exported fields through the UI. Reopen and export each profile to confirm the result. Restore/import execution has not been tested. Never import the handoff manifest as a platform template.

Before/after exports, screenshots, test records, restore instructions and the handoff are stored outside Git at `Development_Docs/03_C01_CoreIOT_Devices_Templates/` in Dat's assignment workspace. This local path is not a shared evidence link; arrange an agreed sharing location for peer review. Git merge or revert does not apply or roll back cloud changes. Only the two new profiles were created; existing devices, dashboards, assets and P03 resources were preserved. This C01 section describes the current cloud preparation; the earlier baseline section describes Phase 00.
