# bridge v2:板子(蓝牙)→ 电脑 → OSC(TouchDesigner)
# 在老师课上那份 bridge.py 的基础上加了三样:
#   1) 找不到板子时说清楚可能的原因,并且每 3 秒自动再找;
#   2) 蓝牙断了自动重连,不用重新运行;
#   3) 每条消息前面带时间,/knock(敲击)单独醒目地打印。
# 用法:python bridge_v2.py          (Ctrl + C 结束)
#       python bridge_v2.py --quiet  (只显示敲击,不显示每秒 10 条的姿态)
import asyncio, sys, time
from bleak import BleakScanner, BleakClient
from pythonosc.udp_client import SimpleUDPClient

DEVICE_NAME = "XIAO-IMU"                                   # 板子的蓝牙名字(固件里起的)
TX_UUID = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"           # 板子往外发数据的那条通道
OSC_IP, OSC_PORT = "127.0.0.1", 9000                       # 发给本机的 TouchDesigner,端口 9000
QUIET = "--quiet" in sys.argv

osc = SimpleUDPClient(OSC_IP, OSC_PORT)
buffer = ""
count = {"knock": 0, "lines": 0}


def stamp():
    t = time.time()
    return time.strftime("%H:%M:%S", time.localtime(t)) + ".%03d" % int((t % 1) * 1000)


def bridge_data(sender, data):
    global buffer
    buffer += data.decode("utf-8", errors="replace")
    while "\n" in buffer:
        line, buffer = buffer.split("\n", 1)
        line = line.strip()
        if not line:
            continue
        try:
            parts = line.split(",")
            address = parts[0]
            values = list(map(float, parts[1:]))
            if not address.startswith("/") or not values:
                raise ValueError("Invalid message structure")
            osc.send_message(address, values)
            count["lines"] += 1
            if address == "/knock":
                count["knock"] += 1
                print("%s  >>> KNOCK #%d  strength %.2f" % (stamp(), count["knock"], values[0]))
            elif not QUIET:
                print("%s  %s %s" % (stamp(), address, values))
        except ValueError as error:
            print("%s  Invalid data: %r (%s)" % (stamp(), line, error))


async def main():
    print("OSC -> %s:%d" % (OSC_IP, OSC_PORT))
    while True:
        print("%s  Searching for %s ..." % (stamp(), DEVICE_NAME))
        try:
            device = await BleakScanner.find_device_by_name(DEVICE_NAME, timeout=8.0)
        except Exception as error:                          # 最常见:电脑蓝牙没开
            print("  Bluetooth problem: %s" % error)
            print("  -> Turn Bluetooth ON in Windows (Settings > Bluetooth), then wait.")
            await asyncio.sleep(3)
            continue
        if device is None:
            print("  Not found. Check: 1) board has power (USB or battery)  2) firmware uploaded")
            print("             3) no other program/phone is connected to it (close nRF Connect, old bridge)")
            await asyncio.sleep(3)
            continue
        print("%s  Device found, connecting ..." % stamp())
        try:
            async with BleakClient(device) as client:
                print("%s  Connected! Receiving ... (knock the board to test)" % stamp())
                await client.start_notify(TX_UUID, bridge_data)
                while client.is_connected:
                    await asyncio.sleep(0.5)
            print("%s  Disconnected. Reconnecting ..." % stamp())
        except Exception as error:
            print("%s  Connection lost: %s. Reconnecting ..." % (stamp(), error))
        await asyncio.sleep(1)


try:
    asyncio.run(main())
except KeyboardInterrupt:
    print("\nStopped. %d messages, %d knocks." % (count["lines"], count["knock"]))
