# IoT Assignment — HK261

Baseline dùng chung cho bài tập lớn Internet of Things, HCMUT. Phase 00 mới thiết lập hạ tầng phát triển và firmware Serial tối thiểu. Chưa có technology element nào được xác nhận hoạt động từ baseline này; chưa hoàn thành P05.

## Kiến trúc định hướng

Một YoloUNO ESP32-S3 với cảm biến ánh sáng và LED, một smartphone phyphox làm sensor node độc lập, PC Gateway và CoreIOT. Local ThingsBoard chỉ là bonus riêng, chưa triển khai. Không dùng ESP-NOW khi chưa có board thứ hai và quyết định của nhóm. GPIO, topics, payload, IDs, RPC và authentication contracts chờ các chủ nhiệm P01–P04 thống nhất.

## Cấu trúc hiện có

```text
firmware/yolo_uno/
  boards/yolo_uno.json   Board profile phục vụ build Serial
  src/main.cpp           setup() và loop() smoke test
  platformio.ini         Platform và USB CDC flags
gateway/requirements.txt Dependency manifest Python, hiện không có thư viện ngoài
coreiot/.gitkeep          Chỗ lưu configuration exports đã loại bỏ secrets sau này
.editorconfig            Formatting
.gitattributes           LF trong Git
.gitignore               Loại build outputs, local secrets, tài liệu và evidence
README.md                Hướng dẫn chung duy nhất
```

Firmware/hardware do Khang phát triển; PC Gateway/AI do Nguyễn Văn Viết phát triển; CoreIOT/QA/tổng hợp report do Đạt phụ trách theo tracker. Đây chỉ là định hướng trách nhiệm. Không tạo folder theo tên người. `shared/`, `tests/`, `scripts/` và `include/` sẽ được thêm khi có nội dung thực sự cần thiết. Tài liệu phase và evidence nằm ngoài repository trong `../Development_Docs/`.

## Yêu cầu và tình trạng xác minh

- Git; Python 3.12 trở lên; PlatformIO Core 6.1.19 đã chạy trên máy setup; VS Code tùy chọn.
- ESP32 platform được pin `platformio/espressif32@6.12.0`, Arduino ESP32 2.0.17. Không cần thư viện firmware bên ngoài.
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

## Chạy technical spike P03

Các probes trong `tests/spikes/p03_coreiot/` chỉ dùng với entities có prefix `IOT261_P03_TEST_`, không phải PC Gateway production. Từ root repository:

```powershell
py -3.12 -m venv tests/spikes/p03_coreiot/.venv
.\tests\spikes\p03_coreiot\.venv\Scripts\python.exe -m pip install -r tests/spikes/p03_coreiot/requirements.txt
Copy-Item tests/spikes/p03_coreiot/.env.example tests/spikes/p03_coreiot/.env
```

Điền endpoint đã kiểm chứng và credentials của device/Gateway test vào `.env` (đã ignore). TLS bật mặc định và kiểm tra certificate; CA trống dùng system trust. Xác minh đúng profile và entities test trước khi chạy. Chạy từng probe độc lập:

```powershell
.\tests\spikes\p03_coreiot\.venv\Scripts\python.exe tests/spikes/p03_coreiot/mqtt_device_probe.py --value 25
.\tests\spikes\p03_coreiot\.venv\Scripts\python.exe tests/spikes/p03_coreiot/gateway_telemetry_probe.py
.\tests\spikes\p03_coreiot\.venv\Scripts\python.exe tests/spikes/p03_coreiot/gateway_rpc_probe.py
```

Khi RPC probe báo `RPC_READY`, gửi `p03Echo` từ widget test tới `IOT261_P03_TEST_NODE_A`. Tùy chọn `--ignore-response` bỏ qua phản hồi rồi disconnect để quan sát đường timeout khi không trả lời/ngắt kết nối. Exit 0 xác nhận phần protocol của probe; luôn kiểm tra telemetry hoặc RPC result ở CoreIOT UI. `SERVER_VERIFICATION_REQUIRED` không phải kết luận server đã lưu dữ liệu. Không chạy hai Gateway probes đồng thời với cùng credentials. Ma trận khả thi và evidence nằm ngoài repository trong `../Development_Docs/01_P03_CoreIOT_Feasibility/`.

## Coding conventions bắt buộc

- Readability first, giải pháp đơn giản; mỗi module một trách nhiệm. English identifiers; comments ngắn giải thích lý do. Bốn spaces, UTF-8, LF.
- Không function-like macro, macro gọi task/hàm hoặc tự đăng ký module. Dùng explicit function calls, `constexpr`, `const`, `enum class` và typed configuration. Chỉ cho phép preprocessor cần cho framework/platform/include guards.
- Entry point phải thể hiện thứ tự khởi tạo. Task tương lai phải có entry function, tên, dependencies và lời gọi tạo task rõ ràng; không tạo task trong constructor, không phụ thuộc chồng chéo; đồng bộ shared data phù hợp.
- Không `global.h` gom mọi thứ, umbrella header, circular dependency hay include `.cpp`. Chỉ include dependency cần thiết; hạn chế mutable globals. Shared module không phụ thuộc module riêng của thành viên.
- Tách thuật toán thuần khỏi hardware I/O, Wi-Fi, MQTT, CoreIOT và FreeRTOS khi bản chất thuật toán không cần chúng. Tách khai báo/triển khai khi có ích.
- Không nested ternary khó đọc, dead code, comment-out code cũ, design pattern thừa hoặc placeholder trả thành công giả.
- Dùng dependency manager; kiểm tra compatibility, version, license và nguồn trước tái sử dụng. Không sửa third-party macro chỉ vì convention của nhóm.

## Git collaboration

`main` là baseline ổn định. Tạo branch từ main mới nhất:

```powershell
git switch main
git pull --ff-only
git switch -c feat/dat-<task-id>-<short-description>
```

Đổi tên nhánh theo người thực hiện: `feat/khang-<task-id>-<short-description>`, `feat/viet-<task-id>-<short-description>` hoặc `fix/<short-description>`. Commit dùng `chore(setup): ...`, `feat(firmware): ...`, `feat(gateway): ...`, `feat(coreiot): ...`, `test(...): ...`, `fix(...): ...`; đưa task ID thực tế vào nội dung commit. Mỗi người dùng danh tính thật và commit thay đổi của mình. Không giả tác giả, backdate, force-push hoặc rewrite history chung. Review diff và build trước PR.

## Local configuration và secrets

Chưa cần runtime configuration nên Phase 00 không định nghĩa schema hay keys giả. Khi triển khai, chỉ commit template `.env.example` hoặc `secrets.example.json` với giá trị trống/placeholder; cấu hình thật dùng `.env`, `*.local.*` hoặc `secrets.*` đã ignore. Không đưa credentials vào build flags, Serial, export JSON, Git history, screenshot hay video. Xem `git diff --cached` và `git ls-files` trước commit; `.gitignore` không bảo vệ file đã tracked. Rà soát exports trong `coreiot/` trước thêm vào Git.

## Phạm vi baseline

Đã chuẩn bị build configuration, firmware Serial, dependency manifest Python, chỗ lưu CoreIOT artifacts và quy ước cộng tác. Chưa triển khai P01/P03/P04, nghiệp vụ firmware/Gateway/CoreIOT, FreeRTOS tasks của nhóm, OTA, TinyML, RuleChain, notification, local ThingsBoard, report hoặc video. Không suy diễn build PASS thành hardware PASS hay điểm số assignment. Các kết quả phần cứng và đăng nhập cloud phải được xác minh riêng.
