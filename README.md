# IoT Assignment — HK261

Baseline dùng chung cho bài tập lớn Internet of Things, HCMUT. Source trên main gồm firmware Serial tối thiểu và môi trường phát triển. P05 bổ sung quy trình cộng tác **v0.1 — Draft for team review**; chưa được nhóm phê duyệt và chưa đủ ba tác giả đóng góp thật. Không suy từ baseline build thành hardware/rubric PASS.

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

P01 (scope) và P04 (technical interfaces) do Viết phụ trách, hiện chưa có baseline được nhóm xác nhận. Không tự chốt production endpoints, IDs, telemetry/RPC schema, GPIO hoặc task allocation. P03 technical spike ở [PR #1](https://github.com/tonghuudat159-ship-it/IOT_Assignment/pull/1), chưa merge/review; source test đó không được kéo vào P05. Phone setup owner còn mâu thuẫn giữa các sheet, cần nhóm xác nhận theo tracker.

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

## Coding conventions bắt buộc

Ưu tiên correctness, readability, testability, maintainability rồi reusability. Quy trình P05 là draft chờ ba thành viên review; các hướng dẫn không phải production interface contract đã được duyệt.

- Readability first, giải pháp đơn giản; mỗi module một trách nhiệm. English identifiers; comments ngắn giải thích lý do. Bốn spaces, UTF-8, LF.
- Không function-like macro, macro gọi task/hàm hoặc tự đăng ký module. Dùng explicit function calls, `constexpr`, `const`, `enum class` và typed configuration. Chỉ cho phép preprocessor cần cho framework/platform/include guards.
- Entry point phải thể hiện thứ tự khởi tạo. Task tương lai phải có entry function, tên, dependencies và lời gọi tạo task rõ ràng; không tạo task trong constructor, không phụ thuộc chồng chéo; đồng bộ shared data phù hợp.
- Không `global.h` gom mọi thứ, umbrella header, circular dependency hay include `.cpp`. Chỉ include dependency cần thiết; hạn chế mutable globals. Shared module không phụ thuộc module riêng của thành viên.
- Tách thuật toán thuần khỏi hardware I/O, Wi-Fi, MQTT, CoreIOT và FreeRTOS khi bản chất thuật toán không cần chúng. Tách khai báo/triển khai khi có ích.
- Không nested ternary khó đọc, dead code, comment-out code cũ, design pattern thừa hoặc placeholder trả thành công giả.
- Dùng dependency manager; kiểm tra compatibility, version, license và nguồn trước tái sử dụng. Không sửa third-party macro chỉ vì convention của nhóm.
- C/C++: functions/locals lowerCamelCase, types PascalCase, files snake_case, constants nhất quán/constexpr. Python: functions/variables/files snake_case, types PascalCase, constants UPPER_SNAKE_CASE; type hints khi giúp rõ public interfaces. Không rename/format code cũ chỉ để ép style.
- Network operations có timeout; không nuốt lỗi hoặc trả success giả. Phân biệt input/connection/timeout/hardware/unsupported/internal errors; schema cụ thể chờ P04. Không dynamic import/eval/exec hoặc registry để ẩn execution flow nếu không có lý do cần thiết.

## Git collaboration

Một task dùng một branch riêng, lấy stable default branch sau khi kiểm tra working tree, account/remote, fetch và dependencies:

```powershell
git status --short
git fetch origin
git switch -c feat/dat-<task-id>-<short-description> origin/main
```

Lệnh minh họa dùng `origin/main` sau khi xác minh main là default. Thay phần `<...>` bằng task thật trước khi chạy. Naming: `feat|chore|test|fix/<member>-<task-id>-<description>`, member dat/khang/viet. Không branch cá nhân dài hạn gom nhiều task. Dependency chưa merge phải ghi base và kế hoạch integration; không tự merge branch người khác. Working tree không sạch thì dùng worktree riêng, không stash/reset/xóa thay đổi của đồng đội.

Commit `type(scope): short description`, meaningful diff và Task ID trong commit body/PR. Mỗi người dùng danh tính thật; Git author name/email, authenticated GitHub account và reviewer là các khái niệm riêng. Không fake/empty/backdated commits, không commit hộ để đủ ba authors, không commit main, force-push hoặc rewrite history. Account Khang/Viết đang Pending identification; không đoán hoặc mời collaborator.

Task có tracked source/config changes cần PR riêng. Description gồm Task ID/owner/reviewer; objective/changes/files; execution flow/interface changes; actual tests/evidence/limitations; AI-assisted work/integration requirements/review checklist. Dùng `Refs #issue` khi chưa đủ nghiệm thu. Reviewer kiểm scope, readability, hidden flow/macros, dependencies, contracts, tests và secrets. Không tự approve thay reviewer hoặc đánh dấu review hoàn tất. Chỉ merge sau review thật, acceptance/tests/contracts phù hợp và hết conflicts; P05 không tự merge. Đề xuất main protection chờ nhóm xác nhận, chưa thay quyền/protection.

## Task tracking và Development Contract

[Team board](https://github.com/users/tonghuudat159-ship-it/projects/1) có Backlog, Ready, In Progress, In Review, Blocked, Done. [GitHub issues](https://github.com/tonghuudat159-ship-it/IOT_Assignment/issues) ánh xạ đủ 50 task IDs từ Excel, gồm owner/reviewer gốc, priority, planned due date, dependencies, acceptance/evidence và observed status. Không đổi deadline, allocation hoặc scoring plan. P03 có deliverable chờ review; C01 chưa Ready khi P04 chưa được xác nhận. B01/B02 superseded, không triển khai trùng A03/A04.

Development Contract đầy đủ gồm coding, Git, testing/evidence, interface checklist, change process và approval status. Bản portable `Development_Contracts_v0.1_Review.zip` do Đạt chuẩn bị ngoài repo; theo dõi nơi chia sẻ tại [P05 issue #6](https://github.com/tonghuudat159-ship-it/IOT_Assignment/issues/6). Chưa có shared URL được nhóm cho phép, không giả định đồng đội truy cập được đường dẫn máy Đạt. Cả ba approval đang Pending; chưa phát hành v1.0.

P04 do Viết chủ trì với producer/consumer cùng review. Đổi interface phải có issue/lý do/affected modules/breaking assessment, version và test update, implementation/integration evidence rồi review trước merge. Chỉ thêm technical artifacts vào `contracts/` khi có nội dung phù hợp đã review; không tạo production schemas giả trong P05.

## Testing, evidence và Definition of Done

Chọn build/unit/module/API/integration/hardware/end-to-end/demo test phù hợp. Test record có ID/task/rubric/environment/preconditions/input/procedure/expected/actual/status/evidence/limitations. Status PASS/FAIL/BLOCKED/NOT RUN/NOT APPLICABLE. Mock/synthetic phải nhận diện rõ; không claim hardware hoặc rubric từ mock, compile hay ACK đơn thuần.

Evidence ngoài repo, theo task, tên mới `<TASK-ID>_<TEST-ID>_<description>.<extension>`. Report evidence cần source permalink/SHA, môi trường, owner, video timestamp nếu có. Không fake logs/ảnh/measurements; timestamp ghi timezone và clock source. Không tự upload hoặc mở public links khi nơi chia sẻ chưa được cho phép.

Done cần scope đúng, code dễ đọc/flow rõ/dependencies đúng, agreed contract, actual tests/build/hardware khi acceptance yêu cầu, evidence, secret check, commit/PR, reviewer thật, owner giải thích được và AI usage. Điều chỉnh build/hardware cho research/collaboration tasks. Technical setup, peer review và team approval là ba trạng thái riêng; thiếu hardware/reviewer/ba authors thì ghi đúng limitation.

## Local configuration và secrets

Chưa cần runtime configuration nên Phase 00 không định nghĩa schema hay keys giả. Khi triển khai, chỉ commit template `.env.example` hoặc `secrets.example.json` với giá trị trống/placeholder; cấu hình thật dùng `.env`, `*.local.*` hoặc `secrets.*` đã ignore. Không đưa credentials vào build flags, Serial, export JSON, Git history, screenshot hay video. Xem `git diff --cached` và `git ls-files` trước commit; `.gitignore` không bảo vệ file đã tracked. Rà soát exports trong `coreiot/` trước thêm vào Git.

## Phạm vi baseline

Đã chuẩn bị build configuration, firmware Serial, dependency manifest Python, chỗ lưu CoreIOT artifacts và quy ước cộng tác. Chưa triển khai P01/P03/P04, nghiệp vụ firmware/Gateway/CoreIOT, FreeRTOS tasks của nhóm, OTA, TinyML, RuleChain, notification, local ThingsBoard, report hoặc video. Không suy diễn build PASS thành hardware PASS hay điểm số assignment. Các kết quả phần cứng và đăng nhập cloud phải được xác minh riêng.
