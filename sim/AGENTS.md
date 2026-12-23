# Simulator Agent Guide

## Mission

Run the unmodified 23568S PROS + EZ-Template code against a deterministic, high-fidelity MuJoCo robot and Override field. Every authored change stays inside `sim/`.

## Hard rules

- Never edit the robot repository (`src/`, `include/`, `Makefile`, `project.pros`, firmware). The build reads the pinned checkout in `sim/.cache/robot-src/`.
- Never use wall-clock time for robot delays, timeouts, or physics ordering.
- One fresh `sim_brain.exe` per run; no state carries between runs.
- Robot geometry, mass, and inertia come from build123d/CAD/YAML, never hand-entered MJCF.
- MuJoCo collision meshes are convex. Verify decomposition and contact shapes before using them.
- Ordinary comments are banned in simulator-authored C++, Python, and PowerShell. Only `// critical: <reason>` and `# critical: <reason>` are allowed. Docs and commit messages carry explanations.
- Use local scripts under `sim/scripts/` for builds, MJCF checks, and tests. Do not spend MCP turns on repetitive checks.

## Workflow

1. Read `sim/WORKFLOW_STATE.md`; pick the current gate or next unblocked task.
2. Before editing, read every caller, test, and config affected by the change.
3. Make the smallest complete change and add one focused test for new non-trivial logic.
4. Run the narrow test, then the relevant gate.
5. Update `WORKFLOW_STATE.md` with the command, exit code, and short evidence.
6. Do not call a gate complete without recorded command output.

## Commands

```powershell
.\sim\scripts\bootstrap.ps1
.\sim\scripts\build_brain.ps1
.\sim\scripts\generate_assets.ps1
.\sim\scripts\check.ps1 -Gate fast|task|milestone
.\sim\scripts\run_sim.ps1 -Auton goalRushRedV2 -Preset fast_dev
.\sim\scripts\run_all_autons.ps1 -Preset full_match
```

## Bounded repair loop

- Run `check.ps1 -Gate fast` after each patch.
- On failure, read only the first failure, repair, and retry at most twice.
- Never weaken a failing test, tolerance, or baseline inside a repair. Rebaseline separately with old and new values.
- After two failed repairs, stop and record the blocker in `WORKFLOW_STATE.md`.
- Run `task` before closing a task and `milestone` at phase boundaries.
- One writer agent per task; parallel agents only for read-only investigation.

## Done means

Targeted tests pass, the relevant gate passes, the robot repository is unchanged, and `WORKFLOW_STATE.md` records the evidence.
