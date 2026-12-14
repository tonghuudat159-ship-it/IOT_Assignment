#include "temp_humidity_sensor.h"

#include <cmath>
#ifdef IOT261_TINYML
#include <freertos/task.h>
#include "dht_inference.h"
#endif

namespace {
constexpr int kInvalidRange = -100;
constexpr int kInvalidPins = -102;
}

TempHumiditySensor::TempHumiditySensor(uint8_t sda_gpio, uint8_t scl_gpio)
    : sda_gpio_(sda_gpio), scl_gpio_(scl_gpio) {}

bool TempHumiditySensor::begin() {
    if (sda_gpio_ == scl_gpio_) {
        latest_.status = kInvalidPins;
        return false;
    }
    initialized_ = true;
    last_attempt_ms_ = millis();
    const bool connected = dht_.begin(sda_gpio_, scl_gpio_);
    latest_.status = connected ? -101 : DHT20_ERROR_CONNECT;
    return connected;
}

bool TempHumiditySensor::update(uint32_t now_ms) {
    if (!initialized_ || now_ms - last_attempt_ms_ < kSampleIntervalMs) return false;
    last_attempt_ms_ = now_ms;
    latest_.valid = false;
    latest_.sampled_at_ms = now_ms;

    if (!dht_.isConnected()) {
        latest_.status = DHT20_ERROR_CONNECT;
        return true;
    }
    // DHT20::read() spins forever if the bus stays busy after a disconnect.
    if (dht_.requestData() != 0) {
        latest_.status = DHT20_ERROR_CONNECT;
        return true;
    }
    const uint32_t started = millis();
    delay(80);
    while (dht_.isMeasuring()) {
        if (millis() - started >= 250) {
            latest_.status = DHT20_ERROR_READ_TIMEOUT;
            return true;
        }
        delay(5);
    }
    const int bytes = dht_.readData();
    const int status = bytes < 0 ? bytes : dht_.convert();
    if (status != DHT20_OK) {
        latest_.status = status;
        return true;
    }

    const float temperature = dht_.getTemperature();
    const float humidity = dht_.getHumidity();
    if (!std::isfinite(temperature) || !std::isfinite(humidity) ||
        temperature < -40.0f || temperature > 80.0f ||
        humidity < 0.0f || humidity > 100.0f) {
        latest_.status = kInvalidRange;
        return true;
    }
    latest_.temperature_c = temperature;
    latest_.humidity_pct = humidity;
    latest_.status = DHT20_OK;
    latest_.valid = true;
    return true;
}

TempHumidityReading TempHumiditySensor::reading() const {
#ifdef IOT261_TINYML
    TempHumidityReading sample;
    if (processed_) xQueuePeek(processed_, &sample, 0);
    if (sample.valid && millis() - sample.sampled_at_ms > 7500) {
        sample.valid = false;
        sample.status = DHT20_ERROR_READ_TIMEOUT;
    }
    return sample;
#else
    return latest_;
#endif
}

#ifdef IOT261_TINYML
bool TempHumiditySensor::start_tasks() {
    // Each queue holds one complete snapshot. A slow client never blocks I2C.
    raw_ = xQueueCreate(1, sizeof(TempHumidityReading));
    processed_ = xQueueCreate(1, sizeof(TempHumidityReading));
    if (!raw_ || !processed_) return false;
    const auto classify = [](void* context) {
        auto& sensor = *static_cast<TempHumiditySensor*>(context);
        const bool ready = init_inference();
        if (!ready) Serial.println("[TinyML] Init failed. Sending sensor values only.");
        TempHumidityReading sample;
        for (;;) {
            if (xQueueReceive(sensor.raw_, &sample, portMAX_DELAY) != pdTRUE) continue;
            if (sample.valid && ready) {
                const uint32_t start = micros();
                float score;
                if (infer_dht(sample.temperature_c, sample.humidity_pct, score)) {
                    sample.anomaly_score = score;
                    sample.inference_us = micros() - start;
                    Serial.printf("[TinyML] T=%.2f H=%.2f score=%.4f %s %lu us\n",
                                  sample.temperature_c, sample.humidity_pct, score,
                                  score >= 0.5f ? "anomaly" : "normal",
                                  static_cast<unsigned long>(sample.inference_us));
                } else {
                    Serial.println("[TinyML] Inference failed");
                }
            }
            xQueueOverwrite(sensor.processed_, &sample);
        }
    };
    const auto acquire = [](void* context) {
        auto& sensor = *static_cast<TempHumiditySensor*>(context);
        for (;;) {
            if (sensor.update(millis())) {
                xQueueOverwrite(sensor.raw_, &sensor.latest_);
            }
            vTaskDelay(pdMS_TO_TICKS(50));
        }
    };
    TaskHandle_t worker = nullptr;
    if (xTaskCreate(classify, "tinyml", 12288, this, 1, &worker) != pdPASS) return false;
    if (xTaskCreate(acquire, "dht20", 4096, this, 2, nullptr) != pdPASS) {
        vTaskDelete(worker);
        return false;
    }
    return true;
}
#endif
