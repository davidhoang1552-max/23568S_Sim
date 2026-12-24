import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from host.session import run_session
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
