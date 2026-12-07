# IoT Assignment — HK261

Dự án IoT HK261 tại HCMUT. Firmware mặc định kiểm tra Serial trên YoloUNO. PC Gateway có đầu vào cho YoloUNO và phyphox, giao diện điều khiển tại PC, phát hiện chuyển động và kết nối CoreIOT qua MQTT Gateway API.

## Kiến trúc định hướng

Một YoloUNO ESP32-S3 với cảm biến ánh sáng và LED, một smartphone phyphox làm sensor node độc lập, PC Gateway và CoreIOT. PC Gateway gom dữ liệu hai node và định tuyến lệnh về YoloUNO. Hợp đồng bên dưới là bản P04 để Khang và Đạt review trước khi tích hợp thiết bị và cloud của nhóm.

## Cấu trúc hiện có

```text
firmware/yolo_uno/
  boards/yolo_uno.json   Board profile phục vụ build Serial
  src/main.cpp           setup() và loop() smoke test
  platformio.ini         Platform và USB CDC flags
gateway/
  config.example.toml   Cấu hình mẫu
  requirements.txt      Paho MQTT cho kết nối CoreIOT
  ui/                   Dashboard PC và lịch sử sự kiện
tests/test_gateway.py   Kiểm thử HTTP, RPC mô phỏng và mô hình chuyển động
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

## Chạy PC Gateway

Tại root repository:

```powershell
py -3.12 -m venv gateway/.venv
.\gateway\.venv\Scripts\python.exe -m pip install -r gateway/requirements.txt
Copy-Item gateway/config.example.toml gateway/config.local.toml
.\gateway\.venv\Scripts\python.exe -c "from secrets import token_urlsafe; print(token_urlsafe(24))"
```

Điền token vừa tạo vào `board.token` trong `gateway/config.local.toml` và cấu hình cục bộ của firmware. Khi thử board qua Wi-Fi, đặt `server.bind = "0.0.0.0"` và dùng IP của PC trên mạng LAN làm địa chỉ Gateway trong firmware. Dashboard vẫn mở trên PC qua loopback. Board, điện thoại và PC cần liên lạc được qua cùng mạng demo.

1. Trong phyphox mở **Acceleration (without g)**, bật **Allow remote access** và bấm chạy. Chép địa chỉ HTTP mà app hiển thị vào `phyphox.url`. Để điện thoại yên trong 12 cửa sổ đầu, khoảng 12 giây với cấu hình mẫu. [phyphox Remote Interface](https://phyphox.org/docs/remote-interface/)
2. Để chạy với CoreIOT, dùng device có bật **Is gateway**. Điền broker host, port, Gateway access token và TLS theo cấu hình tenant đã xác minh. Hai ID node và tên profile phải khớp với phần CoreIOT của nhóm. Giữ `coreiot.enabled = false` khi kiểm thử riêng trên PC. [ThingsBoard Gateway API](https://thingsboard.io/docs/reference/gateway-api/overview/)
3. Khởi động Gateway và mở dashboard tại `http://127.0.0.1:8088/`. Python cần chạy từ root của repo.

```powershell
.\gateway\.venv\Scripts\python.exe -m gateway --config gateway/config.local.toml
.\gateway\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Nếu chỉ chạy local, Gateway và test dùng Python standard library. Khi bật CoreIOT, `requirements.txt` cung cấp Paho MQTT cùng phiên bản đã dùng ở nhánh P03. File cấu hình cục bộ và SQLite mặc định được Git ignore.

## P04 · giao tiếp Gateway v1

Các ID mặc định đề xuất là `desk-board` và `desk-phone`. Đội review tên ID, profile, GPIO, broker và giới hạn thời gian của widget trước khi dùng cấu hình chung. GPIO do firmware xác định.

| Luồng | Giao tiếp | Dữ liệu hoặc kết quả |
|---|---|---|
| YoloUNO → PC | `POST /api/v1/devices/{board-id}/telemetry` | JSON `{"light_raw":1200,"led_on":false}`. Giá trị ADC 12 bit từ 0 đến 4095, với trạng thái LED boolean. HTTP 202 trả `ts` theo đồng hồ PC, Unix ms. |
| PC → YoloUNO | Board gọi `GET /api/v1/devices/{board-id}/commands/next` | HTTP 204 khi trống. HTTP 200 trả `{"id":"…","method":"setLed","params":{"enabled":true}}`. Đề xuất poll mỗi 250–500 ms. |
| YoloUNO → PC | `POST /api/v1/devices/{board-id}/commands/{id}/ack` | Sau khi áp dụng trạng thái, gửi `{"ok":true,"led_on":true}`. Khi thao tác lỗi gửi `{"ok":false}`. Poll có thể trả lại cùng ID đến khi ACK hoặc hết hạn. Cùng ID và trạng thái nên được xử lý lặp an toàn. |
| PC → phyphox | `GET /get?acc_time&accX&accY&accZ` | Lấy mẫu cuối của từng buffer khi thí nghiệm đang chạy. `acc_x`, `acc_y`, `acc_z` dùng m/s² và `phone_elapsed_s` là thời gian tương đối trong thí nghiệm. Timestamp cloud do PC đặt. |
| PC → CoreIOT | QoS 1, `v1/gateway/connect`, `v1/gateway/telemetry`, `v1/gateway/disconnect` | Đăng ký mỗi `device` và `type` khi kết nối. Bản tin telemetry gộp theo ID thành `{"desk-board":[{"ts":…,"values":{…}}],"desk-phone":[…]}`. |
| CoreIOT ↔ PC | `v1/gateway/rpc` hai chiều | Widget gửi `setLed` cho board, với `params` boolean hoặc object có `enabled`. Gateway trả đúng `device` và `id` của RPC. Thành công trả `{"success":true,"led_on":true,"duration_ms":…}` sau ACK. Lỗi trả `{"success":false,"error":"device_timeout"}` hoặc mã lỗi tương ứng. |

Các route của board yêu cầu `Authorization: Bearer <board.token>`. POST dùng `Content-Type: application/json`. HTTP 401 báo thiếu/xác thực sai, 400 báo body sai, 404 báo ID không tồn tại, 409 báo lệnh đã hết hạn hoặc ACK không khớp. Timeout mặc định 5 giây, nên đặt timeout widget ít nhất 10 giây. Lệnh là đặt trạng thái tuyệt đối để lần gửi lại cùng ID không đảo LED ngoài ý muốn.

Gateway ghi độ trễ lệnh từ lúc xếp hàng đến khi nhận ACK tại PC. Mẫu chờ CoreIOT nằm trong RAM, giới hạn 1.000 mẫu. Sau khi kết nối lại, Gateway đăng ký hai node và gửi lại hàng đợi, với timestamp giữ nguyên cho lần gửi lại. Bộ đếm dropped hiển thị trên dashboard khi hàng đợi đầy. CoreIOT UI cần được kiểm tra riêng để xác nhận dữ liệu đã hiển thị sau PUBACK.

## Demo và thu minh chứng

| Tiêu chí | Cảnh cần quay | Minh chứng để đưa vào báo cáo |
|---|---|---|
| T08 | Cả hai node có dữ liệu trên CoreIOT. Bật/tắt LED từ widget và quay LED thật cùng kết quả RPC. | Video, telemetry của hai node, kết quả ACK, log trường hợp hết hạn khi board mất kết nối. |
| T09 | Giữ điện thoại yên đến hết hiệu chuẩn, di chuyển rồi để yên. Qua dashboard cloud kiểm tra `motion_event` và `motion_active`. | Trạng thái baseline, ngưỡng học được, timestamp sự kiện và bản ghi trên CoreIOT. Mô hình dùng RMS mỗi 5 mẫu và median/MAD học từ 12 cửa sổ nền. |
| T10 | Đổi mức sáng thật và bấm **Turn on** hoặc **Turn off** trên dashboard PC. | Đồ thị, trạng thái LED và xác nhận lệnh. |
| T15 | Mở Gateway trên CoreIOT và đối chiếu hai node theo ID và timestamp. Dừng/kết nối lại, kiểm tra dữ liệu tiếp tục xuất hiện. | Danh sách hai node, hình ảnh trước/sau và log đăng ký lại. |
| N06, dự phòng | Cho điện thoại tạo sự kiện, khởi động lại Gateway, xem log vẫn còn và xuất CSV. | Video giao diện tự phát hiện và lưu sự kiện, kèm CSV ghi được. |

Mỗi test phần cứng lặp ít nhất ba lần cho báo cáo. Đo độ trễ lệnh từ `duration_ms`, ghi điều kiện mạng và nêu điểm đo. Video cần phân biệt test phần mềm dùng MQTT mô phỏng với thiết bị và CoreIOT thật. Khi quay, lấy cảnh kết quả và tránh hiển thị token trong cấu hình.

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

## Phạm vi kiểm thử

Test Gateway chạy local HTTP thật và mô phỏng nguồn đo hoặc MQTT để kiểm tra luồng xử lý. Các mục nghiệm thu phần cứng và CoreIOT cần chạy với firmware YoloUNO, điện thoại phyphox và tenant thật. Firmware trên nhánh này vẫn là chương trình Serial của baseline.
