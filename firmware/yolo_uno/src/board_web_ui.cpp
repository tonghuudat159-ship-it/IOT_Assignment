#include "board_web_ui.h"

namespace {
const char kPage[] PROGMEM = R"html(<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>YoloUNO · Climate & LED</title>
<style>
:root{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:#142d39;background:#eaf2f4}
*{box-sizing:border-box}body{margin:0;min-width:280px}
.shell{max-width:1080px;margin:auto;padding:28px 24px 56px}
header{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:48px}
.brand{display:flex;align-items:center;gap:12px;font-size:14px;font-weight:800;letter-spacing:.12em}
.brand-mark{width:36px;height:36px;display:grid;place-items:center;border-radius:11px;color:white;background:#126d77;font-size:16px;letter-spacing:0}
.connection{display:inline-flex;align-items:center;gap:8px;border:1px solid #c7d9dc;border-radius:999px;padding:8px 12px;background:#f8fbfb;color:#516973;font-size:13px;font-weight:700}
.dot{width:8px;height:8px;border-radius:50%;background:#9eabb1}.connection.online .dot{background:#14a78a;box-shadow:0 0 0 3px #d7f4ea}.connection.offline .dot{background:#df705f}
.eyebrow{margin:0 0 10px;color:#147e82;font-size:12px;font-weight:800;letter-spacing:.17em;text-transform:uppercase}
h1{font-size:clamp(30px,5vw,52px);line-height:1.08;letter-spacing:-.045em;margin:0 0 14px}
.intro{color:#5a717b;line-height:1.6;margin:0 0 28px;max-width:55ch}
.grid{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(300px,.8fr);gap:18px}
.card{border:1px solid #d7e4e6;border-radius:24px;background:#fff;box-shadow:0 10px 30px #294e5610;padding:28px}
.card h2{font-size:18px;letter-spacing:-.02em;margin:0}.sub{color:#6d828b;font-size:13px;margin:8px 0 0}
.light-card{background:linear-gradient(145deg,#123c49,#126a70);color:white;border:0;min-height:336px;display:flex;flex-direction:column;justify-content:space-between}
.light-card .sub{color:#b6dbd9}.light-card .eyebrow{color:#8eebd5}
.readings{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:34px}
.reading{border-top:1px solid #ffffff45;padding-top:20px}
.reading output{display:block;font-size:clamp(44px,5vw,64px);font-weight:750;letter-spacing:-.07em;line-height:1.2;font-variant-numeric:tabular-nums}
.reading-label{color:#b6dbd9;font-size:13px;font-weight:700;margin:0 0 12px}
.unit{color:#b6dbd9;font-size:14px;font-weight:650}
.led-card{display:flex;flex-direction:column}.led-display{display:flex;align-items:center;gap:17px;margin:45px 0 auto}
.lamp{width:62px;height:62px;border-radius:20px;display:grid;place-items:center;background:#e8eff1}
.lamp:before{content:"";width:27px;height:27px;border-radius:50%;background:#9eafb4;box-shadow:0 0 0 6px #d8e2e4}
.lamp.on{background:#fff5dc}.lamp.on:before{background:#f1b84b;box-shadow:0 0 0 6px #fce7ae,0 0 24px #f3c45c}
.led-state{font-size:30px;font-weight:750;letter-spacing:-.04em}.state-note{display:block;color:#6d828b;font-size:13px;margin-top:2px}
.actions{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:34px}
button{font:inherit;font-weight:750;font-size:14px;border:1px solid #c9dadd;border-radius:12px;padding:13px 8px;background:#f7fafb;color:#18434b;cursor:pointer;min-height:48px}
button:hover:not(:disabled){border-color:#147e82;background:#e9f7f3}button.selected{background:#126d77;color:white;border-color:#126d77}
button:disabled{cursor:wait;opacity:.65}button:focus-visible{outline:3px solid #efbd57;outline-offset:3px}
.meta{display:flex;flex-wrap:wrap;gap:8px 28px;margin:20px 2px 0;color:#5a717b;font-size:13px}
.meta strong{color:#233e48;font-variant-numeric:tabular-nums}.message{min-height:22px;margin:18px 2px 0;color:#ad453c;font-size:14px;font-weight:650}
@media(max-width:700px){.shell{padding:20px 16px 36px}header{margin-bottom:34px}.grid{grid-template-columns:1fr}.card{padding:22px;border-radius:20px}.light-card{min-height:290px}.led-display{margin:30px 0 0}.actions{margin-top:30px}}
@media(max-width:380px){header{align-items:flex-start;flex-direction:column;gap:14px}.readings{gap:10px}.reading output{font-size:42px}}
</style>
</head>
<body><div class="shell">
<header><div class="brand"><span class="brand-mark" aria-hidden="true">Y</span><span>YOLOUNO / IOT LAB</span></div><div id="connection" class="connection" role="status"><span class="dot"></span><span id="connection-text">Connecting</span></div>
)html"
#ifdef BOARD_WEB_OTA
R"html(<a href="/ota" style="color:#126d77;font-weight:700">Firmware update</a>)html"
#endif
R"html(</header>
<main>
<p class="eyebrow">On-device dashboard</p>
<h1>Climate & LED</h1>
<p class="intro">Live temperature and relative humidity readings from the DHT20 sensor on YoloUNO.</p>
<div class="grid">
<section class="card light-card" aria-labelledby="climate-title"><div><p class="eyebrow">DHT20 sensor</p><h2 id="climate-title">Room conditions</h2><p class="sub">I²C temperature and relative humidity</p></div><div class="readings"><div class="reading"><p class="reading-label">Temperature</p><output id="temperature" aria-label="Temperature in degrees Celsius">--</output><span class="unit">°C</span></div><div class="reading"><p class="reading-label">Humidity</p><output id="humidity" aria-label="Relative humidity in percent">--</output><span class="unit">% RH</span></div></div></section>
<section class="card led-card" aria-labelledby="led-title"><div><p class="eyebrow">Control</p><h2 id="led-title">LED</h2><p class="sub">Last commanded state on the board</p></div><div class="led-display"><span id="lamp" class="lamp" aria-hidden="true"></span><div><output id="led" class="led-state">--</output><span class="state-note">Manual control</span></div></div><div class="actions"><button id="turn-on" type="button">Turn on</button><button id="turn-off" type="button">Turn off</button></div></section>
</div>
<div class="meta"><span>Sensor: <strong id="sensor-state">Waiting for data</strong></span><span>Sample time since boot: <strong id="sample-time">--</strong></span><span>Sensor sample: <strong>every 5 seconds</strong></span></div>
<p id="tinyml" class="meta" hidden></p>
<p id="message" class="message" role="alert" aria-live="polite"></p>
</main></div>
<script>
const el=id=>document.getElementById(id);
let polling=false,commandPending=false;
async function request(url,options={}){
  const controller=new AbortController();
  const timeout=setTimeout(()=>controller.abort(),3000);
  try{const response=await fetch(url,{...options,signal:controller.signal,cache:'no-store'});
    if(!response.ok)throw Error('HTTP '+response.status);
    return await response.json();
  }finally{clearTimeout(timeout)}
}
function render(d){
  el('connection').className='connection online';el('connection-text').textContent='Connected';
  el('temperature').textContent=d.sensor_ready?Number(d.temperature_c).toFixed(1):'--';
  el('humidity').textContent=d.sensor_ready?Number(d.humidity_pct).toFixed(1):'--';
  el('sensor-state').textContent=d.sensor_ready?'Ready':d.sensor_status===-101?'Waiting for first sample':'Read failed (code '+d.sensor_status+')';
  el('sample-time').textContent=d.sampled_at_ms?(d.sampled_at_ms/1000).toFixed(1)+' s':'--';
  const ml=el('tinyml');
  ml.hidden=!Number.isFinite(d.anomaly_score);
  ml.textContent=ml.hidden?'':'TinyML · '+(d.anomaly_score>=0.5?'Anomaly':'Normal')+' · score '+d.anomaly_score.toFixed(4)+' · '+d.inference_us+' µs';
  el('led').textContent=d.led_on?'On':'Off';
  el('lamp').classList.toggle('on',d.led_on);
  el('turn-on').classList.toggle('selected',d.led_on);
  el('turn-off').classList.toggle('selected',!d.led_on);
  el('turn-on').setAttribute('aria-pressed',String(d.led_on));
  el('turn-off').setAttribute('aria-pressed',String(!d.led_on));
  el('message').textContent='';
}
function showError(text){
  el('connection').className='connection offline';el('connection-text').textContent='Disconnected';
  el('temperature').textContent='--';el('humidity').textContent='--';el('sample-time').textContent='--';
  el('tinyml').textContent='';
  el('sensor-state').textContent='No data';el('led').textContent='Unknown';
  el('lamp').classList.remove('on');el('turn-on').classList.remove('selected');el('turn-off').classList.remove('selected');
  el('message').textContent=text;
}
async function refresh(){
  if(polling||commandPending)return;
  polling=true;
  try{const data=await request('/api/status');if(!commandPending)render(data)}
  catch(e){if(!commandPending)showError('Could not read YoloUNO status. Check Wi-Fi and try again.')}
  finally{polling=false}
}
async function setLed(state){
  if(commandPending)return;
  commandPending=true;el('turn-on').disabled=true;el('turn-off').disabled=true;
  try{const data=await request('/api/led',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'state='+state});render(data)}
  catch(e){showError('Could not send the LED command. Check the connection and try again.')}
  finally{commandPending=false;el('turn-on').disabled=false;el('turn-off').disabled=false}
}
el('turn-on').addEventListener('click',()=>setLed('on'));
el('turn-off').addEventListener('click',()=>setLed('off'));
refresh();setInterval(refresh,1000);
</script></body></html>)html";
}

BoardWebUi::BoardWebUi(WebServer& server, TempHumiditySensor& sensor, LedOutput& led)
    : server_(server), sensor_(sensor), led_(led) {}

void BoardWebUi::register_routes() {
    server_.on("/", HTTP_GET, [this]() { server_.send_P(200, "text/html; charset=utf-8", kPage); });
    server_.on("/api/status", HTTP_GET, [this]() { send_status(); });
    server_.on("/api/led", HTTP_POST, [this]() { set_led(); });
    server_.onNotFound([this]() { server_.send(404, "application/json", "{\"error\":\"not_found\"}"); });
}

void BoardWebUi::send_status() {
    const TempHumidityReading reading = sensor_.reading();
    char body[256];
    if (reading.valid) {
        snprintf(body, sizeof(body),
                 "{\"sensor_ready\":true,\"temperature_c\":%.2f,\"humidity_pct\":%.2f,\"sampled_at_ms\":%lu,\"sensor_status\":0,\"led_on\":%s}",
                 reading.temperature_c, reading.humidity_pct,
                 static_cast<unsigned long>(reading.sampled_at_ms), led_.is_on() ? "true" : "false");
        if (reading.anomaly_score >= 0) {
            const size_t offset = strlen(body) - 1;
            snprintf(body + offset, sizeof(body) - offset,
                     ",\"anomaly_score\":%.6f,\"inference_us\":%lu}",
                     reading.anomaly_score, static_cast<unsigned long>(reading.inference_us));
        }
    } else {
        snprintf(body, sizeof(body),
                 "{\"sensor_ready\":false,\"temperature_c\":null,\"humidity_pct\":null,\"sampled_at_ms\":%lu,\"sensor_status\":%d,\"led_on\":%s}",
                 static_cast<unsigned long>(reading.sampled_at_ms), reading.status,
                 led_.is_on() ? "true" : "false");
    }
    server_.sendHeader("Cache-Control", "no-store");
    server_.send(200, "application/json", body);
}

void BoardWebUi::set_led() {
    if (!server_.hasArg("state")) {
        server_.send(400, "application/json", "{\"error\":\"missing_state\"}");
        return;
    }
    const String state = server_.arg("state");
    if (state != "on" && state != "off") {
        server_.send(400, "application/json", "{\"error\":\"invalid_state\"}");
        return;
    }
    if (!led_.set(state == "on")) {
        server_.send(503, "application/json", "{\"error\":\"led_not_ready\"}");
        return;
    }
    send_status();
}
