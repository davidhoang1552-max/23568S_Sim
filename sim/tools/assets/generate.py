"""Regenerate derived simulation assets and validate field presets.

Writes the robot stand-in mass-property snapshot (build123d solids -> trimesh
inertia) to sim/.cache/assets/robot_properties.json and validates that both
field presets resolve with the expected element counts. Python-only; needs no
compiled brain.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SIM = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SIM))

from assets_build import robot_standin
from host import field_build

EXPECTED_COUNTS = {
    "fast_dev": {"cups": 3, "pins": 3, "goals": 1, "toggles": 1},
    "full_match": {"cups": 56, "pins": 63, "goals": 9, "toggles": 4},
}


def robot_properties() -> dict:
    return {
        "chassis": robot_standin.chassis_properties(),
        "wheel": robot_standin.wheel_properties(),
        "lift_arm": robot_standin.lift_arm_properties(),
        "claw": robot_standin.claw_properties(),
        "toggler": robot_standin.toggler_properties(),
    }


def validate_presets() -> None:
    for preset, expected in EXPECTED_COUNTS.items():
        actual = field_build.preset_counts(preset)
        if actual != expected:
            raise SystemExit(f"preset {preset}: counts {actual} != expected {expected}")
        print(f"preset {preset}: counts ok {actual}")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    out = SIM / ".cache" / "assets" / "robot_properties.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    props = robot_properties()
    out.write_text(json.dumps(props, indent=2, sort_keys=True), encoding="utf-8")
    validate_presets()
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())