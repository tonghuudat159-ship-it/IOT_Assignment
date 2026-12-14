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

Baseline dùng chung cho bài tập lớn Internet of Things, HCMUT. Phase 02B chuẩn bị layout PlatformIO, optional libraries và compile/link probes; bản kiểm tra Serial hiện dùng môi trường `serial_smoke`. Không claim technology element, hardware hoặc production feature từ việc import thư viện. P03/P05 PR còn chờ review riêng.

PC Gateway có đầu vào cho YoloUNO và phyphox, giao diện điều khiển tại PC, phát hiện chuyển động và kết nối CoreIOT qua MQTT Gateway API.

## Kiến trúc định hướng

Một YoloUNO ESP32-S3 với cảm biến nhiệt độ/độ ẩm DHT20 qua I²C và LED, một smartphone phyphox làm sensor node độc lập, PC Gateway và CoreIOT. A07 runs separately. Không dùng ESP-NOW khi chưa có board thứ hai và quyết định của nhóm. PC Gateway gom dữ liệu hai node và định tuyến lệnh về YoloUNO. GPIO và cấu hình tenant thật chờ nhóm xác nhận.

## Cấu trúc hiện có

```text
firmware/yolo_uno/
  boards/yolo_uno.json    ESP32-S3 Serial build profile
  include/               Firmware declarations/configuration khi có nội dung thật
  lib/                   Six optional vendored libraries + library_inventory.json
  src/main.cpp           Main FreeRTOS firmware entry point
  test/serial_boot/      Phase 00 serial heartbeat
  test/                  Firmware compile/link probes, never upload
  library_deps.ini       Exact optional registry pins
  platformio.ini         Main firmware and compatibility environments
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
- ESP32 platform được pin `platformio/espressif32@6.12.0`, Arduino ESP32 2.0.17. The default firmware uses the pinned TinyML library. Optional probe dependencies are listed below.
- Board profile: ESP32-S3 240 MHz, QIO 80 MHz, flash profile 8 MB, USB native CDC, PSRAM chưa bật. Variant `esp32s3` của framework chỉ phục vụ Serial, **không phải mapping GPIO YoloUNO**. Không sử dụng các pin mặc định của variant này để nối sensor/LED.
- Cấu hình cũ dùng variant ATOMS3 đã được thay. [Ví dụ OhStem](https://wiki.ohstem.vn/orc_bot/arduino_platformio/cau_hinh_project) nêu profile 8 MB; [trang sản phẩm](https://ohstem.vn/san-pham/yolo-uno/) có thông số flash không thống nhất. Cần kiểm tra module và flash thật trước upload. Build thành công không xác nhận revision board, flash hay PSRAM thực tế.
- Use a data-capable USB-C cable. Confirm the actual serial port before uploading.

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
.\.venv-pio\Scripts\pio.exe run -d firmware/yolo_uno -e serial_smoke
```

Môi trường `.venv-pio/` đã được ignore. Không commit môi trường Python.

## Serial heartbeat check

Use the `serial_smoke` environment to check USB and Serial independently. Use the [main firmware steps](#full-demo-on-yolouno) to run the integrated application.

```powershell
pio run -d firmware/yolo_uno -e serial_smoke
pio device list
```

Trước flash, xác định đúng board/COM bằng cách rút/cắm cáp, kiểm tra flash/revision và xin phép người đang sử dụng board vì upload ghi đè firmware hiện tại. Không chọn cổng Bluetooth. Thay `COMx` bằng cổng thực tế:

```powershell
pio run -d firmware/yolo_uno -e serial_smoke -t upload --upload-port COMx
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

Branch này đặt các chức năng đang có trên **một firmware** `e05_gateway`: DHT20 đọc mỗi 5 giây, web trên YoloUNO phục vụ `/`, `GET /api/status`, `POST /api/led`; board gửi nhiệt độ/độ ẩm và trạng thái LED lên PC Gateway, poll lệnh `setLed` và ACK. Web và Gateway dùng cùng đối tượng sensor/LED. Dashboard trên board và PC đều hiển thị °C/% RH bằng tiếng Anh. `e01_dht20_live` chỉ dùng để kiểm tra DHT20/LED qua Serial khi có board; `e04_web` kiểm tra web riêng. The standalone Serial heartbeat is available under `serial_smoke`.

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

## Chạy PC Gateway

Tại root repository:

```powershell
py -3.12 -m venv gateway/.venv
.\gateway\.venv\Scripts\python.exe -m pip install -r gateway/requirements.txt
if (!(Test-Path gateway/config.local.toml)) { Copy-Item gateway/config.example.toml gateway/config.local.toml }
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

## C01: CoreIOT profiles and provisional device mapping

C01 is **partial; peer review is pending**. On 7 December 2026, we created and reopened two profiles in the assignment CoreIOT tenant: `IoT261 Board` and `IoT261 Phone`. Their native exports are in `coreiot/device_profiles/`. Both use `DEFAULT` transport, disabled standalone provisioning, and no custom alarms, dashboard or rule chain. The tenant default and P03 profiles were preserved.

`coreiot/devices/provisioning_manifest.json` records the provisional mapping from [P04 PR #54](https://github.com/tonghuudat159-ship-it/IOT_Assignment/pull/54), pinned to `36d4b72a85b761183efdc3c3b0a956cbcf608748`. Dat authorized using this proposal temporarily; team approval is still pending. This file is a team-maintained handoff manifest, not an importable CoreIOT export.

| Component | Proposed device name | Saved profile | Registration |
|---|---|---|---|
| YoloUNO ESP32-S3 | `desk-board` | `IoT261 Board` | Pending Gateway registration |
| Smartphone / phyphox | `desk-phone` | `IoT261 Phone` | Pending Gateway registration |
| PC Gateway | Pending Viết's configuration | Pending | Not created in C01 |

P04 connects downstream identities using `v1/gateway/connect`, with `device` set to the device name and `type` set to its profile name. Viết must configure the real Gateway, its access token, TLS connection and server-side registration checks in G02/G03. Avoid manually creating duplicate downstream devices. The Gateway token is the MQTT username and belongs only in ignored local configuration. Keep certificate verification enabled. These profile exports contain no credentials.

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

## Demo và thu minh chứng

| Tiêu chí | Cảnh cần quay | Minh chứng để đưa vào báo cáo |
|---|---|---|
| E03 / G03 | Disable timed runs in phyphox. Use Start measurement and Stop measurement on the PC, then repeat through CoreIOT. A paused phone reports `measuring=false` and stays reachable for the next start. | Record the phone screen and Gateway log with the device and RPC ID. |
| T08 | Cả hai node có dữ liệu trên CoreIOT. Bật/tắt LED từ widget và quay LED thật cùng kết quả RPC. | Video, telemetry của hai node, kết quả ACK, log trường hợp hết hạn khi board mất kết nối. |
| T09 | Giữ điện thoại yên đến hết hiệu chuẩn, di chuyển rồi để yên. Qua dashboard cloud kiểm tra `motion_event` và `motion_active`. | Trạng thái baseline, ngưỡng học được, timestamp sự kiện và bản ghi trên CoreIOT. Mô hình dùng RMS mỗi 5 mẫu và median/MAD học từ 12 cửa sổ nền. |
| T10 | Show the DHT20 readings and control the LED from the PC. | Record readings, LED and Gateway acknowledgement. |
| T15 | Mở Gateway trên CoreIOT và đối chiếu hai node theo ID và timestamp. Dừng một node quá thời gian chờ khi Gateway vẫn chạy, rồi cho node gửi dữ liệu lại. Lặp lại sau khi MQTT kết nối lại. | Trạng thái node và dữ liệu trên tenant trước/sau, cùng log connect/disconnect của Gateway. |
| N06, dự phòng | Cho điện thoại tạo sự kiện, khởi động lại Gateway, xem log vẫn còn và xuất CSV. | Video giao diện tự phát hiện và lưu sự kiện, kèm CSV ghi được. |

Mỗi test phần cứng lặp ít nhất ba lần cho báo cáo. Đo độ trễ lệnh từ `duration_ms`, ghi điều kiện mạng và nêu điểm đo. Video cần phân biệt test phần mềm dùng MQTT mô phỏng với thiết bị và CoreIOT thật. Khi quay, lấy cảnh kết quả và tránh hiển thị token trong cấu hình.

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

Default `pio run -d firmware/yolo_uno` builds the integrated `yolo_uno` application. Các compatibility probes chỉ compile/link; **không upload**:

```powershell
pio run -d firmware/yolo_uno -e serial_smoke -j 2
pio run -d firmware/yolo_uno -e compat_network -e compat_peripherals -e compat_ota_sync -e compat_ota_async -j 2
pio run -d firmware/yolo_uno -e compat_tinyml -j 1
```

`src_dir=.` cùng source filter chọn đúng một entry point (src/main.cpp hoặc test group), không chạy probe trong firmware mặc định. `compat_network` dùng deep dependency discovery cho SDK conditional framework includes. Probes giữ API references bằng volatile false guard, không kết nối network/đọc sensor/bật OTA/inference. Baseline, network, peripherals và OTA sync/async đã compile/link PASS. TFLite1.0.0 resolve được và header probe object có, nhưng full library build/link chưa PASS (Windows gcc CreateProcess ở C sources); không gọi là compatible/runtime-ready. Header/link PASS không runtime/hardware PASS. LCD và TFLite limitations không được che bằng library source filters hoặc tắt warnings; kết quả chi tiết ngoài repo trong Phase02B docs.

Khi thêm library: xác định task/nhu cầu, upstream/version/license/transitives, kiểm duplicate headers/providers, pin rõ ràng, compile/link probe phù hợp, rồi mới activate trong task implementation đã review. Không include tất cả libraries trong main. Giữ notices và review nghĩa vụ license khi dùng/phân phối; không tự nâng latest. P04 chốt production interface/schema/IDs/error/timeout trước integration.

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

## P05 development and collaboration draft

The Development Contract v0.1 is ready for team review. It covers coding, Git collaboration, testing and evidence, interface reviews, and changes to the contract. The three approvals are pending. Dat prepared `Development_Contracts_v0.1_Review.zip` outside Git, and the team is tracking where to share it in [P05 issue #6](https://github.com/tonghuudat159-ship-it/IOT_Assignment/issues/6).

The [team board](https://github.com/users/tonghuudat159-ship-it/projects/1) tracks Backlog, Ready, In Progress, In Review, Blocked, and Done. The [GitHub issues](https://github.com/tonghuudat159-ship-it/IOT_Assignment/issues) map the 50 tracker tasks to their owners, reviewers, planned dates, dependencies, and acceptance evidence. Keep task allocation and scoring aligned with the tracker. Confirm the phone setup owner with the team. B01 and B02 remain as references to the superseding A03 and A04 tasks. The P03 probes have their own [PR #1](https://github.com/tonghuudat159-ship-it/IOT_Assignment/pull/1).

### Coding and interface review

Use lowerCamelCase for C/C++ functions and locals, PascalCase for types, and snake_case for files. In Python, use snake_case for functions and variables, PascalCase for types, and UPPER_SNAKE_CASE for constants. Use explicit timeouts for network calls and report input, connection, timeout, hardware, and internal failures clearly. Keep existing code formatting unless the task calls for a change.

P04 provides the current Gateway baseline. Viết coordinates interface changes with the producer and consumer. Record the reason, affected modules, compatibility impact, contract version, tests, and integration evidence before updating an interface. Put reviewed technical artifacts under `contracts/` when needed. Keep DHT20 integration pending Viết's Gateway review.

### PRs and acceptance evidence

Document open dependencies and the intended integration order in the PR. Use `Refs #issue` for work that still has open acceptance criteria. Review the changed behavior, interfaces, tests, and evidence with the assigned reviewer before merging. Record team approval separately from implementation status. The proposal to protect `main` still needs team agreement.

Choose tests that match the task. Record the test ID, environment, input, expected and actual results, status, and limitations. Label mock and synthetic results. Keep evidence outside Git and record the source commit, owner, time zone, clock source, and video timestamp where relevant. For acceptance, check the agreed contract, required build and hardware results, secrets, peer review, and AI-assisted work.

## Local configuration và secrets

Gateway dùng mẫu `gateway/config.example.toml` với giá trị trống cho credentials. Khi triển khai, chỉ commit mẫu cấu hình đã loại bỏ credentials; cấu hình thật dùng `.env`, `*.local.*` hoặc `secrets.*` đã ignore. Không đưa credentials vào build flags, Serial, export JSON, Git history, screenshot hay video. Xem `git diff --cached` và `git ls-files` trước commit; `.gitignore` không bảo vệ file đã tracked. Rà soát exports trong `coreiot/` trước thêm vào Git.

## Phạm vi kiểm thử

Firmware mặc định dùng Serial baseline. Các kết quả compile/link và giới hạn phần cứng nằm trong phần compatibility builds từ PR #53. Test Gateway dùng HTTP local và mô phỏng MQTT, nguồn đo và trình duyệt để kiểm tra luồng xử lý. Nghiệm thu phần cứng và CoreIOT cần firmware YoloUNO, điện thoại phyphox và tenant thật.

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

[C05 issue #25](https://github.com/tonghuudat159-ship-it/IOT_Assignment/issues/25) covers the command round trip, alarm handling, and configuration export. The runbook is based on C04 at `c5f2737`, which includes the C03 rule chain at `b29e20c`. The PC Gateway on `main` at `19d2a5c` still requires the original light payload. Wait for Viết to review and integrate the DHT20 change before commissioning.

### Checks on 12 December 2026

| Check | Observed result |
| --- | --- |
| DHT20 telemetry to CoreIOT | A software board posted `temperature_c=26.4`, `humidity_pct=58.2`, and `led_on` over loopback HTTP to Khang's DHT20 Gateway candidate at `247d4f1`. HTTP returned 202. The isolated P03 Gateway forwarded the sample over MQTT, and CoreIOT stored both readings under `IOT261_P03_TEST_NODE_A`. |
| CoreIOT command round trip | The isolated CoreIOT terminal sent `setLed true` and `setLed false`. The Gateway correlated RPC IDs 3 and 4 with distinct board command IDs, the simulated board polled and ACKed both through HTTP, and CoreIOT displayed successful replies for both. Latest telemetry reported `led_on=false` after the OFF request. The terminal sends a quoted JSON argument as a string, which correctly returned `invalid_params` in the first run. Use boolean parameters in that terminal. |
| C03 and C04 alarm handling | Reopened the live evidence from the C04 threshold test. The synthetic 35.0 °C and 80.0% RH sample on `IOT261_P03_TEST_DIRECT` created the Major temperature and Minor humidity alarms and delivered two Web notifications. Both history entries show Cleared after the separate 34.9 °C and 79.9% RH sample. |
| Configuration exports | Downloaded the live Board and Phone profiles, DHT20 dashboard, and C03 rule chain. All four matched their Git copies byte for byte on C01, C02, and C03. The existing C01/C02 validators and five C03 checks passed against these downloads. C04 notification settings are recorded in the C04 section. |

The cloud replay used an existing test Gateway and a simulated board. The production dashboard had empty DHT20 cards and no RPC target, the tenant inventory had no `desk-board` or `desk-phone`, and this workstation found only Bluetooth serial ports. Physical LED and phone control, production DHT20 telemetry, and production alarm delivery are pending. Screenshots, JSON exports, the SHA-256 comparison, and traces are stored with the local C05 evidence outside Git.

### Run the physical demo after G03 and E05 are ready

1. Verify Viết's reviewed Gateway accepts `temperature_c`, `humidity_pct`, and boolean `led_on` from Khang's YoloUNO firmware. Confirm the local Gateway settings, approved CoreIOT Gateway credentials, and the exact downstream device names `desk-board` and `desk-phone` with profiles `IoT261 Board` and `IoT261 Phone`. Configure credentials locally. Export the current profiles, dashboard, and rule chain before editing, and record the Board profile's current rule-chain assignment.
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
