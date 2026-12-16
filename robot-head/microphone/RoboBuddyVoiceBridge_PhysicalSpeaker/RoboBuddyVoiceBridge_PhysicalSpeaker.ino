/*
  RoboBuddy Combined Live Voice Bridge
  ESP32-S3 + dual INMP441 microphones + MAX98357A physical speaker.

  This is the SINGLE active sketch that combines the useful features of:
    - RoboBuddyVoiceBridge_PhysicalSpeaker.ino
    - RoboBuddyVoiceBridge_LiveStreaming.ino

  Audio path:
    INMP441 -> 16 kHz mono PCM -> WebSocket /api/live -> existing College AI
    -> existing Gemma/FAISS pipeline -> existing neural TTS/cache -> PCM stream
    -> MAX98357A -> speaker.

  Microphones (shared I2S clock/data):
    INMP441 #1: VDD=3V3, GND=GND, SCK=GPIO4, WS=GPIO5, SD=GPIO6, L/R=GND
    INMP441 #2: VDD=3V3, GND=GND, SCK=GPIO4, WS=GPIO5, SD=GPIO6, L/R=3V3

  MAX98357A:
    VIN=5V only if the breakout board supports 5V; GND=GND
    BCLK=GPIO15, LRC/WS=GPIO16, DIN=GPIO17
    SPK+ and SPK- connect ONLY to speaker terminals. Never connect SPK- to GND.

  Arduino libraries:
    - WebSockets by Markus Sattler
    - ArduinoJson by Benoit Blanchon (v6 or v7)
    - ESP32 board package (ESP32-S3)

  IMPORTANT:
    1. Set Wi-Fi and laptop IP below before uploading.
    2. Start the RoboBuddy bridge (port 8000) and College AI server (port 8001).
    3. Approve the device from the laptop dashboard on first pairing.
    4. Serial Monitor: 1=CH0, 2=CH1, m=auto-select and lock stronger mic,
       l=cycle language auto/Tamil/English, t=speaker test, h=help.
    5. Keep the TFT disconnected during audio troubleshooting.
*/

#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>
#include "driver/i2s.h"
#include <math.h>
#include <string.h>

// -------------------- LOCAL NETWORK SETTINGS --------------------
// Replace these placeholders with your own network details.
// Do not publish real Wi-Fi credentials in a public repository.
const char* WIFI_SSID = "YOUR_WIFI_NAME";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* SERVER_HOST = "192.168.1.100";  // Laptop IPv4 from ipconfig
static constexpr uint16_t SERVER_PORT = 8000;
const char* DEVICE_TOKEN = "";              // Optional: same as ROBOBUDDY_DEVICE_TOKEN
const char* DEVICE_ID = "robobuddy-esp32s3";

// -------------------- AUDIO CONFIGURATION --------------------
static constexpr i2s_port_t MIC_PORT = I2S_NUM_0;
static constexpr i2s_port_t SPK_PORT = I2S_NUM_1;

static constexpr int MIC_BCLK = 4;
static constexpr int MIC_WS = 5;
static constexpr int MIC_DIN = 6;
static constexpr int SPK_BCLK = 15;
static constexpr int SPK_WS = 16;
static constexpr int SPK_DOUT = 17;

static constexpr uint32_t SAMPLE_RATE = 16000;
static constexpr size_t FRAMES_PER_READ = 256;
static constexpr uint32_t MAX_CAPTURE_MS = 20000;

// Adjust only after observing the RMS messages in Serial Monitor.
static constexpr uint32_t MIC_RMS_THRESHOLD = 260;
static constexpr float MIC_SOFTWARE_GAIN = 1.45f;
static constexpr float SPEAKER_SOFTWARE_GAIN = 1.10f;

static constexpr uint32_t PAIR_POLL_MS = 5000;
static constexpr uint32_t HEARTBEAT_MS = 8000;

static constexpr size_t PLAYBACK_BLOCK_SAMPLES = 256;
static constexpr UBaseType_t PLAYBACK_QUEUE_LENGTH = 10;

// -------------------- GLOBAL STATE --------------------
WebSocketsClient ws;          // Audio stream for one question/answer
WebSocketsClient controlWs;   // Persistent dashboard start/stop channel
int32_t rawMic[FRAMES_PER_READ * 2];
int16_t conditionedMic[FRAMES_PER_READ * 2];

// Per-channel DC blocker state. This removes low-frequency DC offset before
// RMS/VAD measurement and before PCM is sent to Whisper.
int32_t micPrevInput[2] = {0, 0};
int32_t micPrevOutput[2] = {0, 0};

struct AudioBlock {
  uint16_t samples;
  int16_t stereo[PLAYBACK_BLOCK_SAMPLES * 2];
};

QueueHandle_t playbackQueue = nullptr;
TaskHandle_t playbackTaskHandle = nullptr;

volatile bool wsConnected = false;
volatile bool serverDone = false;
volatile bool requestFailed = false;
volatile bool playbackBusy = false;
volatile bool playbackError = false;
volatile uint32_t pendingAudioBlocks = 0;
volatile bool deviceApproved = false;
volatile bool controlWsConnected = false;
volatile bool controlWsStarted = false;
volatile bool remoteListenRequested = false;
volatile bool remoteStopRequested = false;

String requestError;
String detectedTranscript;
String languageHint = "auto";

uint32_t lastPairPoll = 0;
uint32_t lastHeartbeat = 0;
bool micReady = false;
bool speakerReady = false;

// -------------------- FUNCTION DECLARATIONS --------------------
bool connectWiFi();
bool requestPairing();
bool pollPairingStatus();
bool sendHeartbeat();
bool initMic();
bool initSpeaker();
void playbackTask(void* parameter);
void onWsEvent(WStype_t type, uint8_t* payload, size_t length);
void onControlWsEvent(WStype_t type, uint8_t* payload, size_t length);
bool askLive(char channel);
void speakerTest();
void printHelp();
String serverBaseUrl();

// -------------------- SETUP --------------------
void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println("==============================================");
  Serial.println(" RoboBuddy Combined Live Voice Bridge");
  Serial.println(" ESP32-S3 | Dual INMP441 | MAX98357A");
  Serial.println("==============================================");

  playbackQueue = xQueueCreate(PLAYBACK_QUEUE_LENGTH, sizeof(AudioBlock));
  if (playbackQueue == nullptr) {
    Serial.println("[FATAL] Could not allocate speaker playback queue.");
    while (true) delay(1000);
  }

  if (xTaskCreatePinnedToCore(
        playbackTask, "RoboBuddySpeaker", 4096, nullptr, 3,
        &playbackTaskHandle, 0) != pdPASS) {
    Serial.println("[FATAL] Could not start speaker playback task.");
    while (true) delay(1000);
  }

  micReady = initMic();
  if (!micReady) {
    Serial.println("[FATAL] Microphone I2S initialization failed.");
    while (true) delay(1000);
  }

  speakerReady = initSpeaker();
  if (!speakerReady) {
    Serial.println("[FATAL] Speaker I2S initialization failed.");
    while (true) delay(1000);
  }

  if (!connectWiFi()) {
    Serial.println("[WARN] Wi-Fi is not connected. It will retry automatically.");
  } else {
    requestPairing();
  }

  ws.onEvent(onWsEvent);
  ws.setReconnectInterval(0);
  ws.enableHeartbeat(15000, 3000, 2);

  controlWs.onEvent(onControlWsEvent);
  controlWs.setReconnectInterval(5000);
  controlWs.enableHeartbeat(15000, 3000, 2);

  printHelp();
}

// -------------------- MAIN LOOP --------------------
void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    static uint32_t lastReconnect = 0;
    if (millis() - lastReconnect >= 10000) {
      lastReconnect = millis();
      connectWiFi();
    }
  } else {
    // Retry the pairing request itself, not just the status check. If the
    // ESP32 boots on battery before the laptop server is ready, the first
    // POST may fail. A status-only poll would then wait forever because the
    // server has never received a pairing request.
    if (!deviceApproved && millis() - lastPairPoll >= PAIR_POLL_MS) {
      lastPairPoll = millis();
      Serial.println("[PAIR] Device is not approved; retrying pairing request...");
      requestPairing();
    }
    if (deviceApproved && millis() - lastHeartbeat >= HEARTBEAT_MS) {
      lastHeartbeat = millis();
      if (!sendHeartbeat()) {
        deviceApproved = false;
        Serial.println("[PAIR] Heartbeat failed. Checking approval again.");
      }
    }
  }

  ws.loop();
  controlWs.loop();

  if (deviceApproved && WiFi.status() == WL_CONNECTED && !controlWsStarted) {
    String controlPath = String("/api/control?device_id=") + DEVICE_ID;
    if (DEVICE_TOKEN[0] != '\0') controlPath += String("&token=") + DEVICE_TOKEN;
    controlWs.begin(SERVER_HOST, SERVER_PORT, controlPath);
    controlWsStarted = true;
    Serial.println("[CONTROL] Connecting dashboard microphone control...");
  }
  if (!deviceApproved && controlWsStarted) {
    controlWs.disconnect();
    controlWsStarted = false;
    controlWsConnected = false;
  }

  if (remoteListenRequested) {
    remoteListenRequested = false;
    if (deviceApproved && WiFi.status() == WL_CONNECTED) {
      Serial.println("[CONTROL] Dashboard requested dual-microphone listening.");
      askLive('b');
    } else {
      Serial.println("[CONTROL] Cannot listen: device is not approved or Wi-Fi is offline.");
    }
  }

  if (!Serial.available()) {
    delay(2);
    return;
  }

  char command = (char)Serial.read();
  if (command == '\r' || command == '\n' || command == ' ') return;

  if (command == 'h' || command == 'H' || command == '?') {
    printHelp();
  } else if (command == 't' || command == 'T') {
    speakerTest();
  } else if (command == 'l' || command == 'L') {
    if (languageHint == "auto") languageHint = "ta";
    else if (languageHint == "ta") languageHint = "en";
    else languageHint = "auto";
    Serial.printf("[LANGUAGE] Hint changed to: %s\n", languageHint.c_str());
  } else if (command == '1' || command == '2' || command == 'm' || command == 'M') {
    if (WiFi.status() != WL_CONNECTED) {
      Serial.println("[WIFI] Not connected. Check SSID, password and laptop network.");
    } else if (!deviceApproved) {
      Serial.println("[PAIR] Device is not approved. Open the laptop dashboard and approve it.");
    } else {
      askLive(command == 'M' ? 'm' : command);
    }
  } else {
    Serial.println("[INFO] Type h for help.");
  }
}

// -------------------- HELP --------------------
void printHelp() {
  Serial.println();
  Serial.println("COMMANDS");
  Serial.println("  1 = use microphone CH0 (L/R pin to GND)");
  Serial.println("  2 = use microphone CH1 (L/R pin to 3V3)");
  Serial.println("  m = automatic microphone selection (legacy test mode)");
  Serial.println("  b = dual-channel capture; laptop compares both microphones independently");
  Serial.println("  Dashboard mic button = start/stop dual-mic capture");
  Serial.println("  l = cycle language hint: auto -> ta -> en -> auto");
  Serial.println("  t = play a 440 Hz speaker test tone");
  Serial.println("  h = show this help");
  Serial.printf("Current language hint: %s\n", languageHint.c_str());
  Serial.printf("Laptop bridge: %s\n", serverBaseUrl().c_str());
  Serial.println("Start both laptop servers: bridge :8000 and College AI :8001.");
  Serial.println();
}

String serverBaseUrl() {
  return String("http://") + SERVER_HOST + ":" + String(SERVER_PORT);
}

// -------------------- WI-FI --------------------
bool connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return true;

  if (String(WIFI_SSID) == "YOUR_WIFI_NAME" ||
      String(WIFI_PASSWORD) == "YOUR_WIFI_PASSWORD" ||
      String(SERVER_HOST) == "192.168.1.100") {
    Serial.println("[SETUP] Edit WIFI_SSID, WIFI_PASSWORD and SERVER_HOST first.");
    return false;
  }

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);
  Serial.printf("[WIFI] Connecting to %s", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  const uint32_t started = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - started < 20000) {
    delay(350);
    Serial.print(".");
  }
  Serial.println();

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[WIFI] Connection failed. Check credentials and 2.4 GHz Wi-Fi.");
    return false;
  }

  Serial.print("[WIFI] ESP32 IP: ");
  Serial.println(WiFi.localIP());
  Serial.printf("[WIFI] Laptop bridge: %s\n", serverBaseUrl().c_str());
  return true;
}

// -------------------- DEVICE PAIRING --------------------
bool requestPairing() {
  if (WiFi.status() != WL_CONNECTED) return false;

  HTTPClient http;
  const String url = serverBaseUrl() + "/api/pair/request";
  if (!http.begin(url)) return false;

  http.setConnectTimeout(4000);
  http.setTimeout(6000);
  http.addHeader("Content-Type", "application/json");

  StaticJsonDocument<192> request;
  request["device_id"] = DEVICE_ID;
  String body;
  serializeJson(request, body);

  const int status = http.POST(body);
  const String responseBody = http.getString();
  http.end();

  Serial.printf("[PAIR] Request status: %d\n", status);
  if (status < 200 || status >= 300) {
    Serial.printf("[PAIR] Laptop did not accept pairing request. HTTP=%d body=%s\n",
                  status, responseBody.c_str());
    Serial.println("[PAIR] Check SERVER_HOST, laptop bridge :8000 and Windows Firewall.");
    return false;
  }
  Serial.printf("[PAIR] Server response: %s\\n", responseBody.c_str());
  return pollPairingStatus();
}

bool pollPairingStatus() {
  if (WiFi.status() != WL_CONNECTED) return false;

  HTTPClient http;
  const String url = serverBaseUrl() + "/api/pair/status?device_id=" + DEVICE_ID;
  if (!http.begin(url)) return false;

  http.setConnectTimeout(4000);
  http.setTimeout(6000);
  const int status = http.GET();
  const String body = http.getString();
  http.end();

  if (status != HTTP_CODE_OK) {
    Serial.printf("[PAIR] Status HTTP %d: %s\n", status, body.c_str());
    return false;
  }

  StaticJsonDocument<384> response;
  if (deserializeJson(response, body)) {
    Serial.println("[PAIR] Invalid status response.");
    return false;
  }

  const String state = response["status"] | "NO REQUEST";
  const bool wasApproved = deviceApproved;
  deviceApproved = (state == "APPROVED");

  if (deviceApproved && !wasApproved) {
    Serial.println("[PAIR] APPROVED. Live voice Q&A is enabled.");
  } else if (state == "PENDING") {
    Serial.println("[PAIR] Waiting for approval in the laptop dashboard.");
  } else if (state == "REJECTED") {
    Serial.println("[PAIR] Pairing rejected. Reset pairing in the dashboard.");
  }
  return deviceApproved;
}

bool sendHeartbeat() {
  if (!deviceApproved || WiFi.status() != WL_CONNECTED) return false;

  HTTPClient http;
  const String url = serverBaseUrl() + "/api/device/heartbeat";
  if (!http.begin(url)) return false;

  http.setConnectTimeout(4000);
  http.setTimeout(6000);
  http.addHeader("Content-Type", "application/json");

  StaticJsonDocument<192> request;
  request["device_id"] = DEVICE_ID;
  String body;
  serializeJson(request, body);

  const int status = http.POST(body);
  const String responseBody = http.getString();
  http.end();

  if (status == HTTP_CODE_OK) return true;
  Serial.printf("[HEARTBEAT] HTTP %d: %s\n", status, responseBody.c_str());
  return false;
}

// -------------------- I2S MICROPHONE --------------------
bool initMic() {
  i2s_config_t config = {};
  config.mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX);
  config.sample_rate = SAMPLE_RATE;
  config.bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT;
  config.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT;
  config.communication_format = I2S_COMM_FORMAT_STAND_I2S;
  config.intr_alloc_flags = ESP_INTR_FLAG_LEVEL1;
  config.dma_buf_count = 6;
  config.dma_buf_len = FRAMES_PER_READ;
  config.use_apll = false;
  config.tx_desc_auto_clear = false;
  config.fixed_mclk = 0;

  i2s_pin_config_t pins = {};
  pins.bck_io_num = MIC_BCLK;
  pins.ws_io_num = MIC_WS;
  pins.data_out_num = I2S_PIN_NO_CHANGE;
  pins.data_in_num = MIC_DIN;

  esp_err_t error = i2s_driver_install(MIC_PORT, &config, 0, nullptr);
  if (error != ESP_OK) {
    Serial.printf("[MIC] Driver install failed: %d\n", (int)error);
    return false;
  }

  error = i2s_set_pin(MIC_PORT, &pins);
  if (error != ESP_OK) {
    Serial.printf("[MIC] Pin setup failed: %d\n", (int)error);
    i2s_driver_uninstall(MIC_PORT);
    return false;
  }

  i2s_zero_dma_buffer(MIC_PORT);
  Serial.println("[MIC] Ready: BCLK=4, WS=5, DATA=6.");
  return true;
}

// -------------------- I2S SPEAKER --------------------
bool initSpeaker() {
  i2s_config_t config = {};
  config.mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_TX);
  config.sample_rate = SAMPLE_RATE;
  config.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;
  config.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT;
  config.communication_format = I2S_COMM_FORMAT_STAND_I2S;
  config.intr_alloc_flags = ESP_INTR_FLAG_LEVEL1;
  config.dma_buf_count = 8;
  config.dma_buf_len = 512;
  config.use_apll = false;
  config.tx_desc_auto_clear = true;
  config.fixed_mclk = 0;

  i2s_pin_config_t pins = {};
  pins.bck_io_num = SPK_BCLK;
  pins.ws_io_num = SPK_WS;
  pins.data_out_num = SPK_DOUT;
  pins.data_in_num = I2S_PIN_NO_CHANGE;

  esp_err_t error = i2s_driver_install(SPK_PORT, &config, 0, nullptr);
  if (error != ESP_OK) {
    Serial.printf("[SPK] Driver install failed: %d\n", (int)error);
    return false;
  }

  error = i2s_set_pin(SPK_PORT, &pins);
  if (error != ESP_OK) {
    Serial.printf("[SPK] Pin setup failed: %d\n", (int)error);
    i2s_driver_uninstall(SPK_PORT);
    return false;
  }

  i2s_zero_dma_buffer(SPK_PORT);
  Serial.println("[SPK] Ready: BCLK=15, WS=16, DATA=17.");
  return true;
}

// Dedicated task: network callbacks only enqueue audio; this task writes I2S.
// This avoids long blocking speaker writes inside the WebSocket callback.
void playbackTask(void* parameter) {
  AudioBlock block;
  for (;;) {
    if (xQueueReceive(playbackQueue, &block, portMAX_DELAY) == pdTRUE) {
      playbackBusy = true;
      size_t written = 0;
      const size_t bytesToWrite = (size_t)block.samples * 2 * sizeof(int16_t);
      const esp_err_t error = i2s_write(
        SPK_PORT, block.stereo, bytesToWrite, &written, portMAX_DELAY
      );
      if (error != ESP_OK || written != bytesToWrite) {
        playbackError = true;
      }
      if (pendingAudioBlocks > 0) pendingAudioBlocks--;
      playbackBusy = false;
    }
  }
}

// -------------------- DASHBOARD CONTROL WEBSOCKET --------------------
void onControlWsEvent(WStype_t type, uint8_t* payload, size_t length) {
  if (type == WStype_CONNECTED) {
    controlWsConnected = true;
    Serial.println("[CONTROL] Dashboard control connected.");
    controlWs.sendTXT("{\"event\":\"status\",\"state\":\"idle\"}");
  } else if (type == WStype_DISCONNECTED) {
    controlWsConnected = false;
    Serial.println("[CONTROL] Dashboard control disconnected.");
  } else if (type == WStype_TEXT && payload != nullptr) {
    StaticJsonDocument<256> doc;
    DeserializationError error = deserializeJson(doc, payload, length);
    if (error) return;
    const char* command = doc["command"] | "";
    if (strcmp(command, "listen_start") == 0) {
      const char* selectedLanguage = doc["language"] | "auto";
      if (strcmp(selectedLanguage, "ta") == 0) languageHint = "ta";
      else if (strcmp(selectedLanguage, "en") == 0) languageHint = "en";
      else languageHint = "auto";
      remoteStopRequested = false;
      remoteListenRequested = true;
      Serial.printf("[CONTROL] Start requested; language=%s\n", languageHint.c_str());
    } else if (strcmp(command, "listen_stop") == 0) {
      remoteStopRequested = true;
      Serial.println("[CONTROL] Stop requested from dashboard.");
    }
  }
}

// -------------------- WEBSOCKET EVENTS --------------------
void onWsEvent(WStype_t type, uint8_t* payload, size_t length) {
  if (type == WStype_CONNECTED) {
    wsConnected = true;
    Serial.println("[WS] Connected to RoboBuddy laptop bridge.");
  } else if (type == WStype_DISCONNECTED) {
    wsConnected = false;
    if (!serverDone) {
      requestFailed = true;
      requestError = "WebSocket disconnected before the response completed.";
    }
  } else if (type == WStype_TEXT) {
    StaticJsonDocument<6144> response;
    DeserializationError error = deserializeJson(response, payload, length);
    if (error) {
      requestFailed = true;
      requestError = "Could not parse server JSON.";
      return;
    }

    const char* eventType = response["type"] | "";
    if (strcmp(eventType, "processing") == 0) {
      Serial.println("[AI] Speech received. Recognizing and preparing answer...");
    } else if (strcmp(eventType, "answer") == 0) {
      detectedTranscript = response["transcript"] | "";
      Serial.println();
      Serial.printf("[TRANSCRIPT] %s\n", detectedTranscript.c_str());
      Serial.printf("[ANSWER] %s\n", String((const char*)(response["answer"] | "")).c_str());
      Serial.printf("[AI] Detected language=%s | elapsed=%lu ms\n",
                    (const char*)(response["language"] | "unknown"),
                    (unsigned long)(response["elapsed_ms"] | 0));
      Serial.printf("[TIMING] STT=%lu ms | AI=%lu ms | TTS=%lu ms\n",
                    (unsigned long)(response["stt_ms"] | 0),
                    (unsigned long)(response["ai_ms"] | 0),
                    (unsigned long)(response["tts_ms"] | 0));
    } else if (strcmp(eventType, "done") == 0) {
      serverDone = true;
      Serial.println("[SERVER] Audio stream received. Waiting for speaker queue...");
    } else if (strcmp(eventType, "error") == 0) {
      requestFailed = true;
      requestError = response["message"] | "Server returned an error.";
      Serial.printf("[SERVER ERROR] %s\n", requestError.c_str());
    }
  } else if (type == WStype_BIN) {
    Serial.printf("[WS RX] Received %u bytes of speaker PCM from laptop.\n",
                  (unsigned int)length);
    if ((length % 2) != 0) {
      requestFailed = true;
      requestError = "Server sent an incomplete 16-bit PCM sample.";
      return;
    }

    const size_t totalSamples = length / sizeof(int16_t);
    size_t offset = 0;

    while (offset < totalSamples && !requestFailed) {
      const size_t count = min(PLAYBACK_BLOCK_SAMPLES, totalSamples - offset);
      AudioBlock block;
      block.samples = (uint16_t)count;

      for (size_t i = 0; i < count; ++i) {
        int16_t inputSample = 0;
        memcpy(&inputSample, payload + (offset + i) * sizeof(int16_t), sizeof(int16_t));

        // Mild software gain with hard clipping protection. Hardware amplifier
        // gain and speaker rating still determine the real maximum loudness.
        const int32_t boosted = (int32_t)((float)inputSample * SPEAKER_SOFTWARE_GAIN);
        const int16_t safeSample = (int16_t)constrain(boosted, -32768, 32767);
        block.stereo[2 * i] = safeSample;
        block.stereo[2 * i + 1] = safeSample;
      }

      // Apply back-pressure if audio arrives faster than the speaker can play it.
      // Count before enqueue so the playback task cannot finish the block
      // before the main task knows that audio is pending.
      pendingAudioBlocks++;
      if (xQueueSend(playbackQueue, &block, pdMS_TO_TICKS(1500)) != pdTRUE) {
        if (pendingAudioBlocks > 0) pendingAudioBlocks--;
        requestFailed = true;
        requestError = "Speaker playback queue remained full.";
        return;
      }
      offset += count;
    }
  }
}

// -------------------- SPEAKER TEST --------------------
void speakerTest() {
  if (!speakerReady) {
    Serial.println("[SPK TEST] Speaker I2S is not ready.");
    return;
  }

  while (uxQueueMessagesWaiting(playbackQueue) > 0 || playbackBusy) {
    delay(10);
  }

  Serial.println("[SPK TEST] Playing a 440 Hz tone for one second.");
  int16_t samples[512 * 2];
  int produced = 0;

  while (produced < (int)SAMPLE_RATE) {
    const int count = min(512, (int)SAMPLE_RATE - produced);
    for (int i = 0; i < count; ++i) {
      const float phase = 2.0f * PI * 440.0f * (float)(produced + i) / (float)SAMPLE_RATE;
      const int16_t value = (int16_t)(4500.0f * sinf(phase));
      samples[2 * i] = value;
      samples[2 * i + 1] = value;
    }

    size_t written = 0;
    const esp_err_t error = i2s_write(
      SPK_PORT, samples, (size_t)count * 2 * sizeof(int16_t),
      &written, portMAX_DELAY
    );
    if (error != ESP_OK) {
      Serial.printf("[SPK TEST] I2S write error: %d\n", (int)error);
      return;
    }
    produced += count;
  }

  i2s_zero_dma_buffer(SPK_PORT);
  Serial.println("[SPK TEST] Tone sent. If quiet/distorted, inspect power, speaker rating and GAIN pin.");
}

// -------------------- LIVE QUESTION SESSION --------------------
bool askLive(char channel) {
  if (!micReady || !speakerReady || playbackQueue == nullptr) return false;
  if (WiFi.status() != WL_CONNECTED) return false;

  while (pendingAudioBlocks > 0 || uxQueueMessagesWaiting(playbackQueue) > 0 || playbackBusy) delay(5);
  xQueueReset(playbackQueue);
  i2s_zero_dma_buffer(SPK_PORT);

  wsConnected = false;
  serverDone = false;
  requestFailed = false;
  playbackError = false;
  pendingAudioBlocks = 0;
  requestError = "";
  detectedTranscript = "";

  String path = String("/api/live?language=") + languageHint;
  if (DEVICE_TOKEN[0] != '\0') {
    path += String("&token=") + DEVICE_TOKEN;
  }

  Serial.printf("\n[WS] Connecting to %s:%u%s\n",
                SERVER_HOST, SERVER_PORT, path.c_str());
  ws.begin(SERVER_HOST, SERVER_PORT, path);

  const uint32_t connectStarted = millis();
  while (!wsConnected && !requestFailed && millis() - connectStarted < 10000) {
    ws.loop();
    controlWs.loop();
    delay(2);
  }

  if (!wsConnected) {
    Serial.println("[WS] Connection failed. Check laptop IP, bridge port 8000 and firewall.");
    ws.disconnect();
    return false;
  }

  Serial.printf("[MIC] Speak now. Language hint: %s\n", languageHint.c_str());
  if (channel == 'b') Serial.println("[MIC] Dual-mic diversity active: CH0 and CH1 are sampled simultaneously.");
  Serial.println("[MIC] Manual push-to-talk active. Recording ends only when you press dashboard Stop (20-second safety limit).");
  if (controlWsConnected) controlWs.sendTXT("{\"event\":\"status\",\"state\":\"listening\"}");
  i2s_zero_dma_buffer(MIC_PORT);

  const uint32_t captureStarted = millis();
  uint32_t lastVoiceAt = captureStarted;
  uint32_t lastRmsLog = captureStarted;
  bool speechDetected = false;
  uint32_t blocks = 0;

  memset(micPrevInput, 0, sizeof(micPrevInput));
  memset(micPrevOutput, 0, sizeof(micPrevOutput));

  while (millis() - captureStarted < MAX_CAPTURE_MS && !requestFailed) {
    controlWs.loop();
    if (remoteStopRequested) {
      Serial.println("[MIC] Dashboard Stop received; finalizing captured speech.");
      break;
    }
    size_t bytesRead = 0;
    const esp_err_t readError = i2s_read(
      MIC_PORT, rawMic, sizeof(rawMic), &bytesRead, pdMS_TO_TICKS(300)
    );

    if (readError != ESP_OK || bytesRead < 8) {
      requestFailed = true;
      requestError = "Microphone I2S read failed or timed out.";
      break;
    }

    size_t frames = bytesRead / (2 * sizeof(int32_t));
    if (frames > FRAMES_PER_READ) frames = FRAMES_PER_READ;
    if (frames == 0) continue;

    uint64_t leftEnergy = 0;
    uint64_t rightEnergy = 0;

    // Convert each INMP441 32-bit I2S slot to signed 16-bit audio and apply a
    // lightweight DC blocker. Keep the two channels separate until selection.
    for (size_t i = 0; i < frames; ++i) {
      const int32_t input[2] = {
        rawMic[2 * i] >> 16,
        rawMic[2 * i + 1] >> 16
      };

      int16_t filtered[2];

      for (int ch = 0; ch < 2; ++ch) {
        // y[n] = x[n] - x[n-1] + 0.995*y[n-1]
        const int32_t y =
          input[ch] - micPrevInput[ch] +
          ((micPrevOutput[ch] * 32604L) >> 15);

        micPrevInput[ch] = input[ch];
        micPrevOutput[ch] = constrain(y, -32768, 32767);
        filtered[ch] = (int16_t)micPrevOutput[ch];
      }

      conditionedMic[2 * i] = filtered[0];
      conditionedMic[2 * i + 1] = filtered[1];

      leftEnergy += (uint64_t)((int64_t)filtered[0] * filtered[0]);
      rightEnergy += (uint64_t)((int64_t)filtered[1] * filtered[1]);
    }

    const uint32_t leftRms =
      (uint32_t)sqrt((double)leftEnergy / (double)frames);

    const uint32_t rightRms =
      (uint32_t)sqrt((double)rightEnergy / (double)frames);

    // Preserve both independent microphones. Do not sum them: different
    // acoustic phase/placement can cause destructive cancellation. The laptop
    // runs Whisper on CH0 and CH1 separately and selects the clearer transcript.
    uint64_t outputEnergy0 = 0;
    uint64_t outputEnergy1 = 0;
    for (size_t i = 0; i < frames; ++i) {
      const int32_t a = (int32_t)((float)conditionedMic[2 * i] * MIC_SOFTWARE_GAIN);
      const int32_t b = (int32_t)((float)conditionedMic[2 * i + 1] * MIC_SOFTWARE_GAIN);
      const int16_t sample0 = (int16_t)constrain(a, -32768, 32767);
      const int16_t sample1 = (int16_t)constrain(b, -32768, 32767);
      conditionedMic[2 * i] = sample0;
      conditionedMic[2 * i + 1] = sample1;
      outputEnergy0 += (uint64_t)((int32_t)sample0 * sample0);
      outputEnergy1 += (uint64_t)((int32_t)sample1 * sample1);
    }
    const uint32_t outputRms0 = (uint32_t)sqrt((double)outputEnergy0 / (double)frames);
    const uint32_t outputRms1 = (uint32_t)sqrt((double)outputEnergy1 / (double)frames);
    if (outputRms0 >= MIC_RMS_THRESHOLD || outputRms1 >= MIC_RMS_THRESHOLD) {
      speechDetected = true;
      lastVoiceAt = millis();
    }

    if (millis() - lastRmsLog >= 500) {
      lastRmsLog = millis();
      Serial.printf("[MIC] CH0 RMS=%lu | CH1 RMS=%lu | output CH0=%lu | output CH1=%lu\n",
                    (unsigned long)leftRms, (unsigned long)rightRms,
                    (unsigned long)outputRms0, (unsigned long)outputRms1);
    }

    if (!ws.sendBIN((uint8_t*)conditionedMic, frames * 2 * sizeof(int16_t))) {
      requestFailed = true;
      requestError = "Could not send microphone audio to laptop.";
      break;
    }

    ++blocks;
    ws.loop();

    delay(1);
  }

  const uint32_t captureDuration = millis() - captureStarted;
  Serial.printf("[MIC] Capture=%lu ms | blocks=%lu | speech=%s\n",
                (unsigned long)captureDuration, (unsigned long)blocks,
                speechDetected ? "yes" : "not detected");

  if (!speechDetected) {
    Serial.println("[MIC WARNING] No clear voice level detected. Inspect CH0/CH1 RMS and wiring.");
  }
  remoteStopRequested = false;
  if (controlWsConnected) controlWs.sendTXT("{\"event\":\"status\",\"state\":\"processing\"}");

  if (!requestFailed && !ws.sendTXT("END")) {
    requestFailed = true;
    requestError = "Could not send end-of-audio marker.";
  }

  Serial.println("[AI] Waiting for transcription, College AI answer and TTS audio...");
  const uint32_t responseStarted = millis();
  while (!serverDone && !requestFailed && millis() - responseStarted < 180000) {
    ws.loop();
    controlWs.loop();
    delay(2);
  }

  if (!serverDone && !requestFailed) {
    requestFailed = true;
    requestError = "Timed out waiting for the laptop response.";
  }

  // The server's 'done' event follows all binary frames. Wait until the
  // dedicated playback task has drained the queue before disconnecting.
  const uint32_t drainStarted = millis();
  while (!requestFailed &&
         (pendingAudioBlocks > 0 || uxQueueMessagesWaiting(playbackQueue) > 0 || playbackBusy) &&
         millis() - drainStarted < 30000) {
    ws.loop();
    controlWs.loop();
    delay(2);
  }

  if (pendingAudioBlocks > 0 || uxQueueMessagesWaiting(playbackQueue) > 0 || playbackBusy) {
    requestFailed = true;
    requestError = "Speaker playback did not finish before timeout.";
  }
  if (playbackError) {
    requestFailed = true;
    requestError = "MAX98357A I2S playback failed.";
  }

  // The playback queue is drained above. The legacy I2S API in
  // Arduino-ESP32 Core 3.3.12 has no i2s_wait_tx_done() function.
  // Allow the final DMA samples to finish without clearing the DMA buffer.
  delay(300);
  ws.disconnect();

  if (requestFailed) {
    Serial.printf("[LIVE ERROR] %s\n", requestError.c_str());
    if (controlWsConnected) controlWs.sendTXT("{\"event\":\"status\",\"state\":\"error\"}");
    return false;
  }

  if (controlWsConnected) controlWs.sendTXT("{\"event\":\"status\",\"state\":\"done\"}");
  Serial.println("[DONE] Question and speaker playback completed.");
  return true;
}
