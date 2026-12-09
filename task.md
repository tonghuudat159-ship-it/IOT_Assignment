# Công việc của Khang — IoT 261

> Cập nhật kế hoạch: 2026-12-09. Đây là checklist triển khai, **chưa phải bằng chứng hoàn thành**. Làm lần lượt từ trên xuống; sau mỗi mục nhỏ, đưa diff, kết quả kiểm tra và bằng chứng thật để review rồi mới chuyển mục tiếp theo. Đánh dấu `[x]` chỉ khi điều kiện nghiệm thu của mục đó đã đạt.

**Quyết định 2026-12-09:** Khang chuyển cảm biến chính từ ánh sáng sang **DHT20 (nhiệt độ/độ ẩm, I²C)**. Branch PR `feat/khang-dht20-app` dựa trên bản P04 mới nhất của Viết, chứa E01/E04/E05 và schema/UI Gateway DHT20, không mang code cảm biến ánh sáng cũ. Branch `feat/khang-e06-ota` sẽ bổ sung OTA sau branch này. Các branch `feat/khang-dht20-integration`, `feat/khang-e06-web-ota` và branch ánh sáng cũ chỉ giữ lịch sử; không dùng làm head PR mới. Chưa có board nên mọi kiểm thử phần cứng, T07/T08/T04/T14 vẫn chưa nghiệm thu.

**Việc tiếp theo theo thứ tự:** (1) Viết review contract DHT20 và merge branch `feat/khang-dht20-app` sau P04; (2) review/merge `feat/khang-e06-ota`; (3) xác minh chân I²C1/LED và flash khi nhận board, chạy P02/E01 thật; (4) chạy E04/E05/E06 board→PC và OTA v1→v2; (5) quay lại E02/E03 với phyphox và phone RPC; (6) tiếp tục TinyML trên branch riêng. Mỗi bước cần log/ảnh/video thật trước khi đánh dấu hoàn tất.

**Kiểm tra branch PR DHT20:** 10/10 test Gateway và 3/3 test dashboard PASS trên nền P04 mới của Viết; PlatformIO build/link `e01_dht20_live`, `e04_web`, `e05_gateway` PASS với cấu hình tạm chỉ dùng để biên dịch, đã xóa sau build. Chưa flash, chưa thử board/phone/CoreIOT thật.

## 1. Nguồn yêu cầu và phạm vi

- **Yêu cầu chính thức:** [`Project_Annoucement_IoT (1).pdf`](../Project_Annoucement_IoT%20(1).pdf), trang 1–4: dùng CoreIOT và ESP32-S3 YoloUNO, nhiều thiết bị cùng hoạt động, chứng minh từng mã T/N muốn nhận điểm; nộp PDF theo mẫu, mã nguồn GitHub, video 5–10 phút được khuyến nghị. Báo cáo cần bảng tự đánh giá công nghệ, bảng phân công, tài liệu tham khảo và khai báo mức dùng AI. Hạn nộp chính thức là **tuần 16 trên LMS**; kiểm tra ngày/giờ cụ thể trên LMS.
- **Phân công nội bộ:** [`IoT 261 — Task Assignment & Evidence Tracker.xlsx`](../IoT%20261%20%E2%80%94%20Task%20Assignment%20%26%20Evidence%20Tracker.xlsx), chủ yếu sheet `Team Tasks`, đối chiếu `Scoring & Evidence`, `Report Checklist`, `Video & Git Evidence`. [Bản sao đã cập nhật giao thức P04](../outputs/p04/IoT%20261%20-%20Task%20Assignment%20%26%20Evidence%20Tracker%20-%20P04%20aligned.xlsx) sửa E05/Q01 và dòng Chương 3, giữ bản gốc để đối chiếu. Các ngày 26/11–13/12 trong tracker là mốc nội bộ đã lập trước ngày cập nhật này; xác nhận lại lịch với nhóm, không xem là hạn LMS.
- **Phạm vi Khang:** một YoloUNO ESP32-S3 + DHT20/LED thật; điện thoại phyphox là sensor node độc lập qua Wi-Fi; PC Gateway/CoreIOT do Viết/Đạt phụ trách. Khang xây phần firmware, phone proof, giao diện HTTP trên board, OTA, kiểm thử giao thức, phần báo cáo tương ứng và quay demo. Khang cũng review các đầu việc liên thông được liệt kê ở mục 4.
- **Điểm có thể claim khi có chứng cứ:** T07 (web server trên ESP32), phần thiết bị của T08 (PC Gateway do Viết tích hợp), T14 (OTA), và T04 nếu model TinyML do Viết xuất chạy thật trên board. T05 thuộc Viết. **T06 ESP-NOW không thể claim với một board và điện thoại Wi-Fi.** T03 BLE là tùy chọn riêng, chỉ claim khi có truyền dữ liệu BLE thật.
- Repo hiện tại mới có firmware Serial baseline; `gateway/requirements.txt` chưa có dependency vận hành, `coreiot/` chưa có cấu hình. Tracker ghi `Not started` cho nhiều mục nhưng repo đã có baseline/setup; xác minh lại trạng thái từng task trước khi sửa tracker.

## 2. Quy tắc thực hiện theo thứ tự

1. Mỗi bước dưới đây là một đơn vị review nhỏ: ghi **file thay đổi, cách chạy/kiểm tra, expected/actual, ảnh/log/video nếu cần, hạn chế còn lại**. Không đổi trạng thái task hoặc claim điểm từ build thành công đơn thuần.
2. Giữ nguyên `firmware/yolo_uno/src/main.cpp` Serial baseline cho tới khi bước tương ứng bắt đầu. **Mỗi task triển khai chức năng/tài liệu của Khang dùng một branch riêng** (`feat/khang-<id>-<mô-tả>` hoặc `docs/test` tương ứng); review P04 của Viết không cần branch Khang. Chia commit theo phần code, kiểm thử, hướng dẫn và báo khi một task đạt điều kiện review. Task phụ thuộc lấy base từ task đã được tích hợp hoặc ghi rõ quan hệ branch nếu phải xếp chồng. Dùng commit thật của người thực hiện; không đưa token, Wi-Fi password, dữ liệu riêng hoặc ảnh/video thô vào Git.
3. Chỉ thực hiện bước phụ thuộc sau khi đầu vào từ Viết/Đạt đã có và được review. Khi thiếu board, điện thoại, tài khoản CoreIOT hoặc model export, ghi `Blocked` cùng thông tin cần nhận; có thể chuẩn bị code/mock nhưng không đánh dấu nghiệm thu hardware.
4. Lưu bằng chứng ngoài repo theo quy ước nhóm; trong PR/báo cáo chỉ dẫn đường link hoặc source permalink đã kiểm tra quyền truy cập. Ghi AI assistance thực tế vào `AI Use Register`.

## 3. Checklist của Khang (thứ tự triển khai)

### 01. P02 — Kiểm kê và xác minh thiết bị (P0)

**Trạng thái 2026-12-09: đang chờ phần cứng; theo yêu cầu của Khang, chuyển sang P04 trong lúc chờ.** Branch `feat/khang-p02-hardware-inventory` đã có hai commit `7ee91ec` (probe Serial) và `f90b404` (hướng dẫn); `hardware_inventory` và baseline build PASS. Máy chỉ thấy COM4/COM5 Bluetooth, chưa có YoloUNO. OhStem ghi flash 16 MB và 4 MB ở hai chỗ khác nhau; profile repo là 8 MB. Chưa upload, chưa xác minh chân/cảm biến/LED/phone nên các checkbox P02 vẫn để trống.

- [ ] **01.1** Ghi model/revision YoloUNO, flash/PSRAM thực tế, chân I²C1 đúng board; kiểm kê DHT20, LED, cáp data, nguồn, điện thoại. Chụp BOM và ảnh phần cứng.
- [ ] **01.2** Build Serial baseline bằng PlatformIO; xác định đúng cổng, flash thử board thật và lưu log `[BOOT]`/`[HEARTBEAT]`. Chỉ upload khi board đang được phép sử dụng; giữ firmware khôi phục.
- [ ] **01.3** Đọc DHT20 thật qua Serial, thay đổi điều kiện nhiệt/ẩm và ghi ít nhất hai mẫu hợp lệ; xác nhận LED bật/tắt được. Kiểm tra điện thoại và PC cùng LAN, phyphox trả dữ liệu gia tốc khi điện thoại di chuyển.
- **Review:** Viết. **Xong khi:** board chạy firmware thật, sensor/LED phản ứng, điện thoại trả dữ liệu thật. **Bằng chứng:** BOM, ảnh nối dây, log Serial, màn hình phyphox và HTTP response. **Lưu ý:** profile PlatformIO hiện chỉ xác nhận Serial, chưa xác nhận GPIO YoloUNO.

### 02. P04 — Review hợp đồng dữ liệu do Viết viết (điều kiện mở khóa)

**Review Khang đã làm, không giữ branch riêng theo yêu cầu.** Bảy test local của branch Viết PASS. Khang chọn board gửi telemetry lên PC và poll lệnh từ PC; vẫn giữ phone RPC start/stop. E05/Q01 đã được sửa trong bản sao tracker P04. Viết/Đạt cần xác nhận implementation và CoreIOT tenant trước khi coi P04 được nhóm approve.

- [x] **02.1** Đối chiếu sơ đồ luồng và schema với một board + một phone: device IDs khác nhau, đơn vị/kiểu dữ liệu, timestamp, lỗi/timeout, địa chỉ LAN, chiều uplink/downlink, lệnh LED và phone start/stop.
- [ ] **02.2** Chốt endpoint, HTTP method, JSON response, ACK/error và xác thực trước khi code E04/E05; lưu contract có version trong repo theo P04. Nếu CoreIOT Gateway/RPC chưa được Đạt xác minh ở P03, ghi rõ phần chưa chốt.
- **Review:** Khang là reviewer của P04. **Xong khi:** Viết và Khang cùng dùng được một contract cụ thể; không tự coi draft là đã được nhóm duyệt.

### 03. E01 — Driver DHT20 và LED (P0)

**Trạng thái 2026-12-09: đã chuẩn bị E01 trên branch `feat/khang-e01-light-led`**: driver (`5bb50d4`), compile probe (`264a927`), hướng dẫn (`1e1d91e`), chương trình kiểm tra phần cứng cấu hình chân local (`add4879`), bổ sung datasheet và bước chạy (`b9ec348`). Build/link `e01_driver`, `e01_live` (chỉ với chân giả tạm trong file local, không upload) và baseline `yolo_uno` đều PASS. Khang xác nhận cảm biến [OhStem GL5528 analog](https://docs.ohstem.vn/en/latest/cam-bien/anh-sang.html), nguồn 3.3 V, SIG analog. Chưa có YoloUNO/LED nên phần nối dây, log và kiểm tra thật vẫn chờ. E02 đã có code trên branch riêng nhưng tạm dừng để ưu tiên E01.

**Hướng hiện tại:** branch `feat/khang-dht20-sensor-migration`, commit `842288d`, thêm driver DHT20 có chân SDA/SCL cấu hình local, kiểm tra kết nối, chu kỳ đọc 5 giây, kiểm tra lỗi/range và chương trình `e01_dht20_live`. Build/link PASS với chân tạm chỉ để compile; chưa upload. Driver ánh sáng ở branch cũ đã được thay thế trong E04/E05 hiện tại.

- [ ] **03.1** Xác nhận chân I²C1/điện áp theo YoloUNO thật; nối DHT20 và LED an toàn, ghi sơ đồ dây và trạng thái LED mặc định.
- [ ] **03.2** Dùng `e01_dht20_live` đọc °C/% RH qua I²C; ghi log trạng thái khi cảm biến sẵn sàng/mất kết nối, kiểm tra LED độc lập với mạng.
- [ ] **03.3** Tạo thay đổi nhiệt/ẩm an toàn, quan sát ít nhất hai mẫu hợp lệ và LED đổi trạng thái thật; lưu ảnh và log có timestamp.
- **Phụ thuộc:** P02, P04. **Review:** Viết. **Xong khi:** giá trị và trạng thái vật lý quan sát được. **Tracker gắn E01 với T06 nhưng nội dung E01 không tạo ESP-NOW; không claim T06.**

### 04. E02–E03 — Điện thoại phyphox và lệnh từ PC (P0)

**E02 đang thực hiện** trên branch `feat/khang-e02-phyphox-setup`: probe và hướng dẫn đã commit (`5187a0c`, `0ac6dd0`), mock HTTP đọc hai mẫu PASS. Chưa có phép thử trên điện thoại thật vì app chưa được cài/cấu hình. E03 sẽ là branch khác sau khi E02 có dữ liệu thật.

- [ ] **04.1 / E02** Cài/chạy thí nghiệm accelerometer trong phyphox, bật remote access; viết `phone/phyphox_setup.md` gồm cách lấy IP, cùng LAN và endpoint thực tế. Từ PC gọi `/get` khi điện thoại đứng yên và khi di chuyển, lưu response JSON/video.
- [ ] **04.2 / E03** Theo contract P04, triển khai hoặc phối hợp với Viết `gateway/phyphox_client.py`: gọi `/control?cmd=start`, `/control?cmd=stop`, rồi `/get`; có timeout, lỗi và device ID phone riêng. Kiểm tra cả trạng thái trên màn hình điện thoại.
- **Phụ thuộc:** E02 sau E01 theo tracker; E03 sau E02. **Review:** Viết. **Xong khi:** PC thực sự đọc và điều khiển phone qua Wi-Fi; chưa có bằng chứng cloud RPC ở bước này. **Không gọi phone Wi-Fi là ESP-NOW/BLE.**

### 05. R02 — Bản nháp Chương 2 (P0)

- [ ] **05.1** Vẽ kiến trúc một YoloUNO + phone + PC Gateway + CoreIOT, luồng telemetry và điều khiển; liệt kê từng tính năng Fxx đã chốt ở P01/P04.
- [ ] **05.2** Lập bảng Fxx → T07/T08/T14 và T04/T05 nếu có; phân biệt phần nhóm tự làm, phyphox dùng lại, phần nào chưa chạy. Mô tả phần cứng/chân nối đúng kết quả P02/E01.
- **Phụ thuộc:** P04, E02. **Review:** Đạt. **Xong khi:** mỗi mã muốn claim có chức năng, thành phần thật và phép thử tương ứng.

### 06. E04 — Web server chạy trên chính YoloUNO (T07, P0)

**Trạng thái 2026-12-09: đã chuẩn bị phần code trên branch `feat/khang-e04-board-web`**, tách từ `feat/khang-e01-light-led` để tái sử dụng driver E01. Ba commit: `ac12ad7` (trang và API), `ad4a223` (cấu hình Wi-Fi/GPIO local và môi trường build), `9ed0c9b` (hướng dẫn). `e04_web` build/link PASS với config tạm chỉ dùng khi biên dịch; config đã xóa, chưa upload. `/`, `GET /api/status`, `POST /api/led` là API cục bộ của board, tách khỏi giao thức Gateway P04/E05. Chưa có board để xác minh trình duyệt, cảm biến và LED vật lý; chưa claim T07.

Theo repo tham khảo Khang gửi, đã bổ sung retry Wi-Fi không chặn với backoff 10/20/40/60 giây (`7867151`) và ghi nguồn/phạm vi tái sử dụng (`441049f`). Repo tham khảo chỉ có HTTP client đi backend, không có web server ESP32 cho T07. Build `e04_web` sau sửa PASS; vẫn chờ board để thử reconnect và web thật.

Đã rà soát/làm đẹp UI E04 (`13a81d4`, tài liệu `79399dd`): dashboard responsive, trạng thái kết nối, số ADC/thang đo, LED và nút bật/tắt; render với API giả lập ở 1440/390/320 px và build `e04_web` PASS (flash 738337/3342336 bytes). Preview local ở `../outputs/e04_ui/dashboard-preview.html` dùng dữ liệu giả lập, không phải evidence phần cứng. Repo cũ không có dashboard ứng dụng để copy. Vẫn chờ board để kiểm tra tương tác thực tế.

Theo yêu cầu mới, toàn bộ chữ hiển thị, lỗi và nhãn đọc màn hình của web E04 đã đổi sang tiếng Anh (`07c218c`), `lang=en`. Render desktop/mobile với API giả lập và build `e04_web` PASS. Preview mới: `../outputs/e04_ui/desktop-en.png`, `../outputs/e04_ui/mobile-en.png`.

**Hướng DHT20:** commit `698e683` trên `feat/khang-dht20-sensor-migration` đổi dashboard và `GET /api/status` sang `temperature_c`, `humidity_pct`, trạng thái sensor và LED; `e04_web` build/link PASS. UI vẫn tiếng Anh; đã xem preview desktop/mobile với dữ liệu giả lập tại `../outputs/dht20_ui/`. Cần board để xác minh cảm biến và web thật.

- [ ] **06.1** Chọn API/web server theo contract, thêm Wi-Fi cấu hình bằng file mẫu không chứa secret; build một trang HTML tối giản từ board IP.
- [ ] **06.2** Trang hiển thị °C/% RH thật và trạng thái LED; nút điều khiển làm LED vật lý đổi trạng thái. Tách handler, sensor và actuator; tránh logic lớn trong `main.cpp`.
- [ ] **06.3** Kiểm tra từ trình duyệt PC trên LAN, refresh khi sensor thay đổi, thử LED on/off và lưu ảnh/video.
- **Phụ thuộc:** E01, P04. **Review:** Đạt. **Xong khi:** trang do ESP32 phục vụ và điều khiển LED thật; không lấy trang PC Gateway để claim T07.

### 07. E05 — YoloUNO kết nối HTTP với PC Gateway (T08 integration, P0)

**Trạng thái 2026-12-09: đã chuẩn bị code trên branch `feat/khang-e05-gateway-http`**, tách từ E04 và kế thừa driver E01/UI tiếng Anh. Commit `114503e` thêm HTTP client board→PC, `65b3a85` thêm env `e05_gateway` và config mẫu, `b84b9a1` xử lý web cục bộ đổi LED trước ACK, `efec954` hướng dẫn. Client gửi telemetry mỗi 2 giây, poll mỗi 0,5 giây, ACK retry sau 1 giây; dùng bearer token, timeout 1 giây và cùng đối tượng LED với web. `e05_gateway` build/link PASS (flash 788593/3342336 bytes). Bảy test Gateway P04 của Viết PASS trên snapshot branch `36d4b72`; đây là xác nhận contract phía PC, chưa phải phép thử firmware. Chưa có board để kiểm tra round trip, LED vật lý hoặc cloud RPC; chưa claim T08.

**Hướng DHT20:** firmware commit `698e683` gửi `{"temperature_c":26.4,"humidity_pct":58.2,"led_on":false}` và bỏ qua mẫu sensor không hợp lệ; `e05_gateway` build/link PASS. Gateway branch `feat/khang-dht20-gateway-schema` gồm `8ecfbbe` (API/test), `5a2a16c` (UI tiếng Anh), `ef05358` (contract); 7/7 test PASS, preview UI tại `../outputs/dht20_gateway_ui/desktop-live.png` là dữ liệu giả lập. Đã ghép trong `feat/khang-dht20-integration`; cần thử board→PC thật.

- [ ] **07.1** Theo P04 đã chọn, board `POST /api/v1/devices/{board-id}/telemetry` lên PC, `GET /api/v1/devices/{board-id}/commands/next` và `POST /api/v1/devices/{board-id}/commands/{id}/ack`. Dùng bearer token, JSON có `temperature_c`/`humidity_pct`/`led_on`, timeout và lỗi rõ ràng; giữ cùng một trạng thái LED cho web cục bộ và lệnh Gateway. Tích hợp branch firmware và Gateway trước khi review contract chung.
- [ ] **07.2** Từ board thật gửi sensor lên PC qua Wi-Fi, nhận lệnh `setLed` rồi ACK sau khi LED vật lý đổi trạng thái; thử lặp cùng command ID không đảo LED. Viết tích hợp G01/G03 và phone là node riêng.
- **Phụ thuộc:** E04, P04. **Review:** Viết. **Xong khi:** PC nhận dữ liệu board qua LAN và điều khiển board bằng lệnh poll/ACK, có log HTTP và video LED. **Dòng E05 đã đồng bộ trong bản sao tracker P04; thứ tự E04 → E05 vẫn giữ.**

### 08. E06 → A09 — OTA Wi-Fi trên board (T14, P0/P1)

- [ ] **08.1 / E06** Xác minh flash thật và partition A/B đủ chỗ cho firmware hiện tại; chuẩn bị bản firmware test v1/v2, cơ chế khôi phục bằng cáp và endpoint upload chỉ dùng trong mạng kiểm soát. Build trước khi flash.
- [ ] **08.2 / E06** Tích hợp web OTA vào firmware đang có E04/E05, thử upload bản test; xử lý lỗi upload, kích thước và reboot. Giữ sensor/web/LED còn hoạt động.
- [ ] **08.3 / A09** Quay một lần v1 → v2 qua Wi-Fi không cắm cáp để nạp, hiển thị version trước/sau reboot trên web/Serial, lưu binary/build log/partition layout và cách recover.
- **Phụ thuộc:** E06 sau E03/E04/E05; A09 sau E04/E06. **Review:** Viết. **Xong khi:** version đổi trên board thật sau truyền firmware bằng Wi-Fi; chỉ có trang upload hoặc compile PASS thì chưa đạt T14.

### 09. Q01 — Kiểm thử giao thức và round trip (P0)

- [ ] **09.1** Sau G03 của Viết, viết test cho phone `/get`, `/control` và luồng board `POST telemetry` → `GET commands/next` → `POST ack`: thành công, input lỗi, timeout, retry và request/response correlation.
- [ ] **09.2** Chạy test với **phone và board thật**, ghi expected/actual/log; kiểm tra cloud→PC→board LED và cloud→PC→phone start/stop cùng ACK khi CoreIOT sẵn sàng.
- **Phụ thuộc:** E03, G03; phối hợp C05. **Review:** Viết. **Xong khi:** có test output và dấu vết của thiết bị thật. Test mock chỉ xác nhận logic, không hoàn tất T08. **Dòng Q01 đã đồng bộ trong bản sao tracker P04.**

### 10. R04 — Bản nháp Chương 3 phần Khang (P0)

- [ ] **10.1** Viết §§3.1–3.3: board/pin map/wiring, driver DHT20 và LED, phone phyphox, web server và JSON API, OTA v1→v2; TinyML chỉ bổ sung nếu bước 11 đạt.
- [ ] **10.2** Gắn ảnh phần cứng, request/response, log, source permalink và video timestamp; nói rõ phần tái sử dụng từ repo cũ và phyphox, phần đã sửa cho bài này, giới hạn/chưa đạt.
- **Phụ thuộc:** E01/E04/E05/E06/A09. **Review:** Đạt. **Xong khi:** mỗi tuyên bố kỹ thuật đều có code + chứng cứ thật; đưa bản nháp cho Đạt tổng hợp báo cáo.

### 11. A01 → A02 — TinyML thật trên YoloUNO (T04, P2 có điều kiện)

- [ ] **11.1 / review A01** Kiểm tra nguồn gốc model nhiệt/ẩm từ repo cũ: dữ liệu, nhãn lớp, train/test split, metric, phiên bản export, input/normalization và output/class. Repo tham khảo hiện có mảng model TFL3 và runtime mẫu nhưng chưa thấy dataset/training/metric; trao đổi với Viết để chuẩn bị chứng cứ T05. Không claim T05 chỉ vì có model nhúng.
- [ ] **11.2 / A02** Thử build/link runtime TinyML và model export trên firmware branch riêng; đo kích thước firmware/RAM/tensor arena, so với OTA partition. Chỉ nhập vào firmware chính khi chạy ổn.
- [ ] **11.3 / A02** Đọc DHT20 thật trên board, chạy inference **ngay trên ESP32-S3**, log class/confidence/thời gian suy luận; thay đổi nhiệt/ẩm và chứng minh output thay đổi. Nếu contract P04 yêu cầu, gửi kết quả qua API/Gateway.
- **Phụ thuộc:** A01 và E01, sau khi web/OTA và các việc P0 ổn định. **Review:** Viết. **Xong khi:** video board thật, Serial result, model export và metric khớp nhau. Repo hiện tại có `compat_tinyml` nhưng README ghi TFLite chưa full build/link PASS; phải giải quyết riêng trước runtime claim.

### 12. D01 — Quay demo và lập timeline (P0)

- [ ] **12.1** Khi Q02/C05 và các tính năng muốn claim đã chạy, chuẩn bị shot list 5–10 phút: board + phone thật, web/LED T07, Gateway hai nguồn và RPC T08, OTA T14, TinyML T04 nếu đạt; phối hợp Viết/Đạt quay T09–T13.
- [ ] **12.2** Quay phản ứng vật lý và giá trị đổi trực tiếp; ghi timestamp chính xác cho từng mã T/N, kiểm tra video xem được và link có quyền truy cập.
- **Phụ thuộc:** Q02, C05. **Review:** Đạt; Khang review lại D02 của Viết. **Xong khi:** không có mã claim nào thiếu cảnh demo/source/evidence trong báo cáo.

### 13. Sau core: Q03 và A05 (P2, chỉ làm khi còn thời gian)

- [ ] **13.1 / Q03** Sau G04 và Q01: thử reset/rút nguồn board, mất Wi-Fi, restart Gateway; quay thời gian lỗi/khôi phục và trạng thái LED an toàn. Ghi fault test report, không ghi T06 nếu chưa có hai ESP32.
- [ ] **13.2 / A05** Chỉ thử T03 nếu có thiết bị BLE phù hợp và cách diễn giải rubric được xác nhận: truyền **dữ liệu sensor thật** qua BLE, lưu GATT notifications, coexistence trace và video. Phone phyphox REST không đáp ứng T03.
- **Review:** Đạt. Hai mục này không chặn R04/D01 hoặc bàn giao core.

## 4. Những việc Khang cần review/phối hợp, không tự nhận là owner

| Task | Owner | Khang cần kiểm tra |
| --- | --- | --- |
| P04, G01 | Viết | Contract ID/schema/HTTP khớp firmware, Gateway đọc được board và phone thật. |
| A01 | Viết | Dữ liệu nhiệt/ẩm, cách train/export và metric đủ để A02 dùng đúng model. |
| G08 | Viết | UI trên PC riêng với web ESP32, điều khiển LED thật. |
| C02, C05 | Đạt | Dashboard/RPC và round trip dùng dữ liệu/thiết bị thật; log phù hợp Q01. |
| R06 | Đạt | Chương 4 chỉ dùng đo đạc lặp lại thật, trial count và raw CSV; Q03 là tùy chọn nên không chặn báo cáo nếu bỏ. |
| D02 | Viết | Video có timestamp, Git history 3 tác giả thật, README được đồng đội thử làm theo. |

## 5. Tái sử dụng repo cũ

Nguồn tham khảo: [Thai-Khang-CE/Logic-design-project](https://github.com/Thai-Khang-CE/Logic-design-project), kiểm tra tại commit `05d8d7a` (2026-12-09). Ghi source/commit và phần chỉnh sửa trong báo cáo; không copy nguyên dự án vào firmware mới.

| Việc | Có thể tham khảo | Cần đổi/kiểm tra trước khi dùng |
| --- | --- | --- |
| E04/E05 web | `src/mainserver.cpp`, `include/mainserver.h`, `data/index.html`, `data/script.js`, `data/styles.css` | Repo cũ dùng `WebServer`, `/toggle`, `/sensors`, DHT nhiệt/ẩm và nhiều global; tách handler, dùng DHT20/LED và API P04. Không mang mật khẩu AP hoặc cấu hình cũ vào repo mới. |
| E06/A09 OTA | `LOGIC_DESIGN_PROJECT-main/src/task_webserver.cpp` có ví dụ ElegantOTA nhưng phần lớn đang comment | Chỉ dùng làm gợi ý API; xác nhận library/version, partition, binary size và upload v1→v2 thật. Repo hiện tại đã có compile probe OTA, chưa có runtime proof. |
| A02 TinyML | `src/tinyml.cpp`, `include/tinyml.h`, `include/dht_anomaly_model.h` | Model cũ dùng nhiệt/ẩm, phù hợp hướng DHT20 mới về loại input; `tensor_arena` 8 KB chỉ là giả định. Cần kiểm nguồn gốc model, normalization, op, RAM và full build/link/runtime trước khi claim T04/T05. |

Nguồn TinyML trực tiếp: [Thai-Khang-CE/esp32-freertos-tinyml-monitor](https://github.com/Thai-Khang-CE/esp32-freertos-tinyml-monitor), kiểm tra tại commit `08323205e7d0564c1893396d96ccdde187fb1f29`. Có model TFL3 nhúng và ví dụ đọc DHT20; chưa tìm thấy file train/dataset/metric trong repo. Ví dụ cũ hardcode I²C GPIO 11/12 và chưa kiểm tra kết quả đọc sensor, nên firmware mới dùng chân cấu hình local và kiểm tra lỗi.

## 6. Các điểm tracker cần sửa khi nhóm xác nhận

- `E01`, `E04`, `E05`, `A01/A02`, `R04` và sơ đồ/bảng thiết bị trong tracker vẫn mô tả cảm biến ánh sáng. Cập nhật sang DHT20 cùng schema `temperature_c`/`humidity_pct` khi nhóm chốt hướng mới; bản sao tracker P04 trước đây mới sửa chiều giao thức, chưa cập nhật loại sensor.

- `E01` và `Q03` gắn nhãn T06 dù hệ hiện tại chỉ có một ESP32; sheet `Milestones` vẫn nhắc ESP-NOW, trái với `Overview`, `Risk Register` và kế hoạch one-board. Không claim T06 khi chưa có board peer và test radio thật.
- `Team Tasks` giao E02/E03 cho Khang, còn `21-Day Lean Plan` giao một phần setup phone cho Đạt. Mặc định theo `Team Tasks`; có thể đổi owner khi nhóm thống nhất.
- `E05` có ngày 02/12 nhưng phụ thuộc `E04` ngày 03/12. Sắp theo dependency E04 → E05; cập nhật due date nếu nhóm cần.
- `R04` ghi phụ thuộc A09 nhưng TinyML chỉ là điều kiện bổ sung; viết bản core sau OTA, bổ sung TinyML nếu A02 thật sự đạt.
- Mốc nội bộ 09–14/12 đang rất gần tại thời điểm viết. Ưu tiên chứng minh P02 → E01 → E04/E05 → E06/A09 và tài liệu/video; đối chiếu lịch LMS trước khi chốt lịch mới.
