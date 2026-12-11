# sim_aeb.py - test the zone logic with NO sensor and NO wiring
# Runs on any laptop:  python3 sim_aeb.py
# Feeds a fake target closing at 0.6 m/s through the same threshold test, so a
# typo in the logic shows up before the hardware is powered.

import time

cm, v = 300.0, 60.0          # cm and cm/s (60 cm/s = 0.6 m/s)
while cm > 2:
    ttc = cm / v
    z = "BRAKE" if (cm <= 40 or ttc < 1.0) else \
        "CAUTION" if (cm <= 100 or ttc < 2.0) else "SAFE"
    print("%6.1f cm  ttc=%.2f s  %s" % (cm, ttc, z))
    time.sleep(0.2)
    cm -= v * 0.2
print("contact")
