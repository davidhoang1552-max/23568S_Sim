# Calibration Notes

Calibration is simulation-only for P0. `sim/config/calibration.yaml` holds initial values; this document explains how measured values replace them later.

## Mapping

- Wheel radius and gear ratio: change `robot.yaml`. Physical wheel speed and encoder counts follow from MuJoCo joint motion.
- Robot dimensions and masses: change the stand-in inputs or supply measured CAD, then regenerate assets so inertia is recomputed.
- Tire friction and slip: fit from measured straight-line acceleration and turning radius. Keep omni lateral grip separate from longitudinal grip.
- Motor torque and current: fit from stall torque, free speed, and current at known loads. All robot motors are 11 W (ports and cartridges in `include/subsystems.hpp`); there are no 5.5 W motors, so only the 11 W curve applies: kt 0.191 Nm/A rotor-side (12 V / 62.8 rad/s blue base), with full motor-to-joint reductions in `world.py` (drive 60/36, lift 6x84/12, toggler 6).
- Compliance: fit from claw grip slip and Toggle flip success over a range of approach offsets.
- Sensor noise: fit IMU heading drift and optical detection latency from stationary and known-motion logs.

## Match rules

`sim/config/calibration.yaml` `match:` holds the session match-rule knobs: `enabled` (off keeps the legacy single-phase `--autonomous` / `--duration-ms` behavior), `autonomous_enabled`, `auton_ms`, `driver_ms`, `infinite_time`, and `heading_offset_deg`. They are host-side rules; `heading_offset_deg` only shifts the reported IMU heading/yaw and does not alter physics. CLI overrides live on `session.py` (`--match`, `--no-autonomous-period`, `--auton-ms`, `--driver-ms`, `--infinite-time`, `--heading-offset-deg`) and `run_sim.ps1` (`-Match`, `-NoAutonPeriod`, `-AutonMs`, `-DriverMs`, `-InfiniteTime`, `-HeadingOffsetDeg`). Each session log record carries its `phase` (`disabled`, `autonomous`, `driver`, `ended`).

## Viewer camera, HUD, and controls

- Viewer camera/HUD defaults live in `sim/config/calibration.yaml` under `view:`
  (`camera`: `field`, `top`, `robot`, or `free`; `hud`: boolean). CLI overrides:
  `session.py --camera ... --no-hud` and `run_sim.ps1 -Camera ... -NoHud`.
  Presets only move the viewer camera; the HUD overlays phase, time, pose,
  heading, optical hue/proximity, ADI output, and active motor ports without
  touching physics. Inside the viewer window, keys `1`-`4` select a camera,
  `C` cycles cameras, and `H` toggles the HUD.
- Keyboard and optional gamepad mappings live under `controls:` in
  `calibration.yaml` (or an override YAML passed with `--controls` /
  `run_sim.ps1 -Controls`). Keyboard actions are `forward`, `backward`, `left`,
  `right`, `digital_l1`, `digital_l2`, `digital_r1`, `digital_r2` with one or
  more single-character keys each. The defaults keep WASD and I/J/K/L.
- Gamepad input is off by default (`controls.gamepad.enabled: false`). Enabling
  it (`--gamepad` / `run_sim.ps1 -Gamepad`) reads the Windows joystick API when
  a device is present and degrades to a zero reading when none is attached.
  `analog` maps channels 0-3 to axis/invert pairs, `buttons` maps the four
  digital actions to button indices 0-31, and `deadzone` is in [0, 1).
- `python sim/host/controls.py [override.yaml]` validates a mapping and reports
  the resolved keyboard actions plus gamepad availability. Mapping and view
  settings never alter the command-log format or physics; a session test
  asserts byte-identical autonomous logs with remapped controls and alternate
  camera/HUD settings.

## Real-log format

Future logs are JSONL records with monotonic time in milliseconds and fields for wheel encoder ticks, IMU heading, optical hue, controller axes/buttons, and optionally current. The importer compares the same metrics computed from simulator recordings; it never modifies robot code.

## Telemetry, replay, reporting, and compare

- Recording: `run_sim.ps1 -Telemetry path.telemetry.jsonl` or
  `session.py --telemetry path.telemetry.jsonl` writes one JSONL record per
  lock-step state with robot pose, joint angles, sensor values, motor
  positions/velocities/currents, controller inputs, and the applied command.
  The legacy `--log` command-log format is unchanged.
- Replay: `replay_run.ps1 -Telemetry path.telemetry.jsonl [-View] [-Stride N]
  [-Speed X]` or `python host/telemetry.py path [-view]` applies recorded
  poses/joints to a fresh `World` without re-running physics. `-View` opens
  the MuJoCo viewer.
- Reporting: `report_runs.ps1 [-Path files-or-dirs] [-Pattern glob] [-Workers N]
  [-Json out.json] [-Markdown out.md]` or `python host/report.py [paths]`
  summarizes command logs in parallel, keeping sorted input order. Telemetry
  and real logs are skipped when scanning directories.
- Real-log compare: `compare_logs.ps1 -Sim path.telemetry.jsonl -Real
  path.real.jsonl [-HeadingTol deg] [-ProximityTol p] [-HueTol deg] [-PoseTol m]
  [-EncoderTol ticks] [-MaxDtMs ms] [-Json out.json]` or `python host/compare.py
  --sim ... --real ...` pairs each real sample with the nearest simulator
  sample within `max_dt_ms`, uses wrapped differences for heading/yaw/hue, and
  exits non-zero only when a metric exceeds its tolerance. Tolerances remain
  non-blocking until a verified real baseline exists (see Rule).

## Rule

A tolerance may become blocking only after the underlying geometry, mass, and friction values are verified or a real baseline exists. Until then, blocking checks are invariants and event outcomes.

## Golden environment

Determinism is claimed only for the same binary, config, seed, and golden machine. Each run manifest records OS, CPU, compiler version, Python lock hash, binary hash, config hash, and asset hashes. A toolchain or host change is a separate rebaseline.
