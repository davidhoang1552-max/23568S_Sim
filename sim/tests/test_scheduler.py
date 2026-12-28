import subprocess
from pathlib import Path

import pytest

SIM = Path(__file__).resolve().parents[1]
PROBE = SIM / "build" / "brain" / "sim_sched_probe.exe"

SCENARIOS = {
    "order": 0,
    "periodic": 0,
    "background": 0,
    "runaway": 3,
    "suspend": 0,
}


def test_scheduler_probe_scenarios():
    if not PROBE.exists():
        pytest.skip("sim_sched_probe.exe not built; run build_brain.ps1")
    for scenario, expected_exit in SCENARIOS.items():
        result = subprocess.run([str(PROBE), scenario], capture_output=True, text=True, timeout=60)
        assert result.returncode == expected_exit, f"{scenario}: exit={result.returncode} out={result.stdout!r}"
        assert f"probe={scenario}" in result.stdout


def test_scheduler_probe_deterministic():
    if not PROBE.exists():
        pytest.skip("sim_sched_probe.exe not built; run build_brain.ps1")
    outputs = []
    for _ in range(3):
        result = subprocess.run([str(PROBE), "order"], capture_output=True, text=True, timeout=60)
        assert result.returncode == 0
        outputs.append(result.stdout)
    assert outputs[0] == outputs[1] == outputs[2]
