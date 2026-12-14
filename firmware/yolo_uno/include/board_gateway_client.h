#pragma once

#include <Arduino.h>
#include "led_output.h"
#include "temp_humidity_sensor.h"

// Board-to-PC HTTP contract from Viet's P04 Gateway branch.
class BoardGatewayClient {
public:
    BoardGatewayClient(const char* host, uint16_t port, const char* device_id,
                       const char* token, TempHumiditySensor& sensor, LedOutput& led);

    bool begin();
    void tick(uint32_t now_ms);

private:
    int request(const String& path, bool post, const char* body = nullptr,
                String* response = nullptr);
    void upload_telemetry();
    void poll_command(uint32_t now_ms);
    void send_ack();

    const char* host_;
    uint16_t port_;
    const char* device_id_;
    const char* token_;
    TempHumiditySensor& sensor_;
    LedOutput& led_;
    String device_path_;
    bool configured_ = false;
    uint32_t last_telemetry_ms_ = 0;
    uint32_t last_poll_ms_ = 0;
    uint32_t last_ack_ms_ = 0;
    char pending_id_[33] = {};
    bool pending_ok_ = false;
    bool pending_led_on_ = false;
};
