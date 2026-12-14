#pragma once

#include <Arduino.h>
#include <DHT20.h>
#ifdef IOT261_TINYML
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#endif

struct TempHumidityReading {
    bool valid = false;
    float anomaly_score = -1;  // No inference for this sample.
    uint32_t inference_us = 0;
    float temperature_c = 0;
    float humidity_pct = 0;
    uint32_t sampled_at_ms = 0;
    int status = -101;  // -101: no sample yet; DHT20 status otherwise.
};

class TempHumiditySensor {
public:
    TempHumiditySensor(uint8_t sda_gpio, uint8_t scl_gpio);

    // Starts the configured I2C bus and checks for the DHT20 at address 0x38.
    bool begin();
    // Returns true only when a new read was attempted (once every 5 seconds).
    bool update(uint32_t now_ms);
    TempHumidityReading reading() const;
#ifdef IOT261_TINYML
    bool start_tasks();
#endif

private:
    static constexpr uint32_t kSampleIntervalMs = 5000;
    uint8_t sda_gpio_;
    uint8_t scl_gpio_;
    DHT20 dht_;
    bool initialized_ = false;
    uint32_t last_attempt_ms_ = 0;
    TempHumidityReading latest_;
#ifdef IOT261_TINYML
    QueueHandle_t raw_ = nullptr;
    QueueHandle_t processed_ = nullptr;
#endif
};
