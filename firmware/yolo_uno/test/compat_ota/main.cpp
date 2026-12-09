// Compile/link probe for both server types; never upload or start a server.
#include <Arduino.h>
#include <ElegantOTA.h>

namespace {
volatile bool runApiProbe = false;

void exerciseOtaApis() {
    // The server exists only inside the guarded compile/link probe.
#if ELEGANTOTA_USE_ASYNC_WEBSERVER
    AsyncWebServer server(80);
#else
    WebServer server(80);
#endif
    ElegantOTA.setAutoReboot(false);
    (void)server;
}
}

void setup() {
    if (runApiProbe) {
        exerciseOtaApis();
    }
}

void loop() {}
