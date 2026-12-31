"""Telemetry recording and kinematic replay for simulator sessions.

Each telemetry JSONL record captures the robot pose, robot joint angles,
sensor readings, per-port motor state, controller inputs, and the command
applied at one lock-step state. Replay applies the recorded pose/joints to a
fresh World for visualization or verification without re-running physics.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from host.world import ALL_PORTS, ROBOT_JOINT_NAMES, World

SENSOR_KEYS = (
    "imu_rotation_deg",
    "imu_heading_deg",
    "imu_pitch_deg",
    "imu_roll_deg",
    "imu_yaw_deg",
    "imu_accel",
    "imu_gyro",
    "optical_hue",
    "optical_saturation",
    "optical_brightness",
    "optical_proximity",
)


def _round_number(value):
    if isinstance(value, (list, tuple)):
        return [round(float(v), 6) for v in value]
    return round(float(value), 6)


def make_record(
    world: World,
    sensors: dict,
    *,
    seq: int,
    t: int,
    phase: str,
    digital_mask: int,
    analog,
    motor_mv,
    adi_out: int,
) -> dict:
    pose = world.robot_pose()
    joints = world.robot_joints()
    sensor_record = {
        key: _round_number(sensors[key])
        for key in SENSOR_KEYS
    }
    motors = {}
    for port in ALL_PORTS:
        motors[str(port)] = {
            "pos": round(float(sensors["motor_pos"][port]), 6),
            "vel": round(float(sensors["motor_vel"][port]), 6),
            "current": round(float(sensors["motor_current"][port]), 6),
        }
    return {
        "seq": int(seq),
        "t": int(t),
        "phase": phase,
        "pose": {
            "x": round(pose["x"], 6),
            "y": round(pose["y"], 6),
            "z": round(pose["z"], 6),
            "yaw_deg": round(pose["yaw_deg"], 6),
            "heading_deg": round(pose["heading_deg"], 6),
        },
        "chassis": [round(float(v), 6) for v in pose["chassis"]],
        "joints": {name: round(float(joints[name]), 6) for name in ROBOT_JOINT_NAMES},
        "sensors": sensor_record,
        "motors": motors,
        "inputs": {
            "digital": int(digital_mask),
            "analog": [int(v) for v in analog],
        },
        "cmd": {
            "mv": [int(v) for v in motor_mv],
            "adi": int(adi_out),
        },
    }


def load_telemetry(path: Path) -> list[dict]:
    records = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            text = line.strip()
            if not text:
                continue
            try:
                record = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
            if not isinstance(record, dict) or "t" not in record:
                raise ValueError(f"{path}:{line_no}: telemetry record missing t")
            validate_record(record, f"{path}:{line_no}")
            records.append(record)
    return records


def validate_record(record: dict, label: str = "record") -> None:
    chassis = record.get("chassis")
    if not isinstance(chassis, list) or len(chassis) != 7:
        raise ValueError(f"{label}: chassis must be a 7-element list")
    joints = record.get("joints")
    if not isinstance(joints, dict) or any(name not in joints for name in ROBOT_JOINT_NAMES):
        raise ValueError(f"{label}: joints must contain every robot joint")


def apply_record(world: World, record: dict) -> None:
    validate_record(record)
    world.apply_robot_state(record["chassis"], record["joints"])


def replay_records(
    world: World,
    records: list[dict],
    *,
    viewer=None,
    stride: int = 1,
    speed: float = 1.0,
) -> int:
    if stride < 1:
        raise ValueError("stride must be >= 1")
    if speed <= 0:
        raise ValueError("speed must be > 0")
    applied = 0
    previous_t = None
    previous_wall = None
    for index, record in enumerate(records):
        if index % stride != 0 and index != len(records) - 1:
            continue
        apply_record(world, record)
        applied += 1
        if viewer is not None:
            if not viewer.is_running():
                break
            if previous_t is not None and previous_wall is not None and speed > 0:
                delay_s = (int(record["t"]) - previous_t) / 1000.0 / speed
                remaining = delay_s - (time.monotonic() - previous_wall)
                if remaining > 0:
                    time.sleep(remaining)
            viewer.sync()
            previous_t = int(record["t"])
            previous_wall = time.monotonic()
    return applied


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="replay a telemetry JSONL recording")
    parser.add_argument("telemetry", help="telemetry JSONL path")
    parser.add_argument("--preset", default=None, help="field preset (default: calibration.yaml)")
    parser.add_argument("--view", action="store_true", help="show the replay in a MuJoCo viewer")
    parser.add_argument("--stride", type=int, default=1, help="apply every Nth telemetry record")
    parser.add_argument("--speed", type=float, default=1.0, help="viewer playback speed multiplier")
    args = parser.parse_args(argv)
    records = load_telemetry(Path(args.telemetry))
    world = World(preset=args.preset)
    viewer = None
    if args.view:
        import mujoco.viewer

        viewer = mujoco.viewer.launch_passive(world.model, world.data)
        viewer.sync()
    try:
        applied = replay_records(world, records, viewer=viewer, stride=args.stride, speed=args.speed)
    finally:
        if viewer is not None:
            viewer.close()
    print(f"replay records={len(records)} applied={applied} preset={world.preset}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
