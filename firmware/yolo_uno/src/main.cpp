#include <Arduino.h>
#include <WebServer.h>
#include <WiFi.h>

#include "e04_config.local.h"
#include "e05_config.local.h"
#include "e06_config.local.h"
#include "board_gateway_client.h"
#include "board_ota.h"
#include "board_web_ui.h"

static_assert(sizeof(E04_WIFI_SSID) > 1, "Set E04_WIFI_SSID in e04_config.local.h");
static_assert(E04_DHT20_SDA_GPIO >= 0 && E04_DHT20_SCL_GPIO >= 0 && E04_LED_GPIO >= 0,
              "Set verified DHT20 and LED GPIOs");
static_assert(E04_DHT20_SDA_GPIO != E04_DHT20_SCL_GPIO &&
              E04_DHT20_SDA_GPIO != E04_LED_GPIO && E04_DHT20_SCL_GPIO != E04_LED_GPIO,
              "DHT20 and LED need different GPIOs");
static_assert(E04_LED_ACTIVE_HIGH == 0 || E04_LED_ACTIVE_HIGH == 1, "LED polarity must be 0 or 1");
static_assert(sizeof(E05_GATEWAY_HOST) > 1, "Set the PC's LAN host in e05_config.local.h");
static_assert(E05_GATEWAY_PORT > 0 && E05_GATEWAY_PORT <= 65535, "Set a valid Gateway port");
static_assert(sizeof(E05_DEVICE_TOKEN) >= 17, "Set a token of at least 16 characters");
static_assert(sizeof(E06_OTA_USERNAME) > 1, "Set an OTA username");
static_assert(sizeof(E06_OTA_PASSWORD) >= 17, "Set an OTA password of at least 16 characters");
static_assert(sizeof(E06_FIRMWARE_VERSION) > 1, "Set a firmware version");

namespace {
TempHumiditySensor sensor(E04_DHT20_SDA_GPIO, E04_DHT20_SCL_GPIO);
LedOutput led(E04_LED_GPIO, E04_LED_ACTIVE_HIGH);
WebServer server(80);
BoardWebUi web_ui(server, sensor, led);
BoardGatewayClient gateway(E05_GATEWAY_HOST, E05_GATEWAY_PORT, E05_DEVICE_ID,
                           E05_DEVICE_TOKEN, sensor, led);
BoardOta ota(server, E06_OTA_USERNAME, E06_OTA_PASSWORD, E06_FIRMWARE_VERSION);
bool server_started = false;
bool was_connected = false;
uint32_t last_attempt_ms = 0;
uint8_t retry_index = 0;
constexpr uint32_t kRetryIntervalsMs[] = {10000, 20000, 40000, 60000};
}

void setup() {
    Serial.begin(115200);
    Serial.printf("[E06] Firmware version=%s, flash=%lu bytes\n", E06_FIRMWARE_VERSION,
                  static_cast<unsigned long>(ESP.getFlashChipSize()));
    Serial.printf("[E06] DHT20 I2C connected=%d\n", sensor.begin());
    led.begin();
#ifdef IOT261_TINYML
    if (!sensor.start_tasks()) Serial.println("[FreeRTOS] Sensor pipeline unavailable");
#endif
    web_ui.register_routes();
    ota.register_routes();
    gateway.begin();
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(false);
    WiFi.begin(E04_WIFI_SSID, E04_WIFI_PASSWORD);
    last_attempt_ms = millis();
    Serial.println("[E06] Connecting to Wi-Fi");
}

void loop() {
#ifndef IOT261_TINYML
    sensor.update(millis());
#endif
    // Arduino loopTask is the sole owner of Wi-Fi, HTTP, OTA and the LED.
    const bool connected = WiFi.status() == WL_CONNECTED;
    if (connected && !was_connected) {
        Serial.print("[E06] Board web UI and /ota: http://");
        Serial.println(WiFi.localIP());
        retry_index = 0;
    } else if (!connected) {
        if (was_connected) {
            Serial.println("[E06] Wi-Fi disconnected");
            last_attempt_ms = millis();
            retry_index = 0;
        }
        const uint32_t now_ms = millis();
        if (now_ms - last_attempt_ms >= kRetryIntervalsMs[retry_index]) {
            Serial.println("[E06] Retrying Wi-Fi");
            WiFi.reconnect();
            last_attempt_ms = now_ms;
            if (retry_index + 1 < sizeof(kRetryIntervalsMs) / sizeof(kRetryIntervalsMs[0])) {
                ++retry_index;
            }
        }
    }
    if (connected && !server_started) {
        server.begin();
        server_started = true;
    }
    if (connected) {
        server.handleClient();
        gateway.tick(millis());
    }
    ota.tick(millis());
    was_connected = connected;
    delay(2);
}
