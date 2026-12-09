#pragma once

#include <Arduino.h>
#include <DHT20.h>

struct TempHumidityReading {
    bool valid = false;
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

private:
    static constexpr uint32_t kSampleIntervalMs = 5000;
    uint8_t sda_gpio_;
    uint8_t scl_gpio_;
    DHT20 dht_;
    bool initialized_ = false;
    uint32_t last_attempt_ms_ = 0;
    TempHumidityReading latest_;
};
