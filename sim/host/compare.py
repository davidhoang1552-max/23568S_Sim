"""Compare a simulator telemetry log against a real-robot log.

Real logs are JSONL records with monotonic `t` in milliseconds and flat or
nested fields for IMU heading/yaw, optical proximity/hue, optional pose, and
wheel encoder ticks. Each real sample is paired with the nearest simulator
sample within `max_dt_ms`; circular metrics (heading, yaw, hue) use the
shortest wrapped difference. The importer never modifies robot code.
"""
from __future__ import annotations

import argparse
import bisect
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DEFAULT_TOLERANCES = {
    "imu_heading_deg": 15.0,
    "imu_yaw_deg": 15.0,
    "optical_proximity": 80.0,
    "optical_hue": 30.0,
    "x": 0.5,
    "y": 0.5,
}

CIRCULAR_METRICS = {"imu_heading_deg", "imu_yaw_deg", "optical_hue"}
MOTOR_POS_PREFIX = "motor_pos_"


def load_records(path: Path, label: str = "log") -> list[dict]:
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
                raise ValueError(f"{path}:{line_no}: {label} record missing t")
            records.append(record)
    return records


def load_real_log(path: Path) -> list[dict]:
    return load_records(path, label="real-log")


def _sensor_value(record: dict, key: str):
    if key in record and record[key] is not None:
        return record[key]
    sensors = record.get("sensors")
    if isinstance(sensors, dict) and key in sensors and sensors[key] is not None:
        return sensors[key]
    return None


def _pose_value(record: dict, key: str):
    if key in record and record[key] is not None:
        return record[key]
    pose = record.get("pose")
    if isinstance(pose, dict) and key in pose and pose[key] is not None:
        return pose[key]
    return None


def _motor_positions(record: dict) -> dict[int, float]:
    positions: dict[int, float] = {}
    motors = record.get("motors")
    if isinstance(motors, dict):
        for raw_port, entry in motors.items():
            try:
                port = int(raw_port)
            except (TypeError, ValueError):
                continue
            if isinstance(entry, dict) and isinstance(entry.get("pos"), (int, float)):
                positions[port] = float(entry["pos"])
    motor_pos = record.get("motor_pos")
    if isinstance(motor_pos, dict):
        for raw_port, value in motor_pos.items():
            try:
                port = int(raw_port)
            except (TypeError, ValueError):
                continue
            if isinstance(value, (int, float)):
                positions.setdefault(port, float(value))
    elif isinstance(motor_pos, list):
        for port, value in enumerate(motor_pos):
            if isinstance(value, (int, float)):
                positions.setdefault(port, float(value))
    for key, value in record.items():
        if key.startswith(MOTOR_POS_PREFIX) and isinstance(value, (int, float)):
            try:
                port = int(key[len(MOTOR_POS_PREFIX):])
            except ValueError:
                continue
            positions.setdefault(port, float(value))
    return positions


def extract_series(records: list[dict]) -> dict[str, list[tuple[int, float]]]:
    series: dict[str, list[tuple[int, float]]] = {}
    for record in records:
        if "t" not in record or not isinstance(record["t"], (int, float)):
            raise ValueError("record missing numeric t")
        t = int(record["t"])
        values: dict[str, float] = {}
        for key in ("imu_heading_deg", "imu_yaw_deg", "optical_proximity", "optical_hue"):
            value = _sensor_value(record, key)
            if isinstance(value, (int, float)):
                values[key] = float(value)
        if "imu_heading_deg" not in values:
            rotation = _sensor_value(record, "imu_rotation_deg")
            if isinstance(rotation, (int, float)):
                values["imu_heading_deg"] = float(rotation)
        for key in ("x", "y"):
            value = _pose_value(record, key)
            if isinstance(value, (int, float)):
                values[key] = float(value)
        for port, value in _motor_positions(record).items():
            values[f"{MOTOR_POS_PREFIX}{port}"] = value
        for metric, value in values.items():
            series.setdefault(metric, []).append((t, value))
    for metric in series:
        series[metric].sort(key=lambda item: item[0])
    return series


def _difference(metric: str, sim_value: float, real_value: float) -> float:
    if metric in CIRCULAR_METRICS:
        return abs(((sim_value - real_value + 180.0) % 360.0) - 180.0)
    return abs(sim_value - real_value)


def _tolerance_for(metric: str, tolerances: dict[str, float]) -> float:
    if metric in tolerances:
        return float(tolerances[metric])
    if metric.startswith(MOTOR_POS_PREFIX):
        return float(tolerances.get("motor_pos", 2000.0))
    return float(tolerances.get("default", 1e9))


def compare_records(
    sim_records: list[dict],
    real_records: list[dict],
    *,
    tolerances: dict[str, float] | None = None,
    max_dt_ms: int = 25,
) -> dict:
    if max_dt_ms < 0:
        raise ValueError("max_dt_ms must be >= 0")
    merged_tolerances = dict(DEFAULT_TOLERANCES)
    if tolerances:
        merged_tolerances.update(tolerances)
    sim_series = extract_series(sim_records)
    real_series = extract_series(real_records)
    metrics: dict[str, dict] = {}
    for metric in sorted(set(sim_series) & set(real_series)):
        sim_times = [item[0] for item in sim_series[metric]]
        sim_values = [item[1] for item in sim_series[metric]]
        diffs = []
        for real_t, real_value in real_series[metric]:
            index = bisect.bisect_left(sim_times, real_t)
            candidates = []
            if index < len(sim_times):
                candidates.append(index)
            if index > 0:
                candidates.append(index - 1)
            if not candidates:
                continue
            best = min(candidates, key=lambda i: abs(sim_times[i] - real_t))
            if abs(sim_times[best] - real_t) > max_dt_ms:
                continue
            diffs.append(_difference(metric, sim_values[best], real_value))
        if not diffs:
            continue
        tolerance = _tolerance_for(metric, merged_tolerances)
        max_diff = max(diffs)
        mean_diff = sum(diffs) / len(diffs)
        metrics[metric] = {
            "samples": len(diffs),
            "mean_abs_diff": round(mean_diff, 6),
            "max_abs_diff": round(max_diff, 6),
            "tolerance": tolerance,
            "pass": bool(max_diff <= tolerance),
        }
    passed = bool(metrics) and all(entry["pass"] for entry in metrics.values())
    return {
        "sim_samples": len(sim_records),
        "real_samples": len(real_records),
        "max_dt_ms": max_dt_ms,
        "metrics": metrics,
        "pass": passed,
    }


def render_report(report: dict) -> str:
    lines = [
        f"sim_samples={report['sim_samples']} real_samples={report['real_samples']} "
        f"max_dt_ms={report['max_dt_ms']} pass={report['pass']}"
    ]
    lines.append("metric              samples  mean_diff  max_diff  tolerance  pass")
    for metric, entry in report["metrics"].items():
        lines.append(
            f"{metric:<19} {entry['samples']:>7}  {entry['mean_abs_diff']:>9.4g}  "
            f"{entry['max_abs_diff']:>8.4g}  {entry['tolerance']:>9.4g}  {'PASS' if entry['pass'] else 'FAIL'}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="compare simulator telemetry with a real log")
    parser.add_argument("--sim", required=True, help="simulator telemetry JSONL path")
    parser.add_argument("--real", required=True, help="real-robot JSONL log path")
    parser.add_argument("--heading-tol", type=float, default=15.0, help="imu heading/yaw tolerance in degrees")
    parser.add_argument("--proximity-tol", type=float, default=80.0, help="optical proximity tolerance (0-255)")
    parser.add_argument("--hue-tol", type=float, default=30.0, help="optical hue tolerance")
    parser.add_argument("--pose-tol", type=float, default=0.5, help="x/y pose tolerance in meters")
    parser.add_argument("--encoder-tol", type=float, default=2000.0, help="motor encoder tick tolerance")
    parser.add_argument("--max-dt-ms", type=int, default=25, help="max nearest-sample time gap in ms")
    parser.add_argument("--json", dest="json_out", default=None, help="write JSON compare report here")
    args = parser.parse_args(argv)
    sim_records = load_records(Path(args.sim), label="sim")
    real_records = load_real_log(Path(args.real))
    tolerances = {
        "imu_heading_deg": args.heading_tol,
        "imu_yaw_deg": args.heading_tol,
        "optical_proximity": args.proximity_tol,
        "optical_hue": args.hue_tol,
        "x": args.pose_tol,
        "y": args.pose_tol,
        "motor_pos": args.encoder_tol,
    }
    report = compare_records(sim_records, real_records, tolerances=tolerances, max_dt_ms=args.max_dt_ms)
    print(render_report(report))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
