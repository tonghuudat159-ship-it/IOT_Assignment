// Hardware check only. Supply verified YoloUNO I2C and LED pins in the ignored local file.
#include <Arduino.h>
#include "e01_dht20_pins.local.h"
#include "led_output.h"
#include "temp_humidity_sensor.h"

#if !defined(E01_DHT20_SDA_GPIO) || !defined(E01_DHT20_SCL_GPIO) || \
    !defined(E01_LED_GPIO) || !defined(E01_LED_ACTIVE_HIGH)
#error "Configure E01_DHT20_SDA_GPIO, E01_DHT20_SCL_GPIO, E01_LED_GPIO and E01_LED_ACTIVE_HIGH"
#endif

#if E01_DHT20_SDA_GPIO == E01_DHT20_SCL_GPIO || \
    E01_DHT20_SDA_GPIO == E01_LED_GPIO || E01_DHT20_SCL_GPIO == E01_LED_GPIO
#error "DHT20 SDA/SCL and LED must use distinct verified GPIOs"
#endif

#if E01_DHT20_SDA_GPIO < 0 || E01_DHT20_SCL_GPIO < 0 || E01_LED_GPIO < 0
#error "Replace placeholder GPIOs with verified board pins"
#endif

namespace {
TempHumiditySensor sensor(E01_DHT20_SDA_GPIO, E01_DHT20_SCL_GPIO);
LedOutput led(E01_LED_GPIO, E01_LED_ACTIVE_HIGH);
}

void setup() {
    Serial.begin(115200);
    const uint32_t started_ms = millis();
    while (!Serial && millis() - started_ms < 2000) delay(10);
    led.begin();
    Serial.printf("[E01] DHT20 I2C connected=%d; send 1/0 to set LED\n", sensor.begin());
}

void loop() {
    while (Serial.available()) {
        const char command = static_cast<char>(Serial.read());
        if (command == '1' || command == '0') {
            led.set(command == '1');
            Serial.printf("[E01] led_commanded_on=%d\n", led.is_on());
        }
    }
    if (sensor.update(millis())) {
        const TempHumidityReading sample = sensor.reading();
        if (sample.valid) {
            Serial.printf("[E01] sampled_at_ms=%lu temperature_c=%.2f humidity_pct=%.2f led_commanded_on=%d\n",
                          static_cast<unsigned long>(sample.sampled_at_ms),
                          sample.temperature_c, sample.humidity_pct, led.is_on());
        } else {
            Serial.printf("[E01] DHT20 read failed; status=%d at_ms=%lu\n",
                          sample.status, static_cast<unsigned long>(sample.sampled_at_ms));
        }
    }
    delay(10);
}
