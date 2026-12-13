# IoT Assignment — HK261

Baseline dùng chung cho bài tập lớn Internet of Things, HCMUT. Phase 02B chuẩn bị layout PlatformIO, optional libraries và compile/link probes; firmware mặc định vẫn chỉ Serial baseline. Không claim technology element, hardware hoặc production feature từ việc import thư viện. P03/P05 PR còn chờ review riêng.

PC Gateway có đầu vào cho YoloUNO và phyphox, giao diện điều khiển tại PC, phát hiện chuyển động và kết nối CoreIOT qua MQTT Gateway API.

## Kiến trúc định hướng

Một YoloUNO ESP32-S3 với cảm biến nhiệt độ/độ ẩm DHT20 qua I²C và LED, một smartphone phyphox làm sensor node độc lập, PC Gateway và CoreIOT. Local ThingsBoard chỉ là bonus riêng, chưa triển khai. Không dùng ESP-NOW khi chưa có board thứ hai và quyết định của nhóm. PC Gateway gom dữ liệu hai node và định tuyến lệnh về YoloUNO. GPIO và cấu hình tenant thật chờ nhóm xác nhận.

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
gateway/
  config.example.toml    Cấu hình mẫu
  requirements.txt       Paho MQTT cho kết nối CoreIOT
  ui/                    Dashboard PC và lịch sử sự kiện
tests/test_gateway.py   Kiểm thử HTTP, MQTT mô phỏng và mô hình chuyển động
tests/test_dashboard.js Kiểm thử trạng thái lệnh trên dashboard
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

## E01/E04/E05 · firmware DHT20, web và Gateway

Branch này đặt các chức năng đang có trên **một firmware** `e05_gateway`: DHT20 đọc mỗi 5 giây, web trên YoloUNO phục vụ `/`, `GET /api/status`, `POST /api/led`; board gửi nhiệt độ/độ ẩm và trạng thái LED lên PC Gateway, poll lệnh `setLed` và ACK. Web và Gateway dùng cùng đối tượng sensor/LED. Dashboard trên board và PC đều hiển thị °C/% RH bằng tiếng Anh. `e01_dht20_live` chỉ dùng để kiểm tra DHT20/LED qua Serial khi có board; `e04_web` kiểm tra web riêng. `src/main.cpp` vẫn là Serial baseline.

Sao chép `firmware/yolo_uno/include/e01_dht20_pins.example.h`, `e04_config.example.h`, `e05_config.example.h` thành các file `.local.h` cùng tên và thay **GPIO I²C1/LED đã xác minh** cùng Wi-Fi, IP LAN Gateway và bearer token thật. File local được Git ignore. Theo [OhStem DHT20](https://docs.ohstem.vn/en/latest/module/cam-bien/dht20.html), module dùng I²C 3,3 V; [ví dụ YoloUNO](https://docs.ohstem.vn/en/latest/yolo_uno/smart_home_uno/dht20.html) nối vào I2C1, nhưng số GPIO cần đối chiếu với board thật. Không dùng chân mẫu compile để nối dây.

```powershell
pio run -d firmware/yolo_uno -e e01_dht20_live
pio run -d firmware/yolo_uno -e e04_web
pio run -d firmware/yolo_uno -e e05_gateway
```

Chỉ upload sau khi có board và đã kiểm flash/pin. Từ PC mở `http://<board-ip>/` để xem °C/% RH và LED; mở `http://127.0.0.1:8088/` để xem Gateway. Firmware E05 gửi JSON `{"temperature_c":26.4,"humidity_pct":58.2,"led_on":false}` lên endpoint P04; mẫu DHT20 lỗi không được gửi. Board poll lệnh mỗi 0,5 giây, telemetry mỗi 2 giây, thử lại ACK sau lỗi mạng. Build và test mock không thay thế thử board→PC/LED thật.

HTTP client này tham khảo cách đặt timeout/Authorization và đóng kết nối trong [`ce_http_client.cpp` của dự án cũ](https://github.com/Thai-Khang-CE/esp32-freertos-tinyml-monitor/blob/08323205e7d0564c1893396d96ccdde187fb1f29/src/ce_http_client.cpp); endpoint/lệnh theo P04, còn telemetry đổi sang DHT20. Trên Windows, `ArduinoHttpClient` có `HttpClient.h` trùng tên không phân biệt hoa/thường với `HTTPClient.h` của ESP32; riêng env E05 dùng `lib_ignore = ArduinoHttpClient` để chọn đúng thư viện ESP32.

## E06: nạp firmware qua Wi-Fi từ web YoloUNO

Môi trường `e06_web_ota` giữ E01 DHT20, E04 dashboard và E05 Gateway, đồng thời thêm trang **`http://<board-ip>/ota`**. Từ PC cùng LAN, mở trang này bằng trình duyệt, đăng nhập bằng tài khoản OTA rồi chọn file `firmware.bin` do PlatformIO build. Board ghi image vào OTA app slot còn lại, trả kết quả và khởi động lại sau 2 giây. Trang `/ota` và `GET /api/ota/status` cho xem version đang chạy, flash nhận diện và kích thước slot; trang dashboard có liên kết **Firmware update**. Đây là upload **PC → web server trên YoloUNO**, không đi qua PC Gateway, CoreIOT hoặc USB trong lần cập nhật OTA. Lần nạp firmware có OTA ban đầu vẫn phải qua USB.

Profile hiện tại dùng `default_8MB.csv` của Arduino-ESP32: `ota_0` và `ota_1` mỗi slot `0x330000` (3.342.336 byte), có `otadata`. E06 chỉ cho upload khi runtime thấy đủ hai slot và cả hai nằm trong dung lượng flash nhận diện; cũng kiểm kích thước file, số byte thực nhận và kết quả `Update.end()`. Build/link E06 với cấu hình tạm PASS, image 820.416 byte; **chưa có board nên chưa xác nhận dung lượng flash hoặc chạy OTA thật**. [Datasheet ESP32-S3](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf) nêu nhiều biến thể flash; [OhStem mô tả YoloUNO 16 MB](https://wiki.ohstem.vn/yolo_uno/yolo_uno_khoi_lenh/gioi_thieu_yolo_uno), còn board profile repo đang là 8 MB. Xác minh flash bằng `esptool flash_id` và ảnh chip/module trên board thật trước lần flash USB. Nếu board dưới 8 MB, không nạp profile này; sửa board profile và partition trước.

Khi có board, copy `e06_config.example.h` thành `firmware/yolo_uno/include/e06_config.local.h`, điền tên đăng nhập, mật khẩu riêng ít nhất 16 ký tự và `E06_FIRMWARE_VERSION`. Giữ file local ngoài Git. Trình duyệt gửi upload với Basic authentication trên HTTP, nên chỉ dùng mạng Wi-Fi demo được kiểm soát, không mở port OTA ra Internet. Đường upload yêu cầu request từ trang OTA cùng origin; file sai, quá slot, thiếu byte hoặc lỗi flash sẽ không kích hoạt reboot.

```powershell
# 1. Sau khi xác minh flash, chân I²C/LED và điền e04/e05/e06_config.local.h:
pio run -d firmware/yolo_uno -e e06_web_ota
pio run -d firmware/yolo_uno -e e06_web_ota -t upload --upload-port COMx
pio device monitor --port COMx --baud 115200

# 2. Đổi E06_FIRMWARE_VERSION từ e06-v1 thành e06-v2, build lại:
pio run -d firmware/yolo_uno -e e06_web_ota
# Chọn firmware/yolo_uno/.pio/build/e06_web_ota/firmware.bin trên http://<board-ip>/ota
```

Sau OTA, mở lại `/ota`, kiểm version v2, rồi kiểm `/`, DHT20, LED và Gateway. Lưu log Serial, ảnh version trước/sau, kích thước binary, partition table và video upload qua Wi-Fi cho A09/T14. Nếu bản mới không khởi động, khôi phục qua USB bằng firmware v1 đã lưu; nhánh này chưa cấu hình bootloader rollback tự động. Không claim T14 trước khi chạy v1 → v2 trên board thật.

## TinyML DHT20: phạm vi tái sử dụng

Repo cũ có [`src/dht_anomaly_model.h`](https://github.com/Thai-Khang-CE/esp32-freertos-tinyml-monitor/blob/08323205e7d0564c1893396d96ccdde187fb1f29/src/dht_anomaly_model.h) chứa model TFLite 3.568 byte và hằng số chuẩn hóa cho nhiệt độ/độ ẩm, cùng [`src/tinyml.cpp`](https://github.com/Thai-Khang-CE/esp32-freertos-tinyml-monitor/blob/08323205e7d0564c1893396d96ccdde187fb1f29/src/tinyml.cpp) gọi interpreter. Không thấy dataset, script huấn luyện hay metric trong repo ở commit đó; tài liệu cũ còn nhắc file `ce_tinyml_task.cpp` không có trong tree. Vì vậy model là nguồn tham khảo cho branch A02 riêng, chưa nhập vào E01/E04/E05/E06 và chưa claim đã chạy TinyML trên YoloUNO hoặc đạt T04/T05. Cần xác minh input 2 float, normalization, ops, tensor arena, build/link và inference với DHT20 thật, rồi bổ sung provenance/metric của model.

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
node --test tests/test_dashboard.js
```

Gateway local và test Python dùng standard library. Lệnh kiểm thử dashboard dùng Node.js. Khi bật CoreIOT, `requirements.txt` cung cấp Paho MQTT cùng phiên bản đã dùng ở nhánh P03. File cấu hình cục bộ và SQLite mặc định được Git ignore.

## P04 · giao tiếp Gateway v1

Các ID mặc định đề xuất là `desk-board` và `desk-phone`. Đội review tên ID, profile, GPIO, broker và giới hạn thời gian của widget trước khi dùng cấu hình chung. GPIO do firmware xác định.

| Luồng | Giao tiếp | Dữ liệu hoặc kết quả |
|---|---|---|
| YoloUNO → PC | `POST /api/v1/devices/{board-id}/telemetry` | JSON `{"temperature_c":26.4,"humidity_pct":58.2,"led_on":false}`. DHT20 gửi °C trong -40…80 và % RH trong 0…100; HTTP 202 trả `ts` theo đồng hồ PC, Unix ms. |
| PC → YoloUNO | Board gọi `GET /api/v1/devices/{board-id}/commands/next` | HTTP 204 khi trống. HTTP 200 trả `{"id":"…","method":"setLed","params":{"enabled":true}}`. Đề xuất poll mỗi 250–500 ms. |
| YoloUNO → PC | `POST /api/v1/devices/{board-id}/commands/{id}/ack` | Sau khi áp dụng trạng thái, gửi `{"ok":true,"led_on":true}`. Khi thao tác lỗi gửi `{"ok":false}`. Poll có thể trả lại cùng ID đến khi ACK hoặc hết hạn. Cùng ID và trạng thái nên được xử lý lặp an toàn. |
| CoreIOT → desk-phone | Two-way RPC `setMeasuring` | Send boolean `true` to start or `false` to stop. The Gateway calls [phyphox](https://phyphox.org/docs/remote-interface/) via `/control?cmd=start` or `/control?cmd=stop` and checks `/get` for the requested measuring state. The reply includes `success` and either `measuring` plus `duration_ms` or an error. |
| PC → phyphox | `GET /get?acc_time&accX&accY&accZ` | Lấy mẫu cuối của từng buffer khi thí nghiệm đang chạy. `acc_x`, `acc_y`, `acc_z` dùng m/s² và `phone_elapsed_s` là thời gian tương đối trong thí nghiệm. Timestamp cloud do PC đặt. |
| PC → CoreIOT | QoS 1, `v1/gateway/connect`, `v1/gateway/telemetry`, `v1/gateway/disconnect` | Gateway gửi `device` và `type` khi nhận dữ liệu mới của node. Khi node quá thời gian chờ dữ liệu, Gateway gửi disconnect. Bản tin telemetry gộp theo ID thành `{"desk-board":[{"ts":…,"values":{…}}],"desk-phone":[…]}`. |
| CoreIOT ↔ PC | `v1/gateway/rpc` hai chiều | Widget gửi `setLed` cho board, với `params` boolean hoặc object có `enabled`. Gateway trả đúng `device` và `id` của RPC. Thành công trả `{"success":true,"led_on":true,"duration_ms":…}` sau ACK. Lỗi trả `{"success":false,"error":"device_timeout"}` hoặc mã lỗi tương ứng. |

Các route của board yêu cầu `Authorization: Bearer <board.token>`. POST dùng `Content-Type: application/json`. HTTP 401 báo thiếu/xác thực sai, 400 báo body sai, 404 báo ID không tồn tại, 409 báo lệnh đã hết hạn hoặc ACK không khớp. Timeout mặc định 5 giây, nên đặt timeout widget ít nhất 10 giây. Lệnh là đặt trạng thái tuyệt đối để lần gửi lại cùng ID không đảo LED ngoài ý muốn.

Gateway ghi độ trễ lệnh từ lúc xếp hàng đến khi nhận ACK tại PC. ID và profile trong cấu hình xác định danh tính node. Gateway gửi connect khi nhận được mẫu mới, gửi disconnect khi node quá `offline_timeout` (mặc định 6 giây), và gửi connect khi node có dữ liệu trở lại. Khi MQTT kết nối lại, Gateway thông báo lại các node còn dữ liệu mới. Mẫu chờ CoreIOT nằm trong RAM, giới hạn 1.000 mẫu. Mẫu của node offline được giữ để gửi khi node phục hồi, trong khi node online vẫn gửi bình thường. Timestamp gốc được giữ khi gửi lại. Bộ đếm dropped hiển thị khi hàng đợi đầy. Kiểm tra kết quả hiển thị và trạng thái node trên tenant CoreIOT thật.

## Demo và thu minh chứng

| Tiêu chí | Cảnh cần quay | Minh chứng để đưa vào báo cáo |
|---|---|---|
| E03 / G03 | Disable timed runs in phyphox. Use Start measurement and Stop measurement on the PC, then repeat through CoreIOT. A paused phone reports `measuring=false` and stays reachable for the next start. | Record the phone screen and Gateway log with the device and RPC ID. |
| T08 | Cả hai node có dữ liệu trên CoreIOT. Bật/tắt LED từ widget và quay LED thật cùng kết quả RPC. | Video, telemetry của hai node, kết quả ACK, log trường hợp hết hạn khi board mất kết nối. |
| T09 | Giữ điện thoại yên đến hết hiệu chuẩn, di chuyển rồi để yên. Qua dashboard cloud kiểm tra `motion_event` và `motion_active`. | Trạng thái baseline, ngưỡng học được, timestamp sự kiện và bản ghi trên CoreIOT. Mô hình dùng RMS mỗi 5 mẫu và median/MAD học từ 12 cửa sổ nền. |
| T10 | Đổi mức sáng thật và bấm **Turn on** hoặc **Turn off** trên dashboard PC. | Đồ thị, trạng thái LED và xác nhận lệnh. |
| T15 | Mở Gateway trên CoreIOT và đối chiếu hai node theo ID và timestamp. Dừng một node quá thời gian chờ khi Gateway vẫn chạy, rồi cho node gửi dữ liệu lại. Lặp lại sau khi MQTT kết nối lại. | Trạng thái node và dữ liệu trên tenant trước/sau, cùng log connect/disconnect của Gateway. |
| N06, dự phòng | Cho điện thoại tạo sự kiện, khởi động lại Gateway, xem log vẫn còn và xuất CSV. | Video giao diện tự phát hiện và lưu sự kiện, kèm CSV ghi được. |

Mỗi test phần cứng lặp ít nhất ba lần cho báo cáo. Đo độ trễ lệnh từ `duration_ms`, ghi điều kiện mạng và nêu điểm đo. Video cần phân biệt test phần mềm dùng MQTT mô phỏng với thiết bị và CoreIOT thật. Khi quay, lấy cảnh kết quả và tránh hiển thị token trong cấu hình.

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

Gateway dùng mẫu `gateway/config.example.toml` với giá trị trống cho credentials. Khi triển khai, chỉ commit mẫu cấu hình đã loại bỏ credentials; cấu hình thật dùng `.env`, `*.local.*` hoặc `secrets.*` đã ignore. Không đưa credentials vào build flags, Serial, export JSON, Git history, screenshot hay video. Xem `git diff --cached` và `git ls-files` trước commit; `.gitignore` không bảo vệ file đã tracked. Rà soát exports trong `coreiot/` trước thêm vào Git.

## Phạm vi kiểm thử

Firmware mặc định dùng Serial baseline. Các kết quả compile/link và giới hạn phần cứng nằm trong phần compatibility builds từ PR #53. Test Gateway dùng HTTP local và mô phỏng MQTT, nguồn đo và trình duyệt để kiểm tra luồng xử lý. Nghiệm thu phần cứng và CoreIOT cần firmware YoloUNO, điện thoại phyphox và tenant thật.
