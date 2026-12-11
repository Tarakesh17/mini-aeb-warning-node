# aeb_monitor.py - mini AEB: distance -> closing speed -> TTC -> zones
# VCC -> 5V; Echo -> 1k -> GPIO24 (pin 18), 2.2k from that node to GND (3.44V)
# Trig -> GPIO23 (pin 16), GND -> pin 6. Divider protects the GPIO input.
#
# Run on the Pi:  python3 aeb_monitor.py
# Writes aeb_log.csv and, on a BRAKE event, aeb_brake_<epoch>.jpg.
#
# gpiozero is imported inside main() so the decision logic in this file can be
# imported and unit-tested on a laptop with no GPIO hardware attached.

import csv
import subprocess
import time
from collections import deque

TRIG, ECHO = 23, 24

SAFE_CM = 100.0         # closer than this -> CAUTION
CAUTION_CM = 40.0       # closer than this -> BRAKE
TTC_BRAKE = 1.0         # brake if time-to-collision under 1 s
TTC_CAUTION = 2.0
LOG = "aeb_log.csv"

# Pin and threshold constants are the tuning surface; everything below is pure
# logic plus one hardware read per loop.


def photo(tag):
    """Capture a frame with whichever camera tool this OS ships."""
    name = "aeb_%s_%d.jpg" % (tag, time.time())
    for cmd in ("rpicam-still", "libcamera-still", "raspistill"):
        found = subprocess.run(["which", cmd], stdout=subprocess.DEVNULL)
        if found.returncode == 0:
            subprocess.run([cmd, "-o", name, "-n", "-t", "800"])
            print("  photo:", name)
            return name
    return None


def zone(cm, ttc):
    """Map one sample to SAFE / CAUTION / BRAKE.

    BRAKE wins if either the distance or the time-to-collision is critical.
    That `or` is the whole idea of AEB: a wall 3 m away is harmless at walking
    pace and lethal at 3 m/s.
    """
    if cm <= CAUTION_CM or (ttc is not None and ttc < TTC_BRAKE):
        return "BRAKE"
    if cm <= SAFE_CM or (ttc is not None and ttc < TTC_CAUTION):
        return "CAUTION"
    return "SAFE"


def closing_speed(hist, now, cm):
    """Approach speed in m/s from the oldest sample in the window. Positive = closing."""
    if len(hist) < 2:
        return None
    t0, d0 = hist[0]
    dt = now - t0
    if dt <= 0.05:
        return None
    return (d0 - cm) / 100.0 / dt


def time_to_collision(cm, closing):
    """Seconds to contact at the current closing speed, or None if receding."""
    if closing is None or closing <= 0.05:
        return None
    return (cm / 100.0) / closing


def main():
    from gpiozero import DistanceSensor

    sensor = DistanceSensor(echo=ECHO, trigger=TRIG, max_distance=4.0)
    hist = deque(maxlen=10)          # last ~10 samples = ~1 s
    print("Mini AEB - move a board toward the sensor. Ctrl+C stops.")
    f = open(LOG, "w", newline="")
    w = csv.writer(f)
    w.writerow(["t", "cm", "closing_mps", "ttc_s", "zone"])
    last_photo = 0.0
    try:
        while True:
            now = time.time()
            cm = sensor.distance * 100.0
            hist.append((now, cm))
            closing = closing_speed(hist, now, cm)
            ttc = time_to_collision(cm, closing)
            z = zone(cm, ttc)
            w.writerow([round(now, 3), round(cm, 1), closing, ttc, z])
            print("%6.1f cm  v=%s  ttc=%s  %s" % (
                cm, "-" if closing is None else "%.2f" % closing,
                "-" if ttc is None else "%.2f" % ttc, z))
            if z == "BRAKE" and now - last_photo > 3.0:
                photo("brake")
                last_photo = now
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        f.close()
        sensor.close()
        print("Log:", LOG)


if __name__ == "__main__":
    main()
