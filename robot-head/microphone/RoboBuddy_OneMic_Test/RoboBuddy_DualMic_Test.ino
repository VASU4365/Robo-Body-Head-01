#include <Arduino.h>
#include "driver/i2s.h"
#include <math.h>

// Shared I2S connections
#define I2S_BCLK 4
#define I2S_WS   5
#define I2S_DIN  6

#define SAMPLE_RATE 16000
#define FRAMES_PER_READ 256
#define TEST_DURATION_MS 30000

// Stereo I2S: two 32-bit channel slots per audio frame
int32_t samples[FRAMES_PER_READ * 2];

uint32_t testStartTime = 0;
bool testFinished = false;

void stopTest() {
Serial.println();
Serial.println("================================");
Serial.println("DUAL MICROPHONE TEST FINISHED");
Serial.println("Press RESET to test again.");
Serial.println("================================");

i2s_driver_uninstall(I2S_NUM_0);
testFinished = true;
}

void setup() {
Serial.begin(115200);
delay(1500);

Serial.println();
Serial.println("================================");
Serial.println("RoboBuddy Dual Microphone Test");
Serial.println("Speak near Mic 1, then Mic 2.");
Serial.println("Test duration: 30 seconds");
Serial.println("================================");

i2s_config_t i2s_config = {
.mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX),
.sample_rate = SAMPLE_RATE,
.bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT,
.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT,
.communication_format = I2S_COMM_FORMAT_STAND_I2S,
.intr_alloc_flags = ESP_INTR_FLAG_LEVEL1,
.dma_buf_count = 4,
.dma_buf_len = FRAMES_PER_READ,
.use_apll = false,
.tx_desc_auto_clear = false,
.fixed_mclk = 0
};

i2s_pin_config_t pin_config = {
.bck_io_num = I2S_BCLK,
.ws_io_num = I2S_WS,
.data_out_num = I2S_PIN_NO_CHANGE,
.data_in_num = I2S_DIN
};

esp_err_t result = i2s_driver_install(
I2S_NUM_0,
&i2s_config,
0,
nullptr
);

if (result != ESP_OK) {
Serial.printf("I2S initialization failed: %d\n", result);
while (true) {
delay(1000);
}
}

result = i2s_set_pin(I2S_NUM_0, &pin_config);

if (result != ESP_OK) {
Serial.printf("I2S pin setup failed: %d\n", result);
i2s_driver_uninstall(I2S_NUM_0);

while (true) {
  delay(1000);
}


}

i2s_zero_dma_buffer(I2S_NUM_0);

testStartTime = millis();

Serial.println("I2S initialized successfully.");
Serial.println("Format: RMS and peak for both channels.");
}

void loop() {
if (testFinished) {
delay(1000);
return;
}

if (millis() - testStartTime >= TEST_DURATION_MS) {
stopTest();
return;
}

size_t bytesRead = 0;

esp_err_t result = i2s_read(
I2S_NUM_0,
samples,
sizeof(samples),
&bytesRead,
portMAX_DELAY
);

if (result != ESP_OK || bytesRead == 0) {
Serial.println("I2S read error.");
delay(100);
return;
}

// Stereo data is interleaved:
// samples[0], samples[2], ... = one channel
// samples[1], samples[3], ... = the other channel
int totalSamples = bytesRead / sizeof(int32_t);
int channelSamples = totalSamples / 2;

if (channelSamples == 0) {
return;
}

double sumSquares0 = 0.0;
double sumSquares1 = 0.0;
int32_t peak0 = 0;
int32_t peak1 = 0;

for (int i = 0; i < channelSamples; i++) {
int32_t value0 = samples[i * 2] >> 8;
int32_t value1 = samples[i * 2 + 1] >> 8;


int32_t magnitude0 = abs(value0);
int32_t magnitude1 = abs(value1);

if (magnitude0 > peak0) {
  peak0 = magnitude0;
}

if (magnitude1 > peak1) {
  peak1 = magnitude1;
}

sumSquares0 += (double)value0 * value0;
sumSquares1 += (double)value1 * value1;


}

double rms0 = sqrt(sumSquares0 / channelSamples);
double rms1 = sqrt(sumSquares1 / channelSamples);

Serial.printf(
"CH0 RMS: %8.0f Peak: %8ld | CH1 RMS: %8.0f Peak: %8ld\n",
rms0,
(long)peak0,
rms1,
(long)peak1
);

delay(50);
}
