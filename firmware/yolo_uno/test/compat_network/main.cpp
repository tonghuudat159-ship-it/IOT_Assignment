// Compile/link probe; never upload. No connection or application data is sent.
#include <Arduino.h>
#include <ThingsBoard.h>
#include <Arduino_MQTT_Client.h>
#include <ArduinoHttpClient.h>
#include <WiFiClient.h>
#include <Update.h>
#include <HTTPClient.h>

namespace {
volatile bool runApiProbe = false;

void exerciseNetworkApis() {
    WiFiClient transport;
    HttpClient http(transport, "example.invalid", 80);
    http.setHttpResponseTimeout(100);
    PubSubClient mqtt(transport);
    mqtt.setBufferSize(256);
    Arduino_MQTT_Client adapter(transport);
    ThingsBoard cloud(adapter);
    StaticJsonDocument<64> document;
    document["compile_probe"] = true;
    char output[64];
    serializeJson(document, output, sizeof(output));
}
}

void setup() {
    // Volatile guard keeps API references linked without executing the probe.
    if (runApiProbe) {
        exerciseNetworkApis();
    }
}

void loop() {}
