// Compile/link probe; never upload. No I2C bus, sensor or LED is initialized.
#include <Arduino.h>
#include <DHT20.h>
#include <Adafruit_NeoPixel.h>

namespace {
volatile bool runApiProbe = false;

void exercisePeripheralApis() {
    DHT20 sensor;
    (void)sensor.getTemperature();
    (void)sensor.getHumidity();
    Adafruit_NeoPixel pixels;
    (void)pixels.numPixels();
}
}

void setup() {
    if (runApiProbe) {
        exercisePeripheralApis();
    }
}

void loop() {}
