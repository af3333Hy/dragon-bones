# bridge for the second board (on the bowl): USB cable -> computer -> OSC (TouchDesigner)
# The board runs firmware/bowl_v1 and prints "/pose,pitch,roll,stir" ten times a second over USB.
# This script works out how far the bowl is tipped away from flat and sends:
#     /bowl  tilt_degrees            (ten times a second)
#     /drink 1                       (once, when the bowl has been tipped far enough for long enough)
# usage: python bridge_bowl.py        (Ctrl + C to stop)
import math, sys, time
import serial, serial.tools.list_ports as list_ports
from pythonosc.udp_client import SimpleUDPClient

OSC_IP, OSC_PORT = "127.0.0.1", 9000      # same port as the knock bridge
DRINK_ANGLE = 45.0      # tipped more than this many degrees = drinking
DRINK_HOLD = 0.4        # ... for at least this many seconds
BACK_ANGLE = 20.0       # the bowl must come back under this angle before the next drink counts
SEEED_VID = 0x2886

osc = SimpleUDPClient(OSC_IP, OSC_PORT)


def stamp():
    t = time.time()
    return time.strftime("%H:%M:%S", time.localtime(t)) + ".%03d" % int((t % 1) * 1000)


def find_port():
    for p in list_ports.comports():
        if p.vid == SEEED_VID:
            return p.device
    return None


def run(port):
    flat = None          # the resting direction, measured in the first second (so the board does not have to sit perfectly level)
    start = time.time(); rest = []
    over_since = None; armed = True; drinks = 0; last_print = 0
    with serial.Serial(port, 115200, timeout=1) as s:
        s.dtr = True
        print(stamp(), " Connected on", port, "- keep the bowl still for one second ...")
        while True:
            line = s.readline().decode("utf-8", errors="replace").strip()
            if not line.startswith("/pose,"):
                continue
            try:
                pitch, roll = [math.radians(float(v)) for v in line.split(",")[1:3]]
            except ValueError:
                continue
            g = (-math.sin(pitch), math.cos(pitch) * math.sin(roll), math.cos(pitch) * math.cos(roll))   # which way is "down", seen from the board
            if flat is None:
                rest.append(g)
                if time.time() - start > 1.0:
                    n = len(rest); m = [sum(v[i] for v in rest) / n for i in range(3)]
                    k = math.sqrt(sum(c * c for c in m)) or 1.0; flat = [c / k for c in m]
                    print(stamp(), " Ready. Tip the bowl to drink.")
                continue
            dot = max(-1.0, min(1.0, sum(a * b for a, b in zip(g, flat))))
            tilt = math.degrees(math.acos(dot))
            osc.send_message("/bowl", float(tilt))
            now = time.time()
            if tilt > DRINK_ANGLE:
                over_since = over_since or now
                if armed and now - over_since >= DRINK_HOLD:
                    armed = False; drinks += 1
                    osc.send_message("/drink", 1)
                    print(stamp(), " >>> DRINK  #%d  (%.0f degrees)" % (drinks, tilt))
            else:
                over_since = None
                if tilt < BACK_ANGLE:
                    armed = True
            if now - last_print > 0.5:
                last_print = now
                print(stamp(), " tilt %3.0f  %s" % (tilt, "#" * int(tilt / 3)))


if __name__ == "__main__":
    print("OSC ->", "%s:%d" % (OSC_IP, OSC_PORT))
    while True:
        port = find_port()
        if not port:
            print(stamp(), " No board on USB. Plug the bowl board in (data cable). Trying again ...")
            time.sleep(3); continue
        try:
            run(port)
        except KeyboardInterrupt:
            sys.exit(0)
        except Exception as e:
            print(stamp(), " Lost the board (%s). Trying again ..." % e)
            time.sleep(2)
