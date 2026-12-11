# Mini AEB Warning Node

**The perception half of autonomous emergency braking, built from a Raspberry Pi,
one HC-SR04 and a camera.**

It measures distance, estimates closing speed, computes time-to-collision every
100 ms, and decides **SAFE · CAUTION · BRAKE** — then captures the frame and logs
the row that proves the decision happened.

<p align="center">
  <a href="media/demo.mp4">
    <img src="media/poster.png" alt="Mini AEB node: Raspberry Pi with HC-SR04 and camera, stopping at 22.6 cm">
  </a>
</p>

<p align="center">
  <a href="media/demo.mp4"><b>▶ Watch the 2:33 demo</b></a> ·
  <a href="media/demo.srt">Subtitles</a> ·
  <a href="docs/wiring.md">Wiring</a> ·
  <a href="docs/calibration.md">Calibration</a> ·
  <a href="code/aeb_monitor.py">Code</a>
</p>

---

## The idea

AEB is the highest-volume ADAS function that ends in a brake command. Production
cars fuse radar and camera; the ultrasonic ring covers the low-speed, short-range
cases — parking, city creep.

This project is only the part *before* the brake pedal moves: **detect, estimate,
decide, record**. There is no actuator and no CAN bus here. That is the point —
it isolates the perception problem, and makes every stage testable on a desk.

The decision rule is deliberately physical, not distance-only:

```
TTC = distance ÷ closing speed
BRAKE   if distance ≤ 40 cm  or TTC < 1.0 s
CAUTION if distance ≤ 100 cm or TTC < 2.0 s
SAFE    otherwise
```

A wall 3 m away is harmless at walking pace and lethal at 3 m/s. Distance alone
cannot tell those apart. Closing speed can.

## Concepts demonstrated

- **AEB basics.** The production pipeline is perceive → decide → act. This node
  implements the first two stages and deliberately stops before the actuator:
  no CAN frame, no brake pressure, no vehicle.
- **Time-to-collision.** `TTC = distance ÷ closing speed` turns two noisy
  measurements into one risk number. The same 3 m gap is harmless at walking
  pace and critical at 3 m/s.
- **Sensor fusion (intro).** Production AEB often fuses radar and camera. This
  build is single-sensor for ranging, with the camera capturing evidence at the
  brake moment; true multi-sensor fusion is the next step.
- **Ultrasonic time-of-flight ranging.** The HC-SR04 times a 40 kHz burst; the
  15° cone, soft targets and the no-echo case set the limits.
- **Short-window estimation.** A 10-sample (~1 s) window steadies noisy range
  samples into a usable closing speed; the cost is up to ~1 s of lag.
- **Threshold logic.** SAFE / CAUTION / BRAKE, with BRAKE taking precedence on
  either a short distance or a short TTC.
- **Signal conditioning.** A 1 kΩ / 2.2 kΩ divider brings the sensor's 5 V echo
  to 3.44 V — above the 2.0 V logic-high threshold and below the 3.6 V
  absolute maximum.
- **Calibration and evidence.** Ruler-vs-reading checks, a CSV decision log, and
  a camera frame captured at the brake moment — the record an incident review
  would ask for.

## Results

| Evidence | Value | Source |
|---|---|---|
| Brake decision in the demo run | **22.6 cm** | demo footage, terminal overlay |
| Divider node voltage | **3.44 V** | `5 × 2.2 / (1 + 2.2)`; measured 3.2–3.5 V expected |
| GPIO24 absolute maximum | 3.6 V | BCM2711 datasheet; 0.16 V margin |
| Logic HIGH threshold | 2.0 V | 1.44 V margin at the node |
| Divider current from Echo | ≈ 1.6 mA | `5 V / 3.2 kΩ` |
| Loop period | **0.1 s** + read time | `time.sleep(0.1)` in `aeb_monitor.py` |
| Simulation: BRAKE entry | 48.0 cm at TTC 0.80 s | `python3 code/sim_aeb.py` |
| Unit tests | 8 passed | `pytest` |

The swapped-resistor failure is reproduced by design, not by accident: 1 kΩ to
ground puts the node at **1.56 V**, below the logic threshold, and every reading
comes back as `400.0 cm`.

## Quickstart

### On a laptop, no hardware

```bash
pip install -r requirements-dev.txt   # pytest, ruff, Pillow, numpy, matplotlib
python3 code/sim_aeb.py     # synthetic approach: SAFE -> CAUTION -> BRAKE
pytest                      # 8 boundary tests on the zone logic
```

### On the Raspberry Pi

Wire per [`docs/wiring.md`](docs/wiring.md) — **power off** — then verify the
divider node reads 3.2–3.5 V before connecting GPIO24.

```bash
sudo apt install -y python3-gpiozero    # rpicam-still ships with Raspberry Pi OS
python3 code/distance_test.py    # raw readings only
python3 code/aeb_monitor.py      # full loop: CSV + brake JPEG
```

Output per sample. The lines below are the real `sim_aeb.py` run (fixed 0.6 m/s
approach); on hardware `v` is the smoothed estimate from the 10-sample window.

```
 108.0 cm  v=0.60  ttc=1.80  CAUTION
  60.0 cm  v=0.60  ttc=1.00  CAUTION
  48.0 cm  v=0.60  ttc=0.80  BRAKE
```

## How it works

```
HC-SR04 ── Echo 5 V ──[1 kΩ]──┬── GPIO24
                              │
                          [2.2 kΩ]
                              │
                             GND
```

1. **Measure.** `gpiozero.DistanceSensor` times the echo; ~10 samples/s.
2. **Protect.** The 1k/2.2k divider scales 5 V to 3.44 V. Order matters.
3. **Smooth.** A 10-sample deque (~1 s) gives closing speed from the oldest
   sample, which suppresses single-sample ultrasonic noise.
4. **Decide.** `zone()` returns BRAKE on either critical distance *or* critical
   TTC. BRAKE wins over CAUTION.
5. **Capture.** On the first BRAKE sample, `rpicam-still` writes a JPEG, at most
   once per 3 s. The CSV row closes at the same timestamp.

The monitor imports `gpiozero` inside `main()` so steps 3–4 are importable and
unit-tested without a Pi.

## Repository map

```
code/
  aeb_monitor.py       live loop: read -> smooth -> TTC -> zone -> JPEG + CSV
  distance_test.py     raw sensor sanity check
  sim_aeb.py           no-hardware synthetic approach through the same rules
docs/
  wiring.md            pin map, divider maths, breadboard steps, power checks
  calibration.md       ruler-vs-reading table and error budget
  voiceover-script.md  demo narration and section timings
  lab-sheet.pdf        original assignment brief
hardware/
  pinout-raspberry-pi-40pin.png
  wiring-hc-sr04-divider.png
  breadboard-layout.png
media/
  demo.mp4             2:33 narrated build + demo (1080p, captions burned in)
  demo.srt             subtitle file, from the same edge-tts timings
  ttc-plot.png         TTC crossing 1 s at 60 cm in the simulation
  architecture.png     measure -> protect -> smooth -> decide -> capture
tests/
  test_zone_logic.py   boundary cases, inclusive/exclusive edges
tools/
  build_graphics.py    regenerates every diagram and the poster
  build_video.py       rebuilds the narrated video from the raw clip
```

## Design notes

- **Why GPIO24 and not a level shifter?** A resistor pair is cheaper, and the
  node sits between the 2.0 V and 3.6 V limits with margin at both ends. A
  shifter would add a part and a failure mode for a single 40 kHz signal.
- **Why a 10-sample window?** It spans ~1 s at 10 Hz. Shorter windows make
  closing speed jumpy; longer ones delay the brake decision.
- **Why still capture a JPEG?** A distance number is not evidence. A frame with
  a timestamp is what an incident review actually uses.
- **What is deliberately missing?** The actuator. One CAN frame would turn this
  warning node into a braking node — that is the next module.

## Limitations

- The HC-SR04 is a 15° cone; soft or angled targets return weak echoes.
- Readings are quantised by the driver and drift with temperature and supply.
  Calibrate before trusting the thresholds (see `docs/calibration.md`).
- No multi-sensor fusion (the camera is evidence only), no tracking, no
  ego-motion compensation. Single target, static frame.

## Licence

MIT — see [`LICENSE`](LICENSE).
