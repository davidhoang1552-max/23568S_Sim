import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from host.session import (
    AUTON_ROUTINES,
    DIGITAL_RIGHT,
    SELECTION_START_MS,
    auton_index,
    run_session,
    selection_end_ms,
    selection_mask,
)
from host.world import World

SIM = Path(__file__).resolve().parents[1]
BRAIN = SIM / "build" / "brain" / "sim_brain.exe"


def test_opcontrol_run_end_exit_clean():
    if not BRAIN.exists():
        pytest.skip("sim_brain.exe not built; run build_brain.ps1")
    summary = run_session(str(BRAIN), duration_ms=1000)
    assert summary["end_reason"] == "run_end"
    assert summary["brain_exit"] == 0
    assert summary["states"] > 50
    assert summary["preset"] == "fast_dev"
    assert summary["auton"] is None


def test_auton_index_and_selection_pulses():
    assert AUTON_ROUTINES == (
        "goalRushRed",
        "goalRushRedV2",
        "goalRushBlue",
        "goalRushBlueV2",
        "programming_skills",
        "rushRedStraightV2",
        "rushBlueStraight",
        "rushBlueStraightV2",
    )
    assert auton_index("goalRushRed") == 0
    assert auton_index("goalRushRedV2") == 1
    assert auton_index("rushBlueStraightV2") == 7
    with pytest.raises(ValueError):
        auton_index("missing_auton")
    assert selection_mask(0, SELECTION_START_MS) == 0
    assert selection_mask(0, SELECTION_START_MS + 500) == 0
    assert selection_mask(1, SELECTION_START_MS - 1) == 0
    assert selection_mask(1, SELECTION_START_MS) == DIGITAL_RIGHT
    assert selection_mask(1, SELECTION_START_MS + 59) == DIGITAL_RIGHT
    assert selection_mask(1, SELECTION_START_MS + 60) == 0
    assert selection_mask(1, SELECTION_START_MS + 120) == 0
    assert selection_mask(2, SELECTION_START_MS + 120) == DIGITAL_RIGHT
    assert selection_mask(2, SELECTION_START_MS + 180) == 0
    assert selection_mask(2, SELECTION_START_MS + 240) == 0
    for pulse in range(3):
        assert selection_mask(3, SELECTION_START_MS + pulse * 120) == DIGITAL_RIGHT
    assert selection_mask(3, SELECTION_START_MS + 3 * 120) == 0
    assert selection_end_ms(0) == 3000
    assert selection_end_ms(1) == 3120
    assert selection_end_ms(3) == 3360


def test_session_rejects_unknown_auton_and_preset_mismatch():
    world = World(preset="fast_dev")
    with pytest.raises(ValueError):
        run_session("missing_brain.exe", world=world, auton="missing_auton")
    with pytest.raises(ValueError):
        run_session("missing_brain.exe", world=world, preset="full_match")


def test_auton_selection_delays_autonomous_run_end(tmp_path):
    if not BRAIN.exists():
        pytest.skip("sim_brain.exe not built; run build_brain.ps1")
    log_path = tmp_path / "auton_select.jsonl"
    summary = run_session(
        str(BRAIN),
        auton="goalRushRedV2",
        duration_ms=500,
        log_path=log_path,
        preset="fast_dev",
    )
    assert summary["end_reason"] == "run_end"
    assert summary["brain_exit"] == 0
    assert summary["preset"] == "fast_dev"
    assert summary["auton"] == "goalRushRedV2"
    assert summary["final_time_ms"] >= selection_end_ms(1) + 500
    states = [json.loads(line) for line in log_path.read_text().splitlines()]
    disabled = [state for state in states if state["t"] < selection_end_ms(1)]
    assert disabled
    assert all(not any(state["mv"]) for state in disabled)
    assert states[-1]["t"] >= selection_end_ms(1)


def test_keyboard_input_drives_robot():
    if not BRAIN.exists():
        pytest.skip("sim_brain.exe not built; run build_brain.ps1")
    world = World()

    def inputs(seq, t_ms):
        return (0, (0, 127, 0, 0)) if 2500 <= t_ms < 5500 else (0, (0, 0, 0, 0))

    summary = run_session(str(BRAIN), duration_ms=6000, inputs_fn=inputs, world=world)
    assert summary["brain_exit"] == 0
    assert world.data.qpos[0] > 0.2
    assert abs(world.data.qpos[1]) < 0.2


def test_autonomous_deterministic_three_fresh_runs(tmp_path):
    if not BRAIN.exists():
        pytest.skip("sim_brain.exe not built; run build_brain.ps1")
    logs = []
    for run in range(3):
        log_path = tmp_path / f"auto{run}.jsonl"
        summary = run_session(str(BRAIN), autonomous=True, duration_ms=5000, log_path=log_path)
        assert summary["brain_exit"] == 0
        assert summary["states"] > 100
        logs.append(log_path.read_text())
    assert logs[0] == logs[1] == logs[2]
    first = json.loads(logs[0].splitlines()[0])
    assert first["seq"] == 0 and first["t"] == 0


def test_state_sequence_strictly_increasing(tmp_path):
    if not BRAIN.exists():
        pytest.skip("sim_brain.exe not built; run build_brain.ps1")
    log_path = tmp_path / "opcontrol.jsonl"
    summary = run_session(str(BRAIN), duration_ms=1500, log_path=log_path)
    assert summary["brain_exit"] == 0
    times = [json.loads(line)["t"] for line in log_path.read_text().splitlines()]
    assert times == sorted(times)
    assert times[0] == 0
