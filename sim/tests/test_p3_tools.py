import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from host import compare, report, telemetry
from host.session import run_session
from host.world import World

SIM = Path(__file__).resolve().parents[1]
BRAIN = SIM / "build" / "brain" / "sim_brain.exe"


def _command_log(path: Path, records: list[dict]) -> None:
    path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="ascii")


def test_report_summarizes_logs_in_parallel_and_skips_telemetry(tmp_path):
    _command_log(
        tmp_path / "run_b.jsonl",
        [
            {"seq": 0, "t": 0, "mv": [0] * 22, "adi": 0, "wake": 10, "phase": "autonomous"},
            {"seq": 1, "t": 10, "mv": [500 if i == 19 else 0 for i in range(22)], "adi": 128, "wake": 20, "phase": "autonomous"},
        ],
    )
    _command_log(
        tmp_path / "run_a.jsonl",
        [
            {"seq": 0, "t": 0, "mv": [0] * 22, "adi": 0, "wake": 10, "phase": "disabled"},
            {"seq": 1, "t": 10, "mv": [-1000 if i == 15 else 0 for i in range(22)], "adi": 0, "wake": 20, "phase": "driver"},
            {"seq": 2, "t": 20, "mv": [0] * 22, "adi": 0, "wake": 30, "phase": "driver"},
        ],
    )
    (tmp_path / "run_a.telemetry.jsonl").write_text(
        json.dumps({"t": 0, "cmd": {"mv": [0] * 22}}) + "\n", encoding="ascii"
    )
    (tmp_path / "real.real.jsonl").write_text(json.dumps({"t": 0, "imu_heading_deg": 0}) + "\n", encoding="ascii")
    reports = report.build_report([str(tmp_path)], max_workers=2)
    assert [entry["name"] for entry in reports] == ["run_a.jsonl", "run_b.jsonl"]
    first, second = reports
    assert first["states"] == 3
    assert first["end_ms"] == 20
    assert first["max_abs_mv"] == 1000
    assert first["active_ports"] == [15]
    assert list(first["phases"]) == ["disabled", "driver"]
    assert first["phases"]["driver"] == {"states": 2, "start_ms": 10, "end_ms": 20}
    assert first["adi_changes"] == 0
    assert second["adi_changes"] == 1
    assert second["motor_active_fraction"] == 0.5
    assert "run_a.jsonl" in report.render_table(reports)
    assert "| run_b.jsonl | 2 |" in report.render_markdown(reports)
    json_out = tmp_path / "report.json"
    md_out = tmp_path / "report.md"
    assert report.main([str(tmp_path), "--json", str(json_out), "--markdown", str(md_out)]) == 0
    assert json.loads(json_out.read_text(encoding="utf-8"))[0]["name"] == "run_a.jsonl"
    assert "active%" in md_out.read_text(encoding="utf-8")
    empty = tmp_path / "empty"
    empty.mkdir()
    assert report.build_report([str(empty)]) == []


def test_telemetry_record_roundtrip_and_replay_pose(tmp_path):
    world = World(preset="fast_dev")
    world.apply_state([0] * 22, 128)
    world.step_to(200)
    sensors = world.sample_frame()
    record = telemetry.make_record(
        world,
        sensors,
        seq=3,
        t=200,
        phase="driver",
        digital_mask=1 << 6,
        analog=(0, 127, 0, 0),
        motor_mv=[120] * 22,
        adi_out=128,
    )
    assert record["seq"] == 3 and record["t"] == 200 and record["phase"] == "driver"
    assert len(record["chassis"]) == 7
    assert set(record["joints"]) == set(telemetry.ROBOT_JOINT_NAMES)
    assert record["sensors"]["optical_proximity"] == sensors["optical_proximity"]
    assert set(record["motors"]) == {"19", "20", "15", "14", "9", "10", "2"}
    assert record["inputs"] == {"digital": 1 << 6, "analog": [0, 127, 0, 0]}
    assert record["cmd"] == {"mv": [120] * 22, "adi": 128}
    path = tmp_path / "sample.telemetry.jsonl"
    path.write_text(json.dumps(record) + "\n", encoding="ascii")
    loaded = telemetry.load_telemetry(path)
    assert loaded == [record]
    replay = World(preset="fast_dev")
    telemetry.apply_record(replay, record)
    assert replay.robot_pose()["x"] == pytest.approx(world.robot_pose()["x"], abs=1e-6)
    assert replay.robot_pose()["y"] == pytest.approx(world.robot_pose()["y"], abs=1e-6)
    assert replay.robot_joints() == pytest.approx(world.robot_joints(), abs=1e-6)


def test_replay_records_applies_frames_and_validates_stride():
    world = World(preset="fast_dev")
    records = []
    for index, x in enumerate((0.0, 0.5, 1.0)):
        record = telemetry.make_record(
            world,
            world.sample_frame(),
            seq=index,
            t=index * 10,
            phase="driver",
            digital_mask=0,
            analog=(0, 0, 0, 0),
            motor_mv=[0] * 22,
            adi_out=0,
        )
        record["chassis"][0] = x
        records.append(record)
    target = World(preset="fast_dev")
    assert telemetry.replay_records(target, records) == 3
    assert target.robot_pose()["x"] == pytest.approx(1.0, abs=1e-6)
    assert telemetry.replay_records(target, records, stride=2) == 2
    with pytest.raises(ValueError):
        telemetry.replay_records(target, records, stride=0)
    with pytest.raises(ValueError):
        telemetry.replay_records(target, records, speed=0)


def test_session_telemetry_logging_and_replay(tmp_path):
    if not BRAIN.exists():
        pytest.skip("sim_brain.exe not built; run build_brain.ps1")
    telemetry_path = tmp_path / "run.telemetry.jsonl"
    log_path = tmp_path / "run.jsonl"
    summary = run_session(
        str(BRAIN),
        duration_ms=400,
        log_path=log_path,
        telemetry_path=telemetry_path,
        preset="fast_dev",
    )
    assert summary["brain_exit"] == 0
    records = telemetry.load_telemetry(telemetry_path)
    assert len(records) == summary["states"]
    assert records[0]["t"] == 0
    assert all(record["phase"] == "driver" for record in records)
    assert all(len(record["cmd"]["mv"]) == 22 for record in records)
    world = World(preset="fast_dev")
    applied = telemetry.replay_records(world, records)
    assert applied == len(records)
    assert world.robot_pose()["x"] == pytest.approx(records[-1]["pose"]["x"], abs=1e-5)
    assert world.robot_pose()["y"] == pytest.approx(records[-1]["pose"]["y"], abs=1e-5)
    reports = report.build_report([str(tmp_path)])
    assert [entry["name"] for entry in reports] == ["run.jsonl"]


def _write_real(path: Path, records: list[dict]) -> None:
    path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="ascii")


def test_compare_identical_wrap_and_tolerance_cli(tmp_path):
    sim_records = [
        {
            "t": 0,
            "sensors": {
                "imu_heading_deg": 10.0,
                "imu_yaw_deg": -10.0,
                "optical_proximity": 100,
                "optical_hue": 0.0,
            },
            "pose": {"x": 0.1, "y": -0.2},
            "motors": {"19": {"pos": 500.0}},
        },
        {
            "t": 20,
            "sensors": {
                "imu_heading_deg": 20.0,
                "imu_yaw_deg": -20.0,
                "optical_proximity": 120,
                "optical_hue": 0.0,
            },
            "pose": {"x": 0.2, "y": -0.1},
            "motors": {"19": {"pos": 900.0}},
        },
    ]
    real_records = [
        {
            "t": 0,
            "imu_heading_deg": 10.0,
            "imu_yaw_deg": -10.0,
            "optical_proximity": 100,
            "optical_hue": 0.0,
            "x": 0.1,
            "y": -0.2,
            "motor_pos_19": 500.0,
        },
        {
            "t": 20,
            "imu_heading_deg": 20.0,
            "imu_yaw_deg": -20.0,
            "optical_proximity": 120,
            "optical_hue": 0.0,
            "x": 0.2,
            "y": -0.1,
            "motor_pos_19": 900.0,
        },
    ]
    identical = compare.compare_records(sim_records, real_records)
    assert identical["pass"] is True
    assert set(identical["metrics"]) == {
        "imu_heading_deg",
        "imu_yaw_deg",
        "optical_proximity",
        "optical_hue",
        "x",
        "y",
        "motor_pos_19",
    }
    assert identical["metrics"]["motor_pos_19"]["max_abs_diff"] == 0.0
    wrapped = [dict(record, imu_heading_deg=(record["imu_heading_deg"] - 15.0) % 360.0) for record in real_records]
    wrapped_report = compare.compare_records(sim_records, wrapped, tolerances={"imu_heading_deg": 14.0})
    assert wrapped_report["metrics"]["imu_heading_deg"]["max_abs_diff"] == pytest.approx(15.0)
    assert wrapped_report["metrics"]["imu_heading_deg"]["pass"] is False
    assert wrapped_report["pass"] is False
    passing = compare.compare_records(sim_records, wrapped, tolerances={"imu_heading_deg": 16.0})
    assert passing["pass"] is True
    shifted = [dict(record, imu_heading_deg=record["imu_heading_deg"] + 180.0) for record in real_records]
    assert compare.compare_records(sim_records, shifted)["pass"] is False
    gap = [dict(record, t=record["t"] + 100) for record in real_records]
    assert compare.compare_records(sim_records, gap, max_dt_ms=25)["pass"] is False
    with pytest.raises(ValueError):
        compare.compare_records(sim_records, real_records, max_dt_ms=-1)
    sim_path = tmp_path / "sim.telemetry.jsonl"
    real_path = tmp_path / "real.real.jsonl"
    sim_path.write_text("".join(json.dumps(record) + "\n" for record in sim_records), encoding="ascii")
    _write_real(real_path, real_records)
    json_out = tmp_path / "compare.json"
    assert compare.main(["--sim", str(sim_path), "--real", str(real_path), "--json", str(json_out)]) == 0
    assert json.loads(json_out.read_text(encoding="utf-8"))["pass"] is True
    _write_real(real_path, shifted)
    assert compare.main(["--sim", str(sim_path), "--real", str(real_path)]) == 1
