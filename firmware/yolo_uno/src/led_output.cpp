#include "led_output.h"

LedOutput::LedOutput(uint8_t gpio_pin, bool active_high)
    : gpio_pin_(gpio_pin), active_high_(active_high) {}

void LedOutput::begin() {
    // Preload the inactive level before enabling output to avoid an LED pulse.
    digitalWrite(gpio_pin_, active_high_ ? LOW : HIGH);
    pinMode(gpio_pin_, OUTPUT);
    is_on_ = false;
#ifdef IOT261_NETWORK_TASKS
    mutex_ = xSemaphoreCreateMutexStatic(&storage_);
    initialized_ = mutex_ != nullptr;
#else
    initialized_ = true;
#endif
}

bool LedOutput::set(bool on) {
    if (!initialized_) {
        return false;
    }

#ifdef IOT261_NETWORK_TASKS
    xSemaphoreTake(mutex_, portMAX_DELAY);
#endif
    digitalWrite(gpio_pin_, on == active_high_ ? HIGH : LOW);
    is_on_ = on;
#ifdef IOT261_NETWORK_TASKS
    xSemaphoreGive(mutex_);
#endif
    return true;
}

bool LedOutput::is_on() const {
#ifdef IOT261_NETWORK_TASKS
    if (!initialized_) return false;
    xSemaphoreTake(mutex_, portMAX_DELAY);
    const bool on = is_on_;
    xSemaphoreGive(mutex_);
    return on;
#else
    return is_on_;
#endif
}
