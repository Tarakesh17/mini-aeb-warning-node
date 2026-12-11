# Wiring — 5 V sensor, 3.3 V GPIO

The HC-SR04 Echo pin swings to VCC (5 V). GPIO24 is rated 3.6 V absolute
maximum, so Echo never reaches the header directly: a two-resistor divider
brings it down to 3.44 V.

## Pin map

| HC-SR04 | Goes to | Pi header pin | Notes |
|---|---|---|---|
| VCC | 5 V | 2 or 4 | 5 V rail |
| Trig | GPIO23 | 16 | 3.3 V logic, direct |
| GND | GND | 6 | |
| Echo | 1 kΩ → node → GPIO24 | 18 | 2.2 kΩ from node to GND |

```
HC-SR04 Echo ──[ 1 kΩ ]──┬── GPIO24 (pin 18)
                         │
                     [ 2.2 kΩ ]
                         │
                        GND (pin 9 / 14)
```

## Why 3.44 V is safe

A divider is a ratio, not a regulator:

```
V_out = 5 × 2.2 / (1k + 2.2k) = 3.44 V
```

- 3.44 V is below the 3.6 V absolute maximum, with 0.16 V margin.
- 3.44 V is well above the 2.0 V logic-HIGH threshold, with 1.44 V margin.
- The pair draws ≈ 1.6 mA from Echo, far below the transducer driver's rating.

**Order matters.** 1 kΩ on the Echo side, 2.2 kΩ to ground. Swapped, the node
sits at 1.56 V — below the logic threshold, so every reading comes back as
`400.0 cm`. With power off, a meter from the node to GND must read 2.2 kΩ.

**Never** connect a 5 V Echo straight to GPIO24. The damage is cumulative.
An LED or diode is not a substitute dropper: its drop is undefined at
microamp input currents.

## Breadboard build (power off)

1. Sensor across the centre channel — 4 pins in 4 separate rows.
2. 1 kΩ: Echo row → free row B.
3. 2.2 kΩ: row B → ground rail.
4. Jumper: row B → GPIO24 (pin 18).
5. 5 V rail → VCC, GND rail → pin 6, Trig → GPIO23.

Aim the two silver cylinders square at a flat rigid board. The cone is about
15°, so a small aim error at 2 m misses completely.

## Power check before running code

| Point | Expected |
|---|---|
| Divider node (row B) to GND | 3.2 – 3.5 V |
| Node to GND, power off, resistance | 2.2 kΩ |
| Echo row to node | 1 kΩ |

## Plan B — no divider

Power the module from 3.3 V (pin 1) and wire Echo straight to GPIO24. Echo
then never exceeds 3.3 V. Range drops to roughly 1–2 m — still past the 100 cm
warning zone. Same code, no edits.

See `hardware/` for the pinout, schematic and breadboard drawings.
