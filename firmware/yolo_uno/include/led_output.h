#pragma once

#include <Arduino.h>
#ifdef IOT261_NETWORK_TASKS
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>
#endif

class LedOutput {
public:
    LedOutput(uint8_t gpio_pin, bool active_high);

    void begin();
    bool set(bool on);
    bool is_on() const;

private:
    uint8_t gpio_pin_;
    bool active_high_;
    bool initialized_ = false;
    bool is_on_ = false;
#ifdef IOT261_NETWORK_TASKS
    StaticSemaphore_t storage_;
    SemaphoreHandle_t mutex_ = nullptr;
#endif
};
