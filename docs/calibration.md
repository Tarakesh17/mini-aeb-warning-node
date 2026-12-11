# Calibration

Every threshold in `aeb_monitor.py` inherits the ranging error measured here.
Do this before trusting a brake point.

## Method

1. Run `python3 code/distance_test.py` on the Pi.
2. Hold a flat rigid board square to the sensor at each ruler distance.
3. Measure from the **front face of the silver cylinders**, not the PCB edge.
4. Let the reading settle for ~2 s and record it.
5. Repeat each distance three times; keep the worst case.

## Table (fill during the lab)

| Ruler distance | Reading 1 | Reading 2 | Reading 3 | Mean | Error (cm) |
|---|---|---|---|---|---|
| 10 cm | | | | | |
| 20 cm | | | | | |
| 30 cm | | | | | |
| 50 cm | | | | | |
| 100 cm | | | | | |

**Worst-case error:** ______ cm   **Sign:** ______ (reads high / reads low)

## What to do with the result

- Negative bias (node reads nearer than the ruler) makes the brake point fire
  early: safe, but noisy.
- Positive bias (reads farther) makes it fire late. Add the worst-case positive
  error to `CAUTION_CM` before declaring the node safe.
- A constant `400.0 cm` is not calibration error — it is no echo. Check the
  divider order and the Trig/Echo wiring first.

## Loop period

The decision latency of the node is one loop: the `time.sleep(0.1)` plus one
sensor read. Time 100 CSV rows (`aeb_log.csv`, column `t`) to get the real
figure on your hardware, then quote it in the review.
