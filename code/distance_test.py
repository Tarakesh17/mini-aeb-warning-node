# distance_test.py - HC-SR04 ranging test, one line per reading
# VCC -> 5V (pin 2/4); Echo -> 1k -> GPIO24 (pin 18), 2.2k from that node to GND
# Trig -> GPIO23 (pin 16), GND -> pin 6. Divider keeps Echo at 3.44V, safe.
#
# Run on the Pi:  python3 distance_test.py
# Every printed value is centimetres, straight from the sensor. Use this file
# to fill the calibration table in docs/calibration.md.

from time import sleep

from gpiozero import DistanceSensor

sensor = DistanceSensor(echo=24, trigger=23, max_distance=4.0)
print("Distance test: board at 10, 20, 30, 50 cm. Ctrl+C stops.")
try:
    while True:
        print("%6.1f cm" % (sensor.distance * 100.0))
        sleep(0.1)
except KeyboardInterrupt:
    print("Stopped.")
finally:
    sensor.close()
