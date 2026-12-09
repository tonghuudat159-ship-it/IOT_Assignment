#include "led_output.h"

LedOutput::LedOutput(uint8_t gpio_pin, bool active_high)
    : gpio_pin_(gpio_pin), active_high_(active_high) {}

void LedOutput::begin() {
    // Preload the inactive level before enabling output to avoid an LED pulse.
    digitalWrite(gpio_pin_, active_high_ ? LOW : HIGH);
    pinMode(gpio_pin_, OUTPUT);
    is_on_ = false;
    initialized_ = true;
}

bool LedOutput::set(bool on) {
    if (!initialized_) {
        return false;
    }

    digitalWrite(gpio_pin_, on == active_high_ ? HIGH : LOW);
    is_on_ = on;
    return true;
}

bool LedOutput::is_on() const {
    return is_on_;
}
