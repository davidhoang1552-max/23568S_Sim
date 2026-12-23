# Calibration Notes

Calibration is simulation-only for P0. `sim/config/calibration.yaml` holds initial values; this document explains how measured values replace them later.

## Mapping

- Wheel radius and gear ratio: change `robot.yaml`. Physical wheel speed and encoder counts follow from MuJoCo joint motion.
- Robot dimensions and masses: change the stand-in inputs or supply measured CAD, then regenerate assets so inertia is recomputed.
- Tire friction and slip: fit from measured straight-line acceleration and turning radius. Keep omni lateral grip separate from longitudinal grip.
- Motor torque and current: fit from stall torque, free speed, and current at known loads. Keep 11W and 5.5W curves separate.
- Compliance: fit from claw grip slip and Toggle flip success over a range of approach offsets.
- Sensor noise: fit IMU heading drift and optical detection latency from stationary and known-motion logs.

## Real-log format

Future logs are JSONL records with monotonic time in milliseconds and fields for wheel encoder ticks, IMU heading, optical hue, controller axes/buttons, and optionally current. The importer compares the same metrics computed from simulator recordings; it never modifies robot code.

## Rule

A tolerance may become blocking only after the underlying geometry, mass, and friction values are verified or a real baseline exists. Until then, blocking checks are invariants and event outcomes.

## Golden environment

Determinism is claimed only for the same binary, config, seed, and golden machine. Each run manifest records OS, CPU, compiler version, Python lock hash, binary hash, config hash, and asset hashes. A toolchain or host change is a separate rebaseline.
