# Assumptions and Provenance

Tags: `verified` means measured or read from a pinned file; `reported` means stated by the builder, source, or journal; `assumed` means an estimate that still needs measurement.

## Robot hardware

| Item | Value | Provenance | Notes |
|---|---|---|---|
| Drive motor count | 4 | reported | Two per side; code ports `-19, -20, 15, 14`. |
| Drive cartridge | Green, 200 RPM | reported | |
| Drive gearing | 60T to 36T = 333.33 RPM | reported | Robot code configures 360 RPM at 3.25 in wheels. Mismatch is preserved. |
| Wheels | 4 omni + 2 traction, 3.25 in | reported | Journal photos and team description. |
| Lift | DR4B, two red 100 RPM motors | reported | 12T to 84T = 14.29 RPM at arm; ports 9 and -10. |
| Claw | Pneumatic on ADI H, ~180 degree pivot, passive spiky wheels | reported | No intake or roller. |
| Toggler | Port 2 motor, rear chain-driven paddles | verified | Red cartridge per `include/subsystems.hpp` (`pros::MotorGears::red`); stand-in internal ratio 6 (6:1); chain geometry assumed. |
| IMU / Optical | Port 7 / Port 1 | verified | Read from `src/main.cpp`. |
| Autonomous routines | Eight routines | verified | Names read from the selector in `src/main.cpp`. |

## Geometry and physics

- Robot dimensions, chassis layout, battery location, gearbox layout, DR4B link lengths, claw pivot, toggle dimensions, and all masses are assumed until measured.
- Motor constants, tire friction, lateral slip, contact stiffness/damping, pneumatic pressure/flow, sensor noise, and timing latency are assumed.
- Official Override field CAD downloaded 2026-12-24 (full field assembly 276-9250 STEP, staged per `sim/assets/field-cad/MANIFEST.yaml`). P2B-1 inventoried it (`sim/assets/field-cad/INVENTORY.yaml`): 562 placed instances reconcile exactly with the game manual (56 Cups `81x`, 63 Pins `80x_*`, 9 Goals `840_*`, 4 Toggles `830_*`).
- Inertia and center of mass must be computed from build123d solids; no hand-entered inertia tensors.
- `fast_dev` (Mini-Sandbox: 3 Pins, 3 Cups, 1 Goal, 1 Toggle) is the default preset in `calibration.yaml field.preset`. `full_match` is the official Override field (56 Cups, 63 Pins, 9 Goals, 4 Toggles) with Appendix A element dimensions (cup h 164.5 mm / top Ø80.2, pin h 165 mm hex, goal octagonal, toggle plate). Its layout (cup/pin zones, 3x3 goal grid, diagonal toggles) and all placements are assumed: the staged STEP carries no per-instance placement transforms (all 562 NAUOs lack location args), so exact positions await deeper CAD extraction or the manual's layout drawings.

## Source drift

- Local older clone in the user's workspace is behind the canonical `main`; this repo fetches and pins `80eca52fdd3106940a4f0e40ef3005f880f16b24`.
- EZ-Template headers in the robot repository match upstream v3.2.2 byte-for-byte. The vendored source is upstream tag v3.2.2.
