#include "temp_humidity_sensor.h"

#include <cmath>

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
    return latest_;
}
