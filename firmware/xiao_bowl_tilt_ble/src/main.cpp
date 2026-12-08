#include <Arduino.h>
#include <Adafruit_TinyUSB.h>
#include <Wire.h>
#include <LSM6DS3.h>
#include <bluefruit.h>

// IMU
LSM6DS3 imu(I2C_MODE, 0x6A);

// Bluetooth UART service
BLEUart bleuart;
bool drinking = false;

void setup() {
    Serial.begin(115200);

    // Initialise the IMU
    if (imu.begin() != 0) {
        Serial.println("IMU initialisation failed!");
        while (true) {
            delay(100);
        }
    }

    // Initialise Bluetooth
    Bluefruit.begin();
    Bluefruit.setName("XIAO-BOWL-YiHan");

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
    // Accelerometer
    float ax = imu.readFloatAccelX(); // number with decimals: 1234.09
    float ay = imu.readFloatAccelY();
    float az = imu.readFloatAccelZ();

    // Gyroscope
    float gx = imu.readFloatGyroX();
    float gy = imu.readFloatGyroY();
    float gz = imu.readFloatGyroZ();

    // Temperature
    float temp = imu.readTempC();

    // how far the bowl is tipped away from flat, in degrees
      float tilt = atan2(sqrt(ax * ax + ay * ay), az) * 57.3;

      String bowlMessage = "/bowl," + String(tilt);
      Serial.println(bowlMessage);

      if (Bluefruit.connected() && bleuart.notifyEnabled()) {
          sendBLE(bowlMessage);

          if (tilt > 45 && !drinking) {
              drinking = true;
              sendBLE("/drink,1");
          }
          if (tilt < 20) {
              drinking = false;
          }
      }

      delay(100);
}