#include <WiFi.h>
#include <SPI.h>
#include <TFT_eSPI.h>

TFT_eSPI tft = TFT_eSPI();

// Replace these with your actual Wi-Fi credentials
const char* ssid = "YOUR_WIFI_NAME";
const char* password = "YOUR_WIFI_PASSWORD";

// Display dimensions detected after initialization
int screenWidth;
int screenHeight;

// Eye settings
int eyeWidth = 90;
int eyeHeight = 130;
int eyeRadius = 25;

int leftEyeX;
int rightEyeX;
int eyeY;

int lookOffset = 0;

bool isBlinking = false;
bool previousBlinkState = false;

unsigned long lastBlinkTime = 0;
unsigned long nextBlinkInterval = 4000;
unsigned long lastActionTime = 0;
unsigned long lastFrameTime = 0;

void drawEyes(int offsetX, bool blinking);
void connectWiFi();

void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println("RoboBuddy starting...");

  // Initialize the TFT
  Serial.println("Initializing TFT...");
  tft.init();

  tft.setRotation(1);

  screenWidth = tft.width();
  screenHeight = tft.height();

  Serial.printf(
    "TFT initialized. Width=%d, Height=%d\n",
    screenWidth,
    screenHeight
  );

  // Calculate eye positions based on screen dimensions
  leftEyeX = screenWidth / 4;
  rightEyeX = (screenWidth * 3) / 4;
  eyeY = screenHeight / 2;

  // Test the screen colors
  Serial.println("Testing TFT colors...");

  tft.fillScreen(TFT_RED);
  delay(500);

  tft.fillScreen(TFT_GREEN);
  delay(500);

  tft.fillScreen(TFT_BLUE);
  delay(500);

  tft.fillScreen(TFT_BLACK);
  delay(500);

  // Display startup message
  tft.setTextColor(TFT_CYAN, TFT_BLACK);
  tft.setTextDatum(MC_DATUM);
  tft.drawString(
    "ROBO-BUDDY BOOTING...",
    screenWidth / 2,
    screenHeight / 2,
    2
  );

  delay(1500);
  tft.fillScreen(TFT_BLACK);

  // Seed the random number generator
  randomSeed(micros());

  // Connect to Wi-Fi without preventing offline operation
  connectWiFi();

  // Draw the initial face
  drawEyes(0, false);

  lastBlinkTime = millis();
  lastActionTime = millis();
  lastFrameTime = millis();

  Serial.println("RoboBuddy initialization complete.");
}

void loop() {
  unsigned long currentMillis = millis();

  // Change the gaze every 3.5 seconds
  if (currentMillis - lastActionTime >= 3500) {
    lookOffset = random(-15, 16);
    lastActionTime = currentMillis;

    drawEyes(lookOffset, false);
  }

  // Start blinking at random intervals
  if (!isBlinking &&
      currentMillis - lastBlinkTime >= nextBlinkInterval) {

    isBlinking = true;
    previousBlinkState = true;

    drawEyes(lookOffset, true);

    lastBlinkTime = currentMillis;
    nextBlinkInterval = random(3000, 7000);
  }

  // Keep the eyes closed briefly, then reopen
  if (isBlinking &&
      currentMillis - lastBlinkTime >= 120) {

    isBlinking = false;
    previousBlinkState = false;

    drawEyes(lookOffset, false);
  }

  // Avoid continuously redrawing the same frame
  delay(10);
}

void drawEyes(int offsetX, bool blinking) {
  tft.fillScreen(TFT_BLACK);

  if (blinking) {
    // Closed eyes
    tft.fillRoundRect(
      leftEyeX - eyeWidth / 2 + offsetX,
      eyeY - 5,
      eyeWidth,
      10,
      4,
      TFT_CYAN
    );

    tft.fillRoundRect(
      rightEyeX - eyeWidth / 2 + offsetX,
      eyeY - 5,
      eyeWidth,
      10,
      4,
      TFT_CYAN
    );

  } else {
    // Left eye
    tft.fillRoundRect(
      leftEyeX - eyeWidth / 2 + offsetX,
      eyeY - eyeHeight / 2,
      eyeWidth,
      eyeHeight,
      eyeRadius,
      TFT_CYAN
    );

    // Right eye
    tft.fillRoundRect(
      rightEyeX - eyeWidth / 2 + offsetX,
      eyeY - eyeHeight / 2,
      eyeWidth,
      eyeHeight,
      eyeRadius,
      TFT_CYAN
    );

    // Eye highlights
    tft.fillCircle(
      leftEyeX + offsetX + 15,
      eyeY - 20,
      10,
      TFT_BLACK
    );

    tft.fillCircle(
      rightEyeX + offsetX + 15,
      eyeY - 20,
      10,
      TFT_BLACK
    );
  }

  // Wi-Fi status indicator
  if (WiFi.status() == WL_CONNECTED) {
    tft.fillCircle(
      screenWidth - 15,
      screenHeight - 15,
      6,
      TFT_GREEN
    );
  } else {
    tft.fillCircle(
      screenWidth - 15,
      screenHeight - 15,
      6,
      TFT_RED
    );
  }
}

void connectWiFi() {
  Serial.println("Connecting to Wi-Fi...");

  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, password);

  unsigned long startTime = millis();

  while (WiFi.status() != WL_CONNECTED &&
         millis() - startTime < 10000) {

    delay(250);
    Serial.print(".");
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println();
    Serial.println("Wi-Fi connected.");
    Serial.print("ESP32 IP address: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println();
    Serial.println(
      "Wi-Fi unavailable. Continuing in offline mode."
    );
  }
}