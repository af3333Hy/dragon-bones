import asyncio
from bleak import BleakScanner, BleakClient
from pythonosc.udp_client import SimpleUDPClient

# Bluetooth configuration
DEVICE_NAME = "XIAO-BOWL-YiHan"
TX_UUID = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"

# OSC configuration
osc = SimpleUDPClient("127.0.0.1", 9000)

# Buffer for incoming Bluetooth data
buffer = ""


def bridge_data(sender, data):
    global buffer

    # Accumulate incoming data
    buffer += data.decode("utf-8")

    # Process complete messages
    while "\n" in buffer:
        line, buffer = buffer.split("\n", 1)

        try:
            parts = line.split(",")

            address = parts[0]
            values = list(map(float, parts[1:]))

            if not address.startswith("/") or not values:
                raise ValueError("Invalid message structure")

            # Send OSC message
            osc.send_message(address, values)

            print(address, values)

        except ValueError as error:
            print("Invalid data:", repr(line))
            print("Error:", error)


async def main():
    print("Searching for XIAO...")

    device = await BleakScanner.find_device_by_name(
        DEVICE_NAME
    )

    if device is None:
        print("Device not found.")
        return

    print("Device found!")

    async with BleakClient(device) as client:
        print("Connected!")

        await client.start_notify(TX_UUID, bridge_data)

        print("Receiving sensor data...")

        while client.is_connected:
            await asyncio.sleep(1)


asyncio.run(main())