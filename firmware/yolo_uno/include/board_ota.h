#pragma once

#include <Arduino.h>
#include <WebServer.h>

class BoardOta {
public:
    BoardOta(WebServer& server, const char* username, const char* password,
             const char* version);
    void register_routes();
    void tick(uint32_t now_ms);

private:
    bool authorize();
    void send_status();
    void handle_upload();
    void finish_upload();
    void fail(const char* message);

    WebServer& server_;
    const char* username_;
    const char* password_;
    const char* version_;
    size_t expected_size_ = 0;
    bool upload_started_ = false;
    bool upload_ok_ = false;
    bool reboot_pending_ = false;
    uint32_t reboot_at_ms_ = 0;
    String error_;
};
