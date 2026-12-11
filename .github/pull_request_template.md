## What changed

<!-- One paragraph. Link the issue if there is one. -->

## Evidence

- [ ] `python -m pytest -q` passes
- [ ] `python code/sim_aeb.py` shows the expected zone transitions
- [ ] If hardware changed: divider node measured 3.2–3.5 V
- [ ] If thresholds changed: new values and the reason are in the description

## Safety

- [ ] Echo still never reaches a GPIO pin without the divider (or 3.3 V VCC)
- [ ] No `sudo apt upgrade`, `rpi-update` or boot-config edits in this change
