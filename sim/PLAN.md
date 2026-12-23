# 23568S Override Simulator Plan

## 1. Contract

The simulator compiles the unmodified 23568S PROS + EZ-Template source against a mock PROS layer and drives it through a fixed-size binary protocol from a MuJoCo host. The robot repository stays read-only and is pinned by commit in `sim/config/source.lock.json`.

- Robot source: `https://github.com/davidhoang1552-max/23568S_code.git`, pinned at `80eca52fdd3106940a4f0e40ef3005f880f16b24`.
- Control stack: PROS 4.1.1 + EZ-Template v3.2.2, C++20. EZ-Template source is vendored in `sim/vendor/EZ-Template/` because the robot repository ships an ARM-only `EZ-Template.a`.
- Physics: MuJoCo. Asset generation and mass properties: build123d, trimesh, CoACD where needed.
- All authored files live in this repository. `src/`, `include/`, `Makefile`, and `project.pros` are never edited.
- One fresh `sim_brain.exe` process per run. No state carries between runs.

## 2. Runtime architecture

```text
robot src/*.cpp + vendored EZ-Template + pros_mock -> sim_brain.exe
                                                         |
                              fixed-size binary packets over localhost TCP
                              (TCP_NODELAY on Windows)
                                                         |
MuJoCo world + motor/power/tire models + sensors + recorder
```

### C++ runtime

- `pros_mock` supplies only the PROS surface referenced by the robot and EZ-Template. Where possible it uses the real PROS headers from the pinned robot include tree and implements the referenced symbols in `sim/pros_mock/src/`.
- A deterministic cooperative scheduler owns all `pros::Task` instances. Only one task runs at a time, in stable task-ID order.
- `delay` and `delay_until` park the task and record a virtual wake time. A run token prevents OS scheduling from reordering execution. A task that spins without yielding fails against a step budget instead of hanging on wall time.
- When every task is parked, `sim_brain` sends motor commands and the next wake time to the host, then blocks for the host's sensor frame.
- `autonomous()` returning ends the run cleanly. Background tasks are detached and never joined during shutdown.
- Competition state, controller input, autonomous selector choice, and mode sequence are injected by packets so the existing EZ-Template selector and PROS entry points are exercised unchanged.

### Host

- `sim/host/session.py` starts one fresh `sim_brain.exe`, performs the handshake, runs the lock-step loop, enforces a run timeout, and records crashes.
- `sim/host/world.py` loads a preset MJCF, applies motor commands, advances MuJoCo exactly to the brain's next wake time, and samples the sensors for the next packet.
- The host never leaks ground-truth pose into robot inputs. Encoders come from wheel joints, IMU from the chassis body, optical hue from rendered/scene state at the sensor, and controller state from input packets.

### Motor and power model

- One motor model covers 11W and 5.5W curves, cartridges, voltage command, velocity PID, position PID, brake/hold, current draw, and thermal/current limits.
- Four drive motors, two per side, share each side's load. Physical drivetrain is 60T to 36T on green 200 RPM cartridges: 333.33 RPM at 3.25 in wheels. Robot source configures 360 RPM; the simulator preserves that mismatch and reports it.
- DR4B lift: two red 100 RPM motors, 12T to 84T, 14.29 RPM at the arm.
- Override limits are enforced: 55W drivetrain, 88W total.

### Tire and mechanism physics

- Wheels use one normal-contact geom with low baseline tangential friction. A per-wheel force callback in the wheel frame adds anisotropic tire forces: low lateral grip for omni wheels, strong lateral grip for traction wheels, saturation from normal force.
- Lift is a bounded closed-link DR4B with torque through the 1:7 reduction and joint limits.
- Claw is a pneumatic actuator with compliant high-friction pad contacts and a roughly 180 degree pivot. It has no intake or roller.
- Rear toggler is a port-2 chain-driven paddle assembly that can contact and flip hinged field Toggles.
- Sensor noise, bias, compliance, friction, and masses are calibration parameters with provenance tags: `verified`, `reported`, or `assumed`.

## 3. Geometry pipeline

- `build123d` computes robot and field part solids, mass, center of mass, and inertia from dense solids. Inertia is never hand-entered in MJCF.
- The robot has no CAD. `sim/assets_build/robot_standin.py` builds a parametric six-wheel stand-in from VEX hole-grid dimensions, verified journal photos, and `robot.yaml`. All dimensions are marked assumed until measured.
- Official Override field CAD is fetched into `sim/.cache/field/` by a browser-assisted script when the direct VEX link is blocked by Cloudflare. Official CAD is not committed.
- Cups, Pins, and Goals become convex compounds: exact convex-prism rings from build123d where practical, deterministic CoACD decomposition otherwise. Visual meshes are never collision meshes by default.
- Presets: `fast_dev` (mat, robot, one Goal, one Toggle, three Pins, three Cups) and `full_match` (official Override field, 56 Cups, 63 Pins, 9 Goals, 4 Toggles).
- Mini-Sandbox is generated locally so development does not wait for the official field CAD.

## 4. Repository layout

| Path | Purpose |
|---|---|
| `sim/PLAN.md` | Build plan and gates. |
| `sim/AGENTS.md` | Short rules for agents and command entry points. |
| `sim/WORKFLOW_STATE.md` | Current phase, evidence, blockers, next actions. |
| `sim/config/source.lock.json` | Pinned robot and EZ-Template commits. |
| `sim/config/robot.yaml` | Hardware configuration and provenance. |
| `sim/config/calibration.yaml` | Estimated physics and sensor parameters. |
| `sim/scripts/*.ps1` | Bootstrap, build, asset generation, run, and gate entry points. |
| `sim/vendor/EZ-Template/` | Unmodified upstream v3.2.2 headers, sources, license, version. |
| `sim/pros_mock/` | Compatibility shim, PROS symbols, scheduler, and stub runtime. |
| `sim/brain/` | Host protocol client and `sim_brain` entry point. |
| `sim/ipc/` | Versioned packet definitions for C++ and Python. |
| `sim/host/` | MuJoCo session, world, motor, tire, mechanism, sensor, input, and recording code. |
| `sim/assets_build/` | VEX parts, robot stand-in, field conversion, MJCF emission. |
| `sim/tests/` | Determinism, scheduler, model, geometry, mechanism, and auton tests. |
| `sim/tools/policy/` | Comment-policy and repository-hygiene checks. |
| `sim/docs/` | Assumptions and calibration notes. |

## 5. Deterministic gates

`sim/scripts/check.ps1 -Gate fast|task|milestone` is the single pass/fail entry point. Results are written to `sim/.artifacts/gates/` and appended to `WORKFLOW_STATE.md` only on regression updates.

| Gate | When | Checks | Budget |
|---|---|---|---|
| `hygiene` | Every run | Robot repo untouched and pinned, changes inside `sim/`, comment policy, valid JSON/YAML. | < 5 s |
| `fast` | After each patch | Incremental compile, changed-file lint, directly affected unit tests. Stop at first failure. | < 30 s |
| `task` | Before closing a task | Fresh `sim_brain` build, relevant scenario, invariants, repeat-run determinism for scheduler/IPC. | < 3 min |
| `milestone` | Phase boundaries | Clean build, full unit suite, scenario suite, 8-auton smoke, baseline regression, physics sanity. | Minutes |

Rules:

- No LLM decides pass/fail; only exit codes and deterministic checks.
- First failure wins in fast gates.
- A repair may not edit a failing test, tolerance, or baseline. Rebaseline in a separate commit with old-to-new deltas and a reason.
- Determinism: three fresh `sim_brain` processes with the same binary, config, seed, and golden machine must hash identically. Scope is the golden environment: this Windows 11 laptop, pinned MSVC toolset, pinned Python lock, single-threaded physics, fixed seed.
- Machine variations, compiler updates, or package updates are environment rebaselines, never mixed with a model or source fix.
- Behavioral gates use invariants first: no NaN/Inf, penetration limits, power caps, current limits, clean exit, expected contact events, exact part counts. Trajectory tolerances remain diagnostic until dimensions, masses, and friction are measured or real logs arrive.
- A passing milestone is tagged in this repo with its gate JSON. No tag, no milestone.

## 6. Comment policy

Ordinary comments are banned in simulator-authored C++, Python, and PowerShell. Only `// critical: <reason>` or `# critical: <reason>` is allowed for a non-obvious constraint or hazard. Tool directives such as `# type: ignore` are allowed. Vendor code and generated files are exempt. Docs, commit messages, and names carry explanations. `sim/tools/policy/check_comments.py` enforces this with a tokenizer.

## 7. Bounded agent loop

```text
read WORKFLOW_STATE.md
choose one task and one gate
inspect affected files and callers
one coherent patch
run check.ps1 -Gate fast
if fail: fix first failure only; at most two repair attempts
if pass: run check.ps1 -Gate task
if pass: record evidence and choose the next task
if still failing after two repairs: stop, record a blocker, ask the user
```

- One writer agent per task. Parallel agents only for read-only investigation.
- Fast gates after every patch; full suite only at task and milestone boundaries.
- Cache compilation, Python environment, and generated assets by input hashes.
- Human checkpoints are phase boundaries and blocked gates only.
- LangGraph is not part of P0 or any runtime dependency.

## 8. Phases and exit gates

| Phase | Work | Exit gate |
|---|---|---|
| P0 | Pin sources, vendor EZ v3.2.2, install toolchain, compile unmodified robot source and EZ source into a stub `sim_brain.exe` with MSVC C++20, record PROS surface and assumptions. | Build exits 0; binary hash recorded; no changes outside `sim/`. |
| P1 | `pros_mock` runtime, deterministic scheduler, binary protocol, fresh-process host, box robot on a plane, keyboard opcontrol, clean autonomous exit. | Three fresh runs have identical timestamps/commands; background tasks never hang exit; scheduler tests pass. |
| P2A | Mini-Sandbox, six-wheel stand-in with computed inertia, anisotropic tires, motor curves and caps, DR4B, claw, rear toggler, IMU/optical. | Box robot drives, slips, and drifts plausibly; claw grips/releases Pins; toggler flips a Toggle; lift stalls within limits. |
| P2B | Official field conversion, `fast_dev` and `full_match`, all eight autons, jam scenarios. | Full preset validates with exact part counts; all eight routines start and finish or hit the defined 15 s timeout cleanly. |
| P3 | Parallel reporting, real-log import/compare, visual polish, gamepad mapping. | All optional features have tests and do not affect physics. |

**P0 cut-line:** P0 through P2B. Everything else is P3.

## 9. Known constraints

- Direct `HEAD` to `https://link.vex.com/docs/26-27/v5rc/field-cad` returns a Cloudflare challenge. Browser-assisted download with checksum and manifest capture is part of `fetch_field_cad.ps1`; Mini-Sandbox and robot physics proceed without it.
- Robot-scale parameters, DR4B linkage, claw geometry, toggler chain ratio, friction, and compliance are estimates until measured. The plan keeps them in YAML and never edits robot code to match them.
- Simulation-only results cannot predict match scores until robot dimensions and masses are measured or real logs are imported.
