#include <Arduino.h>
#include <WebServer.h>
#include <WiFi.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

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
void start_wifi() {
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(false);
    WiFi.begin(E04_WIFI_SSID, E04_WIFI_PASSWORD);
    Serial.println("[Wi-Fi] Connecting");
}

void maintain_wifi() {
    static bool was_connected = false;
    static uint32_t last_attempt_ms = millis();
    static uint8_t retry_index = 0;
    constexpr uint32_t retry_intervals_ms[] = {10000, 20000, 40000, 60000};
    const bool connected = WiFi.status() == WL_CONNECTED;
    const uint32_t now_ms = millis();

    if (connected && !was_connected) {
        Serial.print("[Wi-Fi] Board web UI and /ota: http://");
        Serial.println(WiFi.localIP());
        retry_index = 0;
    } else if (!connected) {
        if (was_connected) {
            Serial.println("[Wi-Fi] Disconnected");
            last_attempt_ms = now_ms;
            retry_index = 0;
        }
        if (now_ms - last_attempt_ms >= retry_intervals_ms[retry_index]) {
            Serial.println("[Wi-Fi] Retrying");
            WiFi.reconnect();
            last_attempt_ms = now_ms;
            if (retry_index + 1 < sizeof(retry_intervals_ms) / sizeof(retry_intervals_ms[0])) {
                ++retry_index;
            }
        }
    }
    was_connected = connected;
}

void service_web_and_ota() {
    static bool server_started = false;
    if (WiFi.status() == WL_CONNECTED) {
        if (!server_started) {
            server.begin();
            server_started = true;
        }
        server.handleClient();
    }
    ota.tick(millis());
}

#ifdef IOT261_NETWORK_TASKS
void wifi_task(void*) {
    Serial.println("[FreeRTOS] wifi task running");
    start_wifi();
    for (;;) {
        maintain_wifi();
        vTaskDelay(pdMS_TO_TICKS(100));
    }
}

void gateway_task(void*) {
    Serial.println("[FreeRTOS] gateway task running");
    for (;;) {
        gateway.tick(millis());
        vTaskDelay(pdMS_TO_TICKS(25));
    }
}

void web_ota_task(void*) {
    Serial.println("[FreeRTOS] web_ota task running");
    for (;;) {
        service_web_and_ota();
        vTaskDelay(pdMS_TO_TICKS(2) + 1);
    }
}
#endif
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
    const bool gateway_ready = gateway.begin();
#ifdef IOT261_NETWORK_TASKS
    if (xTaskCreate(wifi_task, "wifi", 4096, nullptr, 1, nullptr) != pdPASS) {
        Serial.println("[FreeRTOS] Could not start wifi task");
    }
    if (gateway_ready && xTaskCreate(gateway_task, "gateway", 8192, nullptr, 1, nullptr) != pdPASS) {
        Serial.println("[FreeRTOS] Could not start gateway task");
    }
    if (xTaskCreate(web_ota_task, "web_ota", 8192, nullptr, 1, nullptr) != pdPASS) {
        Serial.println("[FreeRTOS] Could not start web_ota task");
    }
#else
    (void)gateway_ready;
    start_wifi();
#endif
}

#ifdef IOT261_NETWORK_TASKS
void loop() {
    // Arduino continues to run loopTask. Block it while the application tasks work.
    vTaskDelay(portMAX_DELAY);
}
#else
void loop() {
    // The standalone E06 build keeps its original polling loop.
    sensor.update(millis());
    maintain_wifi();
    service_web_and_ota();
    gateway.tick(millis());
    delay(2);
}
#endif
