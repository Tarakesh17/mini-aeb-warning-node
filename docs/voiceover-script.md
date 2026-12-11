# Demo video — script and timings

Voice: `en-IN-NeerjaNeural` via edge-tts (neural, free). Rate +0%.
Built by `tools/build_video.py`; `media/demo.srt` and the burned-in captions
come from the same edge-tts sentence timings, offset by the section start.

| # | Section | In | Length | Voiceover |
|---|---|---|---|---|
| 01 | title | 0.0s | 7.9s | This is a mini AEB node: a Raspberry Pi, an ultrasonic sensor, and a camera. |
| 02 | why | 7.9s | 13.2s | It measures distance, estimates closing speed, and decides ten times a second whether a vehicle must brake. AEB ends in a brake command: this is the perception half. |
| 03 | chain | 21.1s | 19.5s | One sensor, one divider, one loop. The HC-SR04 fires a burst and times the echo. A ten sample window turns that into closing speed; distance over speed gives time to collision. Then three zones decide. |
| 04 | wiring | 40.5s | 25.8s | The echo pin swings to five volts; GPIO24 is rated to three point six. A one k and two point two k divider brings it to three point four four. Order matters: one k on the echo side, two point two k to ground. Swapped, the node sits at one point five six volts and every reading becomes four hundred centimetres. |
| 05 | demo | 66.3s | 6.7s | The loop runs live on the Pi, ten times a second, and logs every decision. |
| 06 | values | 73.1s | 13.0s | Distance, speed, TTC and zone, ten times a second. Distance alone is a bad trigger: harmless at walking pace, lethal at three metres per second. |
| 07 | safe | 86.0s | 9.0s | Outside a metre, with more than two seconds to collision, it is safe. Just logging. |
| 08 | caution | 95.0s | 7.5s | Cross a hundred centimetres, or drop under two seconds of TTC, and it warns: caution. |
| 09 | brake | 102.5s | 11.4s | Under forty centimetres, or TTC under one second, it commands brake. In this run, that landed at twenty two point six centimetres. |
| 10 | photo | 113.9s | 12.6s | The camera captures a frame, and the CSV closes the row: timestamp, distance, speed, TTC, zone. Sensor and camera on one timeline. |
| 11 | data | 126.5s | 15.5s | Every threshold inherits ranging error, so calibration comes first: ruler against reading at ten, twenty, thirty, fifty and a hundred centimetres. Loop period sets detection latency. |
| 12 | outro | 142.0s | 11.3s | What is missing is one CAN frame: the command that turns a warning into an actuator. Code, wiring and the divider maths are in the repository. |
