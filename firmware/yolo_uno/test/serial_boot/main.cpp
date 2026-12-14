#include <Arduino.h>

namespace {
constexpr unsigned long kSerialBaudRate = 115200;
constexpr unsigned long kSerialReadyTimeoutMs = 2000;
constexpr unsigned long kHeartbeatIntervalMs = 5000;
}

void setup() {
    Serial.begin(kSerialBaudRate);

    const unsigned long waitStartedMs = millis();
    while (!Serial && millis() - waitStartedMs < kSerialReadyTimeoutMs) {
        delay(10);
    }

    Serial.println("[BOOT] IoT Assignment Phase 00 baseline");
    Serial.println("[BASELINE] Target: YoloUNO ESP32-S3; serial smoke test");
}

void loop() {
    static unsigned long lastHeartbeatMs = 0;
    const unsigned long nowMs = millis();

    if (nowMs - lastHeartbeatMs >= kHeartbeatIntervalMs) {
        lastHeartbeatMs = nowMs;
        Serial.println("[HEARTBEAT] baseline running");
    }

    delay(10);
}
