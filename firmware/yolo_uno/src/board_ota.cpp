#include "board_ota.h"

#include <Update.h>
#include <esp_ota_ops.h>
#include <stdlib.h>

namespace {
const char kPage[] PROGMEM = R"html(<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>YoloUNO firmware update</title>
<style>
:root{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:#142d39;background:#eaf2f4}
*{box-sizing:border-box}body{margin:0}.shell{max-width:720px;margin:0 auto;padding:32px 20px 56px}
a{color:#126d77}header{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:45px}
.brand{font-size:14px;font-weight:800;letter-spacing:.1em}.eyebrow{color:#147e82;font-size:12px;font-weight:800;letter-spacing:.16em;text-transform:uppercase}
h1{font-size:clamp(30px,5vw,48px);line-height:1.1;letter-spacing:-.04em;margin:8px 0 14px}p{line-height:1.55;color:#58727c}
.card{background:white;border:1px solid #d7e4e6;border-radius:22px;padding:28px;box-shadow:0 10px 30px #294e5610}
.facts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:22px 0 30px}.fact{border-top:1px solid #d7e4e6;padding-top:10px}
.fact span{display:block;color:#667d86;font-size:13px}.fact strong{display:block;margin-top:5px;font-size:18px;overflow-wrap:anywhere}
label{display:block;font-weight:700;margin-bottom:9px}input[type=file]{display:block;width:100%;border:1px solid #bfd3d7;border-radius:12px;padding:14px;background:#f7fafb}
button{margin-top:18px;border:0;border-radius:12px;padding:14px 20px;background:#126d77;color:white;font:inherit;font-weight:750;cursor:pointer}
button:disabled{opacity:.55;cursor:wait}button:focus-visible,input:focus-visible{outline:3px solid #efbd57;outline-offset:3px}
progress{display:none;width:100%;margin-top:20px;accent-color:#126d77}#message{min-height:24px;margin-bottom:0;font-weight:650}
.note{font-size:14px;margin:22px 0 0}@media(max-width:480px){header{align-items:flex-start;flex-direction:column}.card{padding:22px}.facts{grid-template-columns:1fr}}
</style></head><body><div class="shell">
<header><div class="brand">YOLOUNO / IOT LAB</div><a href="/">Back to dashboard</a></header>
<p class="eyebrow">On-device maintenance</p><h1>Firmware update</h1>
<p>Upload a YoloUNO firmware <code>.bin</code> from this computer over the local Wi-Fi network. The board will restart after a successful update.</p>
<main class="card"><div class="facts"><div class="fact"><span>Running version</span><strong id="version">Loading…</strong></div>
<div class="fact"><span>Available update slot</span><strong id="slot">Loading…</strong></div></div>
<form id="form"><label for="firmware">Firmware file</label><input id="firmware" type="file" accept=".bin,application/octet-stream" required>
<button id="submit" type="submit">Upload firmware</button></form><progress id="progress" max="100" value="0"></progress>
<p id="message" role="status" aria-live="polite"></p></main>
<p class="note">Keep the board powered during upload and restart. Use a firmware image built for this YoloUNO profile.</p>
</div><script>
const el=id=>document.getElementById(id);
async function status(){
  try{const r=await fetch('/api/ota/status',{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);
    const s=await r.json();el('version').textContent=s.version;
    el('slot').textContent=s.ready?(s.slot_bytes/1024/1024).toFixed(2)+' MiB':'Unavailable';
    if(!s.ready){el('submit').disabled=true;el('message').textContent='No safe OTA slot is available. Check the board flash and partition table.'}
  }catch(e){el('version').textContent='Unavailable';el('slot').textContent='Unavailable';el('submit').disabled=true;
    el('message').textContent='Could not read OTA status. Check the board connection.'}
}
el('form').addEventListener('submit',event=>{
  event.preventDefault();const file=el('firmware').files[0];if(!file)return;
  if(!file.name.toLowerCase().endsWith('.bin')){el('message').textContent='Select a .bin firmware file.';return}
  el('submit').disabled=true;el('message').textContent='Uploading firmware…';
  const progress=el('progress');progress.style.display='block';progress.value=0;
  const data=new FormData();data.append('firmware',file,file.name);
  const xhr=new XMLHttpRequest();xhr.open('POST','/ota/upload?size='+encodeURIComponent(file.size));
  xhr.setRequestHeader('X-Requested-With','XMLHttpRequest');
  xhr.upload.onprogress=e=>{if(e.lengthComputable)progress.value=Math.round(e.loaded/e.total*100)};
  xhr.onload=()=>{if(xhr.status===200){el('message').textContent='Upload accepted. The board is restarting. Reopen this page to check the new version.'}
    else{el('message').textContent='Update failed: '+(xhr.responseText||'HTTP '+xhr.status);el('submit').disabled=false}};
  xhr.onerror=()=>{el('message').textContent='Connection lost during upload. Check the board before retrying.';el('submit').disabled=false};
  xhr.send(data);
});status();
</script></body></html>)html";

const esp_partition_t* safe_update_partition() {
    const esp_partition_t* slot0 = esp_partition_find_first(
        ESP_PARTITION_TYPE_APP, ESP_PARTITION_SUBTYPE_APP_OTA_0, nullptr);
    const esp_partition_t* slot1 = esp_partition_find_first(
        ESP_PARTITION_TYPE_APP, ESP_PARTITION_SUBTYPE_APP_OTA_1, nullptr);
    const esp_partition_t* ota_data = esp_partition_find_first(
        ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_OTA, nullptr);
    const esp_partition_t* target = esp_ota_get_next_update_partition(nullptr);
    if (!slot0 || !slot1 || !ota_data || !target || target->size == 0) return nullptr;
    const uint64_t flash_bytes = ESP.getFlashChipSize();
    if (static_cast<uint64_t>(slot0->address) + slot0->size > flash_bytes ||
        static_cast<uint64_t>(slot1->address) + slot1->size > flash_bytes) return nullptr;
    const uint64_t target_end = static_cast<uint64_t>(target->address) + target->size;
    if (target_end > flash_bytes) return nullptr;
    return target;
}
}

BoardOta::BoardOta(WebServer& server, const char* username, const char* password,
                   const char* version)
    : server_(server), username_(username), password_(password), version_(version) {}

void BoardOta::register_routes() {
    const char* headers[] = {"X-Requested-With"};
    server_.collectHeaders(headers, 1);
    server_.on("/ota", HTTP_GET, [this]() {
        if (!authorize()) return;
        server_.sendHeader("Cache-Control", "no-store");
        server_.send_P(200, "text/html; charset=utf-8", kPage);
    });
    server_.on("/api/ota/status", HTTP_GET, [this]() { send_status(); });
    server_.on("/ota/upload", HTTP_POST,
               [this]() { finish_upload(); },
               [this]() { handle_upload(); });
}

bool BoardOta::authorize() {
    if (server_.authenticate(username_, password_)) return true;
    server_.requestAuthentication();
    return false;
}

void BoardOta::send_status() {
    if (!authorize()) return;
    const esp_partition_t* target = safe_update_partition();
    char body[192];
    snprintf(body, sizeof(body),
             "{\"version\":\"%s\",\"ready\":%s,\"flash_bytes\":%lu,\"slot_bytes\":%lu}",
             version_, target ? "true" : "false",
             static_cast<unsigned long>(ESP.getFlashChipSize()),
             static_cast<unsigned long>(target ? target->size : 0));
    server_.sendHeader("Cache-Control", "no-store");
    server_.send(200, "application/json", body);
}

void BoardOta::fail(const char* message) {
    const String detail(message);
    if (Update.isRunning()) Update.abort();
    upload_started_ = false;
    upload_ok_ = false;
    error_ = detail;
    Serial.printf("[E06] OTA error: %s\n", detail.c_str());
}

void BoardOta::handle_upload() {
    // The POST response challenges unauthorized clients; no flash write is allowed here.
    if (!server_.authenticate(username_, password_) ||
        server_.header("X-Requested-With") != "XMLHttpRequest" || reboot_pending_) return;
    HTTPUpload& upload = server_.upload();
    if (upload.status == UPLOAD_FILE_START) {
        if (Update.isRunning()) Update.abort();
        upload_started_ = false;
        upload_ok_ = false;
        expected_size_ = 0;
        error_ = "";
        const esp_partition_t* target = safe_update_partition();
        if (!target) { fail("No safe OTA partition"); return; }
        const String size_arg = server_.arg("size");
        char* end = nullptr;
        const unsigned long size = strtoul(size_arg.c_str(), &end, 10);
        if (size_arg.isEmpty() || !end || *end != '\0' || size == 0 || size > target->size) {
            fail("Invalid firmware size"); return;
        }
        expected_size_ = size;
        if (!Update.begin(expected_size_, U_FLASH)) {
            fail(Update.errorString()); return;
        }
        upload_started_ = true;
        Serial.printf("[E06] OTA started: %lu bytes, target=%s\n",
                      size, target->label);
    } else if (upload.status == UPLOAD_FILE_WRITE && upload_started_) {
        if (Update.write(upload.buf, upload.currentSize) != upload.currentSize) {
            fail(Update.errorString());
        }
    } else if (upload.status == UPLOAD_FILE_END && upload_started_) {
        if (upload.totalSize != expected_size_ || !Update.end()) {
            fail("Incomplete or invalid firmware image"); return;
        }
        upload_started_ = false;
        upload_ok_ = true;
        Serial.printf("[E06] OTA image accepted: %lu bytes\n",
                      static_cast<unsigned long>(upload.totalSize));
    } else if (upload.status == UPLOAD_FILE_ABORTED) {
        fail("Upload interrupted");
    }
}

void BoardOta::finish_upload() {
    if (!authorize()) return;
    if (server_.header("X-Requested-With") != "XMLHttpRequest") {
        server_.send(403, "text/plain; charset=utf-8", "Upload must use the OTA page");
        return;
    }
    server_.sendHeader("Cache-Control", "no-store");
    if (!upload_ok_) {
        server_.send(400, "text/plain; charset=utf-8",
                     error_.isEmpty() ? "No valid firmware image received" : error_);
        return;
    }
    upload_ok_ = false;
    server_.send(200, "text/plain; charset=utf-8", "Firmware accepted; restarting");
    reboot_at_ms_ = millis();
    reboot_pending_ = true;
}

void BoardOta::tick(uint32_t now_ms) {
    if (reboot_pending_ && now_ms - reboot_at_ms_ >= 2000) {
        Serial.println("[E06] Restarting after OTA");
        ESP.restart();
    }
}
