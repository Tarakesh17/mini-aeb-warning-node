"""Zone-decision tests. No GPIO, no Raspberry Pi, no camera needed.

Run:  python3 -m pytest -q
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "code"))

from aeb_monitor import zone  # noqa: E402


def test_distance_brake_boundary():
    assert zone(40.0, None) == "BRAKE"


def test_just_outside_brake_distance_is_caution():
    assert zone(40.1, None) == "CAUTION"


def test_distance_caution_boundary():
    assert zone(100.0, None) == "CAUTION"


def test_beyond_warning_band_is_safe():
    assert zone(100.1, None) == "SAFE"


def test_ttc_beats_distance():
    # Far away but closing fast: the whole point of AEB.
    assert zone(300.0, 0.9) == "BRAKE"
    assert zone(300.0, 1.5) == "CAUTION"


def test_ttc_boundaries_are_inclusive_upper():
    assert zone(300.0, 1.0) == "CAUTION"   # not < 1.0 s
    assert zone(300.0, 2.0) == "SAFE"      # not < 2.0 s


def test_no_ttc_means_distance_only():
    assert zone(250.0, None) == "SAFE"
    assert zone(60.0, None) == "CAUTION"


def test_receding_target_never_brakes_by_ttc_alone():
    # time_to_collision() returns None when the target moves away.
    assert zone(150.0, None) == "SAFE"
