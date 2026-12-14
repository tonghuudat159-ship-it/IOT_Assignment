#pragma once

#include <WebServer.h>
#include "led_output.h"
#include "temp_humidity_sensor.h"

class BoardWebUi {
public:
    BoardWebUi(WebServer& server, TempHumiditySensor& sensor, LedOutput& led);
    void register_routes();

private:
    void send_status();
    void set_led();

    WebServer& server_;
    TempHumiditySensor& sensor_;
    LedOutput& led_;
};
