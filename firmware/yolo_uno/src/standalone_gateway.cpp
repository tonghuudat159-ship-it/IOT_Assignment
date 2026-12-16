#include <Arduino.h>
#include <WebServer.h>
#include <WiFi.h>

#include "board_network.local.h"
#include "gateway_connection.local.h"
#include "board_gateway_client.h"
#include "board_web_ui.h"

static_assert(sizeof(BOARD_WIFI_SSID) > 1, "Set BOARD_WIFI_SSID in board_network.local.h");
static_assert(BOARD_DHT20_SDA_GPIO >= 0 && BOARD_DHT20_SCL_GPIO >= 0 && BOARD_LED_GPIO >= 0,
              "Set verified DHT20 and LED GPIOs");
static_assert(BOARD_DHT20_SDA_GPIO != BOARD_DHT20_SCL_GPIO &&
              BOARD_DHT20_SDA_GPIO != BOARD_LED_GPIO && BOARD_DHT20_SCL_GPIO != BOARD_LED_GPIO,
              "DHT20 and LED need different GPIOs");
static_assert(BOARD_LED_ACTIVE_HIGH == 0 || BOARD_LED_ACTIVE_HIGH == 1, "LED polarity must be 0 or 1");
static_assert(sizeof(GATEWAY_HOST) > 1, "Set the PC's LAN host in gateway_connection.local.h");
static_assert(GATEWAY_PORT > 0 && GATEWAY_PORT <= 65535, "Set a valid Gateway port");
static_assert(sizeof(GATEWAY_DEVICE_TOKEN) >= 17, "Set a token of at least 16 characters");

namespace {
TempHumiditySensor sensor(BOARD_DHT20_SDA_GPIO, BOARD_DHT20_SCL_GPIO);
LedOutput led(BOARD_LED_GPIO, BOARD_LED_ACTIVE_HIGH);
WebServer server(80);
BoardWebUi web_ui(server, sensor, led);
BoardGatewayClient gateway(GATEWAY_HOST, GATEWAY_PORT, GATEWAY_DEVICE_ID,
                           GATEWAY_DEVICE_TOKEN, sensor, led);
bool server_started = false;
bool was_connected = false;
uint32_t last_attempt_ms = 0;
uint8_t retry_index = 0;
constexpr uint32_t kRetryIntervalsMs[] = {10000, 20000, 40000, 60000};
}

void setup() {
    Serial.begin(115200);
    Serial.printf("[Gateway] DHT20 I2C connected=%d\n", sensor.begin());
    led.begin();
    web_ui.register_routes();
    gateway.begin();
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(false);
    WiFi.begin(BOARD_WIFI_SSID, BOARD_WIFI_PASSWORD);
    last_attempt_ms = millis();
    Serial.println("[Gateway] Connecting to Wi-Fi");
}

void loop() {
    sensor.update(millis());
    const bool connected = WiFi.status() == WL_CONNECTED;
    if (connected && !was_connected) {
        Serial.print("[Gateway] Board web UI: http://");
        Serial.println(WiFi.localIP());
        retry_index = 0;
    } else if (!connected) {
        if (was_connected) {
            Serial.println("[Gateway] Wi-Fi disconnected");
            last_attempt_ms = millis();
            retry_index = 0;
        }
        const uint32_t now_ms = millis();
        if (now_ms - last_attempt_ms >= kRetryIntervalsMs[retry_index]) {
            Serial.println("[Gateway] Retrying Wi-Fi");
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
    was_connected = connected;
    delay(2);
}
