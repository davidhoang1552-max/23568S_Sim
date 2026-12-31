import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from host.match import (
    PHASE_AUTONOMOUS,
    PHASE_DISABLED,
    PHASE_DRIVER,
    PHASE_ENDED,
    MatchRules,
    build_schedule,
)
from host.session import run_session
from host.world import World

SIM = Path(__file__).resolve().parents[1]
BRAIN = SIM / "build" / "brain" / "sim_brain.exe"


def test_match_rules_config_defaults_and_validation():
    rules = MatchRules.from_config({})
    assert rules.enabled is False
    assert rules.autonomous_enabled is True
    assert rules.auton_ms == 15000
    assert rules.driver_ms == 105000
    assert rules.infinite_time is False
    assert rules.heading_offset_deg == 0.0
    with pytest.raises(ValueError):
        MatchRules.from_config({"match": {"auton_ms": -1}})
    with pytest.raises(ValueError):
        MatchRules.from_config({"match": {"driver_ms": -5}})
    with pytest.raises(ValueError):
        MatchRules.from_config({"match": {"heading_offset_deg": 181}})
    with pytest.raises(ValueError):
        MatchRules.from_config({"match": "bad"})
    overridden = rules.with_overrides(enabled=True, autonomous_enabled=False, heading_offset_deg=12.5)
    assert overridden.enabled is True
    assert overridden.autonomous_enabled is False
    assert overridden.heading_offset_deg == 12.5
    assert overridden.to_summary()["enabled"] is True


def test_legacy_schedule_preserves_single_phase():
    rules = MatchRules()
    schedule = build_schedule(rules, selection_end_ms=0, autonomous_requested=True, duration_ms=5000)
    assert [(p.name, p.start_ms, p.end_ms) for p in schedule.phases] == [(PHASE_AUTONOMOUS, 0, 5000)]
    assert schedule.end_ms == 5000
    assert schedule.phase_at(0) == PHASE_AUTONOMOUS
    assert schedule.phase_at(4999) == PHASE_AUTONOMOUS
    assert schedule.phase_at(5000) == PHASE_ENDED
    selection = build_schedule(rules, selection_end_ms=3120, autonomous_requested=True, duration_ms=500)
    assert [(p.name, p.start_ms, p.end_ms) for p in selection.phases] == [
        (PHASE_DISABLED, 0, 3120),
        (PHASE_AUTONOMOUS, 3120, 3620),
    ]
    assert selection.end_ms == 3620
    default = build_schedule(rules, selection_end_ms=0, autonomous_requested=False, duration_ms=None)
    assert default.end_ms == 3000
    assert default.phase_at(0) == PHASE_DRIVER


def test_match_schedule_phases_and_caps():
    rules = MatchRules(enabled=True)
    full = build_schedule(rules, selection_end_ms=0, autonomous_requested=True, duration_ms=None)
    assert [(p.name, p.start_ms, p.end_ms) for p in full.phases] == [
        (PHASE_AUTONOMOUS, 0, 15000),
        (PHASE_DRIVER, 15000, 120000),
    ]
    assert full.end_ms == 120000
    assert full.phase_at(14999) == PHASE_AUTONOMOUS
    assert full.phase_at(15000) == PHASE_DRIVER
    assert full.phase_at(120000) == PHASE_ENDED
    no_auton = build_schedule(
        rules.with_overrides(autonomous_enabled=False),
        selection_end_ms=0,
        autonomous_requested=True,
        duration_ms=None,
    )
    assert [(p.name, p.start_ms, p.end_ms) for p in no_auton.phases] == [(PHASE_DRIVER, 0, 105000)]
    assert no_auton.phase_at(0) == PHASE_DRIVER
    capped = build_schedule(rules, selection_end_ms=0, autonomous_requested=True, duration_ms=40000)
    assert capped.end_ms == 40000
    assert capped.phase_at(40000) == PHASE_ENDED
    infinite = build_schedule(
        rules.with_overrides(infinite_time=True),
        selection_end_ms=0,
        autonomous_requested=True,
        duration_ms=None,
    )
    assert infinite.end_ms is None
    assert infinite.phase_at(10_000_000) == PHASE_DRIVER
    with pytest.raises(ValueError):
        build_schedule(rules, selection_end_ms=-1, autonomous_requested=False, duration_ms=None)
    with pytest.raises(ValueError):
        build_schedule(rules, selection_end_ms=0, autonomous_requested=False, duration_ms=-1)


def test_world_heading_offset_only_offsets_reported_imu():
    base = World(preset="fast_dev")
    shifted = World(preset="fast_dev", heading_offset_deg=30.0)
    base_frame = base.sample_frame()
    shifted_frame = shifted.sample_frame()
    delta = (shifted_frame["imu_heading_deg"] - base_frame["imu_heading_deg"]) % 360.0
    assert delta == pytest.approx(30.0, abs=1e-6)
    assert shifted_frame["imu_yaw_deg"] == pytest.approx(base_frame["imu_yaw_deg"] - 30.0, abs=1e-6)
    assert base_frame["motor_pos"] == shifted_frame["motor_pos"]
    assert base.data.qpos.tolist() == shifted.data.qpos.tolist()
    with pytest.raises(ValueError):
        World(preset="fast_dev", heading_offset_deg=200.0)


def test_match_driver_session_runs_without_autonomous_flag(tmp_path):
    if not BRAIN.exists():
        pytest.skip("sim_brain.exe not built; run build_brain.ps1")
    log_path = tmp_path / "match_driver.jsonl"
    world = World(preset="fast_dev")
    summary = run_session(
        str(BRAIN),
        duration_ms=500,
        log_path=log_path,
        world=world,
        match_overrides={
            "enabled": True,
            "autonomous_enabled": False,
            "driver_ms": 105000,
            "heading_offset_deg": 15.0,
        },
    )
    assert summary["end_reason"] == "run_end"
    assert summary["brain_exit"] == 0
    assert summary["match"]["enabled"] is True
    assert summary["match"]["heading_offset_deg"] == 15.0
    assert summary["schedule"] == [{"phase": "driver", "start_ms": 0, "end_ms": 105000}]
    assert world.heading_offset_deg == 15.0
    records = [json.loads(line) for line in log_path.read_text().splitlines()]
    assert records
    assert all(record["phase"] == "driver" for record in records)
