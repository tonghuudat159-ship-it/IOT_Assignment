#include "board_gateway_client.h"

#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <cstring>

namespace {
constexpr uint32_t kTelemetryIntervalMs = 2000;
constexpr uint32_t kPollIntervalMs = 500;
constexpr uint32_t kAckIntervalMs = 1000;
constexpr uint16_t kHttpTimeoutMs = 1000;
constexpr int kMaxCommandBytes = 512;

bool valid_host(const char* host) {
    if (!host) return false;
    const size_t length = strlen(host);
    if (length < 1 || length > 253 || strcmp(host, "localhost") == 0 ||
        strncmp(host, "127.", 4) == 0) return false;
    for (size_t i = 0; i < length; ++i) {
        const char ch = host[i];
        const bool alpha = (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z');
        const bool digit = ch >= '0' && ch <= '9';
        if (!alpha && !digit && (i == 0 || i + 1 == length ||
                                  (ch != '.' && ch != '-'))) return false;
    }
    return true;
}

bool valid_id(const char* id) {
    if (!id) return false;
    const size_t length = strlen(id);
    if (length < 1 || length > 48) return false;
    for (size_t i = 0; i < length; ++i) {
        const char ch = id[i];
        const bool alpha = (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z');
        const bool digit = ch >= '0' && ch <= '9';
        if (!alpha && !digit && (i == 0 || (ch != '_' && ch != '-'))) return false;
    }
    return true;
}

bool valid_token(const char* token) {
    if (!token) return false;
    const size_t length = strlen(token);
    if (length < 16 || length > 128) return false;
    for (size_t i = 0; i < length; ++i) {
        const char ch = token[i];
        if (!((ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') ||
              (ch >= '0' && ch <= '9') || ch == '_' || ch == '-')) return false;
    }
    return true;
}

bool valid_command_id(const char* id) {
    if (!id || strlen(id) != 32) return false;
    for (size_t i = 0; i < 32; ++i) {
        if (!((id[i] >= '0' && id[i] <= '9') || (id[i] >= 'a' && id[i] <= 'f'))) return false;
    }
    return true;
}
}

BoardGatewayClient::BoardGatewayClient(const char* host, uint16_t port,
                                     const char* device_id, const char* token,
                                     TempHumiditySensor& sensor, LedOutput& led)
    : host_(host), port_(port), device_id_(device_id), token_(token),
      sensor_(sensor), led_(led) {}

bool BoardGatewayClient::begin() {
    if (!valid_host(host_) || port_ == 0 || !valid_id(device_id_) || !valid_token(token_)) {
        Serial.println("[Gateway] Invalid Gateway host, port, device ID or token");
        return false;
    }
    device_path_ = String("/api/v1/devices/") + device_id_;
    configured_ = true;
    return true;
}

void BoardGatewayClient::tick(uint32_t now_ms) {
    if (!configured_ || WiFi.status() != WL_CONNECTED) return;

    // One bounded HTTP request per loop; retry ACK before polling new commands.
    if (pending_id_[0] && now_ms - last_ack_ms_ >= kAckIntervalMs) {
        last_ack_ms_ = now_ms;
        send_ack();
        return;
    }
    if (now_ms - last_telemetry_ms_ >= kTelemetryIntervalMs) {
        last_telemetry_ms_ = now_ms;
        upload_telemetry();
        return;
    }
    if (!pending_id_[0] && now_ms - last_poll_ms_ >= kPollIntervalMs) {
        last_poll_ms_ = now_ms;
        poll_command(now_ms);
    }
}

int BoardGatewayClient::request(const String& path, bool post, const char* body,
                                String* response) {
    WiFiClient socket;
    HTTPClient http;
    const String url = String("http://") + host_ + ":" + port_ + path;
    if (!http.begin(socket, url)) return -1;
    http.setConnectTimeout(kHttpTimeoutMs);
    http.setTimeout(kHttpTimeoutMs);
    http.addHeader("Authorization", String("Bearer ") + token_);
    if (post) http.addHeader("Content-Type", "application/json");

    const int status = post ? http.POST(String(body ? body : "")) : http.GET();
    int result = status;
    if (status == 200 && response) {
        const int length = http.getSize();
        if (length < 0 || length > kMaxCommandBytes) {
            result = -2;
        } else {
            *response = http.getString();
        }
    }
    http.end();
    return result;
}

void BoardGatewayClient::upload_telemetry() {
    const TempHumidityReading sample = sensor_.reading();
    if (!sample.valid || millis() - sample.sampled_at_ms > 7500) {
        Serial.printf("[Gateway] Skipping stale or invalid DHT20 reading; status=%d\n", sample.status);
        return;
    }
    StaticJsonDocument<256> telemetry;
    telemetry["temperature_c"] = sample.temperature_c;
    telemetry["humidity_pct"] = sample.humidity_pct;
    telemetry["led_on"] = led_.is_on();
    if (sample.anomaly_score >= 0) {
        telemetry["anomaly_score"] = sample.anomaly_score;
        telemetry["inference_us"] = sample.inference_us;
    }
    char body[192];
    if (telemetry.overflowed() || measureJson(telemetry) >= sizeof(body)) return;
    serializeJson(telemetry, body, sizeof(body));
    const int status = request(device_path_ + "/telemetry", true, body);
    if (status != 202) Serial.printf("[Gateway] Telemetry HTTP status: %d\n", status);
}

void BoardGatewayClient::poll_command(uint32_t now_ms) {
    String response;
    const int status = request(device_path_ + "/commands/next", false, nullptr, &response);
    if (status == 204) return;
    if (status != 200) {
        Serial.printf("[Gateway] Command poll HTTP status: %d\n", status);
        return;
    }

    StaticJsonDocument<512> command;
    if (deserializeJson(command, response)) {
        Serial.println("[Gateway] Invalid command JSON");
        return;
    }
    const char* id = command["id"];
    if (!valid_command_id(id)) {
        Serial.println("[Gateway] Invalid command ID");
        return;
    }

    pending_ok_ = false;
    const char* method = command["method"];
    JsonVariantConst enabled = command["params"]["enabled"];
    if (method && strcmp(method, "setLed") == 0 && enabled.is<bool>()) {
        pending_led_on_ = enabled.as<bool>();
        pending_ok_ = led_.set(pending_led_on_);
    }
    if (!pending_ok_) pending_led_on_ = led_.is_on();
    memcpy(pending_id_, id, sizeof(pending_id_));
    last_ack_ms_ = now_ms - kAckIntervalMs;
    Serial.printf("[Gateway] Command %s applied=%d led_on=%d\n",
                  pending_id_, pending_ok_, pending_led_on_);
}

void BoardGatewayClient::send_ack() {
    // A local web command may have changed the same LED while ACK was pending.
    if (pending_ok_ && led_.is_on() != pending_led_on_) {
        pending_ok_ = false;
        Serial.println("[Gateway] LED changed locally before ACK; reporting failure");
    }
    char body[48];
    if (pending_ok_) {
        snprintf(body, sizeof(body), "{\"ok\":true,\"led_on\":%s}",
                 pending_led_on_ ? "true" : "false");
    } else {
        snprintf(body, sizeof(body), "{\"ok\":false}");
    }
    const String path = device_path_ + "/commands/" + pending_id_ + "/ack";
    const int status = request(path, true, body);
    if (status == 200 || status == 404 || status == 409) {
        Serial.printf("[Gateway] ACK %s HTTP status: %d\n", pending_id_, status);
        pending_id_[0] = '\0';
    } else {
        Serial.printf("[Gateway] ACK retry pending; HTTP status: %d\n", status);
    }
}
