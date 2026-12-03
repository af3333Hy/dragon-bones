#include <Arduino.h>
#include <Adafruit_TinyUSB.h>
#include <Wire.h>
#include <LSM6DS3.h>
#include <bluefruit.h>

// IMU
LSM6DS3 imu(I2C_MODE, 0x6A);

// Bluetooth UART service
BLEUart bleuart;

#include <PDM.h>
short sampleBuffer[256];
volatile int samplesRead = 0;

void onPDMdata() {
    int bytesAvailable = PDM.available();
    PDM.read(sampleBuffer, bytesAvailable);
    samplesRead = bytesAvailable / 2;
}

float lastAz = 1.0;
unsigned long lastKnockTime = 0;
unsigned long lastMicTime = 0;
int micLoudest = 0;

void setup() {
    Serial.begin(115200);

    // Initialise the IMU
    if (imu.begin() != 0) {
        Serial.println("IMU initialisation failed!");
        while (true) {
            delay(100);
        }
    }

  PDM.onReceive(onPDMdata);
    PDM.begin(1, 16000);


    // Initialise Bluetooth
    Bluefruit.begin();
    Bluefruit.setName("XIAO-IMU-YiHan");

    bleuart.begin();

    // Make the board discoverable
    Bluefruit.Advertising.addFlags(
        BLE_GAP_ADV_FLAGS_LE_ONLY_GENERAL_DISC_MODE
    );

    Bluefruit.Advertising.addService(bleuart);
    Bluefruit.ScanResponse.addName();

    Bluefruit.Advertising.restartOnDisconnect(true);
    Bluefruit.Advertising.start(0);
}

// Transmit a message in small Bluetooth chunks
void sendBLE(String message) {
    message += "\n";

    for (unsigned int i = 0; i < message.length(); i += 20) {
        String chunk = message.substring(i, i + 20);

        size_t sent = bleuart.print(chunk);

        if (sent != chunk.length()) {
            Serial.println("BLE transmission failed");
        }

        delay(30);
    }
}

void loop() {
    // 1. KNOCK: how much did the board jump since the last loop?
    float az = imu.readFloatAccelZ();
    float jump = abs(az - lastAz);
    lastAz = az;

    if (jump > 0.1 && millis() - lastKnockTime > 180) {
        lastKnockTime = millis();
        String knockMessage = "/knock," + String(jump);
        Serial.println(knockMessage);
        if (Bluefruit.connected() && bleuart.notifyEnabled()) {
            sendBLE(knockMessage);
        }
    }

    // 2. MIC: remember the loudest sound
    if (samplesRead > 0) {
        for (int i = 0; i < samplesRead; i++) {
            int value = abs(sampleBuffer[i]);
            if (value > micLoudest) { micLoudest = value; }
        }
        samplesRead = 0;
    }

    // 3. Send the mic level 5 times per second
    if (millis() - lastMicTime > 200) {
        lastMicTime = millis();
        String micMessage = "/mic," + String(micLoudest);
        Serial.println(micMessage);
        if (Bluefruit.connected() && bleuart.notifyEnabled()) {
            sendBLE(micMessage);
        }
        micLoudest = 0;
    }
}
