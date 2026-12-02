// ============================================================================
// XIAO nRF52840 Sense 固件 v2:敲击 / 姿态 / 搅动
//   在老师课上那份(每 0.1 秒发一次原始数)的基础上改的。区别:
//   1) 板子自己每秒读约 500 次加速度,自己判断"被敲了一下",
//      只在敲的那一刻发一条很短的消息  /knock,力度
//      (老师那份 0.1 秒才读一次,敲击只有几毫秒,会漏掉)
//   2) 每秒 10 次发一条姿态消息  /pose,前后倾角,左右倾角,搅动快慢
//      (抬手喝药看倾角;画圈研磨看"搅动快慢")
//   蓝牙名字还是 XIAO-IMU,消息格式还是 "地址,数,数",所以电脑上的 bridge 不用换写法。
// ============================================================================
#include <Arduino.h>
#include <Adafruit_TinyUSB.h>
#include <Wire.h>
#include <LSM6DS3.h>
#include <bluefruit.h>

// ---------------- 可以调的数(改完要重新上传)----------------
const float KNOCK_THRESH_G   = 0.35f;  // 敲击门槛(单位 g)。太敏感(没敲也触发、放下东西也触发)→ 调大,比如 0.6;敲了没反应 → 调小,比如 0.2
const unsigned long KNOCK_GAP_MS = 180; // 两下敲击之间至少隔多少毫秒。一敲出好几下 → 调大,比如 300;连敲跟不上 → 调小,比如 120
const unsigned long PEAK_WINDOW_MS = 12; // 过了门槛之后再看多少毫秒,取这段里最大的那个数当"力度"
const unsigned long POSE_EVERY_MS = 100; // 姿态消息多久发一次(100 = 每秒 10 次)
const unsigned long SAMPLE_EVERY_US = 2000; // 多久读一次加速度(2000 微秒 = 每秒 500 次)
const float GRAVITY_SMOOTH   = 0.02f;  // 重力方向跟得多快(越小越稳,越大越灵)
const float STIR_SMOOTH      = 0.10f;  // "搅动快慢"跟得多快
const bool  SERIAL_POSE      = true;   // 串口里要不要也打印姿态(调试敲击嫌它刷屏就改成 false)
// ---------------------------------------------------------------

LSM6DS3 imu(I2C_MODE, 0x6A);
BLEUart bleuart;

float lpx = 0, lpy = 0, lpz = 1;        // 慢慢跟着走的加速度 = 重力方向
float stir = 0;                         // 搅动快慢(度/秒,平滑过)
unsigned long lastSampleUs = 0, lastKnockMs = 0, lastPoseMs = 0, peakUntilMs = 0;
bool inPeak = false; float peak = 0;
unsigned long knockCount = 0;

// 一次把 3 个轴读回来(比一个轴一个轴读快)
bool readVec(uint8_t reg, float scale, float &x, float &y, float &z) {
    uint8_t b[6];
    if (imu.readRegisterRegion(b, reg, 6) != IMU_SUCCESS) return false;
    x = (int16_t)(b[0] | (b[1] << 8)) * scale;
    y = (int16_t)(b[2] | (b[3] << 8)) * scale;
    z = (int16_t)(b[4] | (b[5] << 8)) * scale;
    return true;
}

// 发一条消息:串口打印 + 蓝牙发出去。消息必须不超过 20 个字符(蓝牙一次的上限)
void sendLine(const char *line, bool alsoSerial) {
    if (alsoSerial) Serial.print(line);
    if (Bluefruit.connected() && bleuart.notifyEnabled()) bleuart.print(line);
}

void setup() {
    Serial.begin(115200);

    imu.settings.accelRange = 8;          // 最大量到 8g(敲击够用,比默认 16g 更细)
    imu.settings.accelSampleRate = 833;   // 传感器自己每秒出 833 个数
    imu.settings.accelBandWidth = 400;    // 少滤一点,保住敲击的尖峰
    imu.settings.gyroRange = 2000;
    imu.settings.gyroSampleRate = 208;
    if (imu.begin() != 0) {
        Serial.println("IMU initialisation failed!");
        while (true) { delay(100); }
    }
    Wire.setClock(400000);                // 读得快一点

    Bluefruit.begin();
    Bluefruit.setName("XIAO-BOWL");   // second board (on the bowl): a different name, so the knock bridge never picks this one
    Bluefruit.Periph.setConnInterval(6, 12);   // 蓝牙尽量勤快地传(7.5–15 毫秒一次),敲击延迟小
    bleuart.begin();
    Bluefruit.Advertising.addFlags(BLE_GAP_ADV_FLAGS_LE_ONLY_GENERAL_DISC_MODE);
    Bluefruit.Advertising.addService(bleuart);
    Bluefruit.ScanResponse.addName();
    Bluefruit.Advertising.restartOnDisconnect(true);
    Bluefruit.Advertising.start(0);

    float x, y, z;                         // 开机先读一次,当作重力方向的起点
    if (readVec(LSM6DS3_ACC_GYRO_OUTX_L_XL, 0.000244f, x, y, z)) { lpx = x; lpy = y; lpz = z; }
}

void loop() {
    unsigned long nowUs = micros();
    if (nowUs - lastSampleUs < SAMPLE_EVERY_US) return;
    lastSampleUs = nowUs;
    unsigned long nowMs = millis();

    // ---- 1) 读加速度,分成"慢的(重力)"和"快的(震动)" ----
    float ax, ay, az;
    if (!readVec(LSM6DS3_ACC_GYRO_OUTX_L_XL, 0.000244f, ax, ay, az)) return;   // 8g 档:每格 0.000244 g
    lpx += GRAVITY_SMOOTH * (ax - lpx); lpy += GRAVITY_SMOOTH * (ay - lpy); lpz += GRAVITY_SMOOTH * (az - lpz);
    float hx = ax - lpx, hy = ay - lpy, hz = az - lpz;
    float shock = sqrtf(hx * hx + hy * hy + hz * hz);     // 这一刻的震动有多大(g)

    // ---- 2) 敲击:震动过门槛 → 再看 12 毫秒取最大值 → 发一条 /knock ----
    if (!inPeak && shock > KNOCK_THRESH_G && nowMs - lastKnockMs > KNOCK_GAP_MS) {
        inPeak = true; peak = shock; peakUntilMs = nowMs + PEAK_WINDOW_MS;
    } else if (inPeak) {
        if (shock > peak) peak = shock;
        if (nowMs >= peakUntilMs) {
            inPeak = false; lastKnockMs = nowMs; knockCount++;
            char line[21];
            int c = (int)lroundf((peak > 9.99f ? 9.99f : peak) * 100.0f);      // 不用 %f:这块板子的 snprintf 不一定支持小数
            snprintf(line, sizeof(line), "/knock,%d.%02d\n", c / 100, c % 100);
            sendLine(line, true);
        }
    }

    // ---- 3) 姿态:每 0.1 秒发一次  /pose,前后倾角,左右倾角,搅动快慢 ----
    if (nowMs - lastPoseMs >= POSE_EVERY_MS) {
        lastPoseMs = nowMs;
        float gx, gy, gz;
        if (readVec(LSM6DS3_ACC_GYRO_OUTX_L_G, 0.070f, gx, gy, gz)) {      // 2000 度/秒 档:每格 0.07 度/秒
            float turn = sqrtf(gx * gx + gy * gy + gz * gz);
            stir += STIR_SMOOTH * (turn - stir);
        }
        int pitch = (int)lroundf(atan2f(-lpx, sqrtf(lpy * lpy + lpz * lpz)) * 57.2958f);   // 前后倾:-90..90 度
        int roll  = (int)lroundf(atan2f(lpy, lpz) * 57.2958f);                             // 左右倾:-180..180 度
        int s = (int)lroundf(stir); if (s > 999) s = 999; if (s < 0) s = 0;
        char line[21];
        snprintf(line, sizeof(line), "/pose,%d,%d,%d\n", pitch, roll, s);                  // 最长 "/pose,-90,-180,999\n" = 19 个字符
        sendLine(line, SERIAL_POSE);
    }
}
