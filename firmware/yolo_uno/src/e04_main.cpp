#include <Arduino.h>
#include <WiFi.h>
#include <WebServer.h>
#include "e04_config.local.h"
#include "board_web_ui.h"

static_assert(sizeof(E04_WIFI_SSID) > 1, "Set E04_WIFI_SSID in e04_config.local.h");
static_assert(E04_DHT20_SDA_GPIO >= 0 && E04_DHT20_SCL_GPIO >= 0 && E04_LED_GPIO >= 0,
              "Set verified DHT20 and LED GPIOs");
static_assert(E04_DHT20_SDA_GPIO != E04_DHT20_SCL_GPIO &&
              E04_DHT20_SDA_GPIO != E04_LED_GPIO && E04_DHT20_SCL_GPIO != E04_LED_GPIO,
              "DHT20 and LED need different GPIOs");
static_assert(E04_LED_ACTIVE_HIGH == 0 || E04_LED_ACTIVE_HIGH == 1, "LED polarity must be 0 or 1");

namespace {
TempHumiditySensor sensor(E04_DHT20_SDA_GPIO, E04_DHT20_SCL_GPIO);
LedOutput led(E04_LED_GPIO, E04_LED_ACTIVE_HIGH);
WebServer server(80);
BoardWebUi web_ui(server, sensor, led);
bool server_started = false;
bool was_connected = false;
uint32_t last_attempt_ms = 0;
uint8_t retry_index = 0;
constexpr uint32_t kRetryIntervalsMs[] = {10000, 20000, 40000, 60000};
}

void setup() {
    Serial.begin(115200);
    Serial.printf("[E04] DHT20 I2C connected=%d\n", sensor.begin());
    led.begin();
    web_ui.register_routes();
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(false);
    WiFi.begin(E04_WIFI_SSID, E04_WIFI_PASSWORD);
    last_attempt_ms = millis();
    Serial.println("[E04] Connecting to Wi-Fi");
}

void loop() {
    sensor.update(millis());
    const bool connected = WiFi.status() == WL_CONNECTED;
    if (connected && !was_connected) {
        Serial.print("[E04] Open http://");
        Serial.println(WiFi.localIP());
        retry_index = 0;
    } else if (!connected) {
        if (was_connected) {
            Serial.println("[E04] Wi-Fi disconnected");
            last_attempt_ms = millis();
            retry_index = 0;
        }
        const uint32_t now_ms = millis();
        if (now_ms - last_attempt_ms >= kRetryIntervalsMs[retry_index]) {
            Serial.println("[E04] Retrying Wi-Fi");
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
    }
    was_connected = connected;
    delay(2);
}
