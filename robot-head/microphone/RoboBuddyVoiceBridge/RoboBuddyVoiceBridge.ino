/*
  RoboBuddy Dual-Microphone Voice Bridge — ESP32-S3
  -------------------------------------------------
  Mic wiring for the currently tested microphone setup:
    Both VDD -> 3V3
    Both GND -> GND
    Both SCK -> GPIO4
    Both WS  -> GPIO5
    Both SD  -> GPIO6
    Mic 1 L/R -> GND
    Mic 2 L/R -> 3V3

  Serial Monitor: 115200 baud
    1 = record CH0 for 5 seconds, then send to laptop
    2 = record CH1 for 5 seconds, then send to laptop
    m = average both channels, record 5 seconds, send to laptop
    h = show help

  Audio sent to POST /api/voice as raw 16 kHz mono signed 16-bit PCM.
  This is a separate test sketch; it does not initialize the TFT yet.
*/

#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include "driver/i2s.h"
#include "esp_heap_caps.h"
#include <math.h>

// -------------------- EDIT THESE SETTINGS --------------------
const char* WIFI_SSID = "YOUR_WIFI_NAME";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// Use your laptop IPv4 address from ipconfig, NOT localhost.
// Example: http://192.168.1.100:8000/api/voice
const char* SERVER_URL = "http://YOUR_LAPTOP_IPV4:8000";

// Leave empty unless ROBOBUDDY_DEVICE_TOKEN is set on the laptop server.
// If the server token is enabled, put the exact same token here.
const char* DEVICE_TOKEN = "";
// -------------------------------------------------------------

// These are the pins that worked in the current dual-mic RMS test.
// NOTE: GPIO4 may conflict with the TFT RESET pin in your display wiring.
// Do not run this sketch together with TFT firmware until pin assignments
// are reconciled and tested.
static constexpr int I2S_BCLK = 4;
static constexpr int I2S_WS   = 5;
static constexpr int I2S_DIN  = 6;

static constexpr uint32_t SAMPLE_RATE = 16000;
static constexpr uint32_t RECORD_SECONDS = 5;
static constexpr size_t FRAMES_PER_READ = 256;
static constexpr size_t PCM_BYTES =
    SAMPLE_RATE * RECORD_SECONDS * sizeof(int16_t);

int32_t i2sSamples[FRAMES_PER_READ * 2];
int16_t* pcmBuffer = nullptr;
bool i2sReady = false;

void printHelp();
bool connectWiFi();
bool startI2S();
void recordAndSend(char mode);
bool sendAudioToLaptop(size_t bytes);

void setup() {
  Serial.begin(115200);
  delay(1200);

  Serial.println();
  Serial.println("==========================================");
  Serial.println(" RoboBuddy Dual-Mic Voice Bridge");
  Serial.println(" ESP32-S3 -> Wi-Fi -> Laptop Whisper + AI");
  Serial.println("==========================================");
  Serial.printf("PCM recording buffer: %u bytes (%u seconds)\n",
                static_cast<unsigned>(PCM_BYTES),
                static_cast<unsigned>(RECORD_SECONDS));

  // Prefer PSRAM; fall back to internal heap if PSRAM is not enabled.
  pcmBuffer = static_cast<int16_t*>(
      heap_caps_malloc(PCM_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
  if (pcmBuffer == nullptr) {
    pcmBuffer = static_cast<int16_t*>(
        heap_caps_malloc(PCM_BYTES, MALLOC_CAP_8BIT));
  }

  if (pcmBuffer == nullptr) {
    Serial.println("[ERROR] Could not allocate audio buffer.");
    Serial.println("Enable PSRAM in Tools > PSRAM, then upload again.");
    while (true) delay(1000);
  }

  Serial.printf("[MEM] Free heap: %u bytes\n",
                static_cast<unsigned>(ESP.getFreeHeap()));
  Serial.printf("[MEM] PSRAM: %u bytes\n",
                static_cast<unsigned>(ESP.getFreePsram()));

  i2sReady = startI2S();
  if (!i2sReady) {
    Serial.println("[ERROR] I2S initialization failed. Check pin wiring.");
    while (true) delay(1000);
  }

  WiFi.mode(WIFI_STA);
  connectWiFi();

  printHelp();
}

void loop() {
  if (!Serial.available()) {
    delay(10);
    return;
  }

  char command = static_cast<char>(Serial.read());
  if (command == '\r' || command == '\n' || command == ' ') return;

  if (command == 'h' || command == 'H' || command == '?') {
    printHelp();
  } else if (command == '1' || command == '2' ||
             command == 'm' || command == 'M') {
    recordAndSend(command);
  } else {
    Serial.println("[INFO] Unknown command. Type h for help.");
  }
}

void printHelp() {
  Serial.println();
  Serial.println("Commands:");
  Serial.println("  1 = capture CH0 only");
  Serial.println("  2 = capture CH1 only");
  Serial.println("  m = average CH0 and CH1");
  Serial.println("  h = show this help");
  Serial.println();
  Serial.println("Place the laptop and ESP32 on the same Wi-Fi.");
  Serial.println("Speak only after the 'RECORDING NOW' message.");
  Serial.println("==========================================");
}

bool connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return true;

  if (String(WIFI_SSID) == "YOUR_WIFI_NAME") {
    Serial.println("[WIFI] Edit WIFI_SSID and WIFI_PASSWORD in the sketch first.");
    return false;
  }

  Serial.printf("[WIFI] Connecting to %s", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  const uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 20000) {
    delay(400);
    Serial.print(".");
  }
  Serial.println();

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[WIFI] Connection failed. Check credentials and Wi-Fi.");
    return false;
  }

  Serial.println("[WIFI] Connected.");
  Serial.print("[WIFI] ESP32 IP: ");
  Serial.println(WiFi.localIP());
  Serial.print("[WIFI] Laptop API: ");
  Serial.println(SERVER_URL);
  return true;
}

bool startI2S() {
  i2s_config_t config = {
    .mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_RX),
    .sample_rate = static_cast<int>(SAMPLE_RATE),
    .bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT,
    .channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT,
    .communication_format = I2S_COMM_FORMAT_STAND_I2S,
    .intr_alloc_flags = ESP_INTR_FLAG_LEVEL1,
    .dma_buf_count = 6,
    .dma_buf_len = static_cast<int>(FRAMES_PER_READ),
    .use_apll = false,
    .tx_desc_auto_clear = false,
    .fixed_mclk = 0
  };

  i2s_pin_config_t pins = {
    .bck_io_num = I2S_BCLK,
    .ws_io_num = I2S_WS,
    .data_out_num = I2S_PIN_NO_CHANGE,
    .data_in_num = I2S_DIN
  };

  esp_err_t result = i2s_driver_install(I2S_NUM_0, &config, 0, nullptr);
  if (result != ESP_OK) {
    Serial.printf("[I2S] Driver install failed: %d\n", result);
    return false;
  }

  result = i2s_set_pin(I2S_NUM_0, &pins);
  if (result != ESP_OK) {
    Serial.printf("[I2S] Pin setup failed: %d\n", result);
    i2s_driver_uninstall(I2S_NUM_0);
    return false;
  }

  i2s_zero_dma_buffer(I2S_NUM_0);
  Serial.println("[I2S] Stereo microphone input ready.");
  return true;
}

void recordAndSend(char mode) {
  if (!i2sReady) {
    Serial.println("[ERROR] I2S is not ready.");
    return;
  }

  if (!connectWiFi()) {
    Serial.println("[ERROR] No Wi-Fi. Fix Wi-Fi settings and retry.");
    return;
  }

  const char normalizedMode = (mode == 'M') ? 'm' : mode;
  Serial.println();
  Serial.println("------------------------------------------");
  if (normalizedMode == '1') {
    Serial.println("[AUDIO] Selected channel: CH0");
  } else if (normalizedMode == '2') {
    Serial.println("[AUDIO] Selected channel: CH1");
  } else {
    Serial.println("[AUDIO] Selected channel: average of CH0 + CH1");
  }
  Serial.println("[AUDIO] Get ready. Recording starts in 1 second...");
  delay(1000);
  Serial.println("[AUDIO] RECORDING NOW — speak your full question.");

  i2s_zero_dma_buffer(I2S_NUM_0);
  size_t writtenSamples = 0;
  const size_t targetSamples = SAMPLE_RATE * RECORD_SECONDS;
  uint64_t sumSquares = 0;
  uint32_t peak = 0;

  while (writtenSamples < targetSamples) {
    size_t bytesRead = 0;
    esp_err_t result = i2s_read(
        I2S_NUM_0,
        i2sSamples,
        sizeof(i2sSamples),
        &bytesRead,
        pdMS_TO_TICKS(1000));

    if (result != ESP_OK || bytesRead < 2 * sizeof(int32_t)) {
      Serial.println("[I2S] Audio read timed out/failed.");
      return;
    }

    const size_t frames = bytesRead / (2 * sizeof(int32_t));
    for (size_t i = 0; i < frames && writtenSamples < targetSamples; ++i) {
      // INMP441-style 24-bit audio is left-aligned in 32-bit I2S slots.
      const int32_t ch0 = i2sSamples[2 * i] >> 16;
      const int32_t ch1 = i2sSamples[2 * i + 1] >> 16;
      int32_t sample = 0;

      if (normalizedMode == '1') {
        sample = ch0;
      } else if (normalizedMode == '2') {
        sample = ch1;
      } else {
        sample = (ch0 + ch1) / 2;
      }

      if (sample > 32767) sample = 32767;
      if (sample < -32768) sample = -32768;

      const int16_t pcmSample = static_cast<int16_t>(sample);
      pcmBuffer[writtenSamples++] = pcmSample;

      const int32_t magnitude = (pcmSample == -32768)
          ? 32768
          : abs(static_cast<int>(pcmSample));
      if (static_cast<uint32_t>(magnitude) > peak) peak = static_cast<uint32_t>(magnitude);
      sumSquares += static_cast<uint64_t>(
          static_cast<int32_t>(pcmSample) * static_cast<int32_t>(pcmSample));
    }
  }

  const double rms = sqrt(static_cast<double>(sumSquares) / writtenSamples);
  Serial.println("[AUDIO] Recording complete.");
  Serial.printf("[AUDIO] Samples: %u | RMS: %.1f | Peak: %d\n",
                static_cast<unsigned>(writtenSamples), rms, static_cast<int>(peak));

  const size_t bytesToSend = writtenSamples * sizeof(int16_t);
  Serial.printf("[NET] Sending %u bytes to laptop...\n",
                static_cast<unsigned>(bytesToSend));

  if (sendAudioToLaptop(bytesToSend)) {
    Serial.println("[DONE] Voice request finished.");
  } else {
    Serial.println("[ERROR] Voice request failed. Read the server/HTTP message above.");
  }

  i2s_zero_dma_buffer(I2S_NUM_0);
  Serial.println("Type 1, 2, or m to record another question.");
  Serial.println("------------------------------------------");
}

bool sendAudioToLaptop(size_t bytes) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[NET] Wi-Fi disconnected.");
    return false;
  }

  HTTPClient http;
  http.setConnectTimeout(10000);
  // Whisper's first request may download/load the model and take longer.
  http.setTimeout(180000);

  if (!http.begin(SERVER_URL)) {
    Serial.println("[NET] Could not initialize HTTP connection.");
    return false;
  }

  http.addHeader("Content-Type", "application/octet-stream");
  if (DEVICE_TOKEN[0] != '\0') {
    http.addHeader("X-RoboBuddy-Token", DEVICE_TOKEN);
  }

  int status = http.POST(
      reinterpret_cast<uint8_t*>(pcmBuffer),
      static_cast<size_t>(bytes));

  Serial.printf("[NET] HTTP status: %d\n", status);
  String response = http.getString();
  if (response.length()) {
    Serial.println("[SERVER RESPONSE]");
    Serial.println(response);
  }

  http.end();
  return status >= 200 && status < 300;
}
