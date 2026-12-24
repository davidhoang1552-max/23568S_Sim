# Workflow State

Last updated: 2026-12-24

## Current phase

**P1 complete. Next: P2A (field model: walls, goals, optical zones; CAD stand-in geometry).**

## P1 exit evidence

| Exit criterion | Evidence | Result |
|---|---|---|
| Deterministic scheduler | `sim/pros_mock/src/scheduler.cpp`: Win32 fibers, lifecycle task id 0, stable task-ID round-robin, park/yield/suspend, 100k dispatch budget per pump, wake promotion on `pump()`. Probe `sim/build/brain/sim_sched_probe.exe` passes 5 scenarios (`order`, `periodic`, `background`, `suspend` exit 0; `runaway` exit 3). | PASS |
| Binary IPC lock-step | `sim/ipc/protocol.{hpp,py}` v1 (Hello 16 / Welcome 16 / State 120 / Frame 688, little-endian packed, size-asserted both sides). Brain `sim/brain/sim_brain.cpp` + `ipc_socket.cpp`: Winsock client, TCP_NODELAY, HELLO/WELCOME validation, FRAME→apply→pump→STATE loop, RUN_END/DONE exit 0, budget exit 3. | PASS |
| Fresh-process host | `sim/host/session.py`: ephemeral-port listener, spawns fresh `sim_brain.exe` per run, handshake, lock-step loop, MuJoCo world stepping to `next_wake_ms`, per-state JSONL command log. | PASS |
| Box robot on a plane | `sim/host/world.py`: 4-wheel box bot (ports 19/20 left reversed gain, 15/14 right), kt/I/R motor model with 55 W drivetrain cap, encoder ticks at 500/motor-shaft-rev, IMU heading (clockwise-positive, 0.15° seeded noise), neutral optical. Keyboard-driven drive verified: 0.77 m in 3 s at full stick. | PASS |
| Keyboard opcontrol | `run_session(inputs_fn=...)` / `--keyboard`: WASD→left-Y/right-X, I/K→R1/R2 (lift), J/L→L1/L2 (claw/toggler). | PASS |
| Clean autonomous exit | Autonomous session (goalRushRed, deterministic optical wait): `autonomous()` never returns (waits on red hue, P2 field work), host RUN_END at cap, brain exit 0 without joining detached tasks (screen, lift, ez_auto). | PASS |
| Three fresh runs identical | `check.ps1 -Gate task` check `brain_determinism`: 3 fresh host processes, 5000 ms autonomous, byte-identical JSONL command logs (timestamps + motor mV + ADI). | PASS |

Gate runs on 2026-12-24 (Windows PowerShell 5.1):

| Command | Exit | Result | Report |
|---|---|---|---|
| `sim/scripts/check.ps1 -Gate fast` | 0 | PASS (8 checks) | `sim/.artifacts/gates/fast.json` |
| `sim/scripts/check.ps1 -Gate task` | 0 | PASS (10 checks, clean build) | `sim/.artifacts/gates/task.json` |
| `sim/scripts/check.ps1 -Gate milestone` | 0 | PASS | archived at `sim/gates/p1-milestone.json` |

pytest: 18 tests pass (`test_policy.py` 9, `test_protocol.py` 3, `test_scheduler.py` 2, `test_host.py` 4).

## P0 exit evidence

| Exit criterion | Evidence | Result |
|---|---|---|
| Build exits 0 | `sim/scripts/build_brain.ps1 -Clean`: 27 translation units (2 unmodified robot sources + 21 vendored EZ-Template sources + `pros_mock.cpp` + `scheduler.cpp` + `sim_brain.cpp` + `ipc_socket.cpp`; duplicate basenames rejected) compiled with MSVC C++20 and linked. | PASS |
| Binary hash recorded | `sim/build/brain/sim_brain.sha256` written every build; `/Brepro` deterministic link; probe hash written alongside. | PASS |
| No changes outside `sim/` | `outside_sim` gate check: repository root contains only `sim/` and `.git`. | PASS |
| Comment policy | `comment_policy=ok` across authored C++/Python/PowerShell. | PASS |
| Config validity | `config_check=ok files=3`. | PASS |

## Environment (golden baseline)

- OS: Windows 11 Home 64-bit
- Compiler: MSVC Build Tools 2022, toolset 14.44.35207, `/std:c++20`, `/Brepro` deterministic link
- Python: 3.13.7 in `sim/.venv`: mujoco 4.2.0, build123d 0.15.0, trimesh 5.2.6, coacd 1.0.14, numpy 2.2.6, scipy 1.16.2, PyYAML 6.0.5, pytest 9.1.1
- Robot pin: `80eca52fdd3106940a4f0e40ef3005f880f16b24` in `sim/.cache/robot-src` (read-only; never edited)
- EZ-Template: v3.2.2 vendored unmodified at `sim/vendor/EZ-Template`

## Build staging

Documented in `sim/docs/VENDOR_PATCHES.md`. Three text substitutions are applied only to ignored copies under `sim/.cache/pros-include` and `sim/.cache/ez-build`: weak `lcd_print` and `lvgl_init` header stubs become `inline` (MSVC LNK2005), and EZ `case TURN ... TURN_TO_POINT:` becomes two labels (GNU case-range extension). Remaining compile warning: upstream `printf` format mismatch at `exit_conditions.cpp:399` only.

Known MSVC interactions (sim-authored code only): Winsock headers must never be included in the same translation unit as PROS headers (simple-name macros `UP/DOWN/LEFT/RIGHT/ERROR` collide with PROS enums) — hence `sim/brain/ipc_socket.cpp` isolates Winsock; `NOMINMAX` required before `windows.h`.

Incremental build cache: `sim/build/brain/inputs.sha256` hashes all brain sources and headers (including `sim/ipc`). The scheduler probe rebuilds whenever `sim/tests/sched_probe.cpp` changes (tracked by `sim/build/brain/sched_probe.key`) or after any full build; brain manifest no-op exits still refresh the probe when stale.

## Blockers / open risks

- Official Override field CAD link is behind Cloudflare (403 for plain HTTP). Not blocking P2A (Mini-Sandbox generated locally); `fetch_field_cad.ps1` will use browser-assisted download with checksum/manifest when available.
- Robot has no CAD or measured masses yet. Stand-in geometry and all physics values remain `assumed` in `sim/config/calibration.yaml` until measured in P2A/P2B.
- P1 world models only the drivetrain; lift/toggler motor positions and currents read as 0, and `goalRushRed`-style autons wait forever on optical hue until the P2 field model exists (deterministic, so gates are unaffected).

## Next actions (P2A)

1. Field model: walls, goal posts, red/blue optical zones near start tiles; optical hue/proximity from contact geometry.
2. Robot stand-in from build123d solids → MuJoCo bodies (inertia from CAD), DR4B lift + pneumatic claw passive grip + rear toggler bodies.
3. Anisotropic omni/traction tire friction; per-motor torque limits and 88 W total cap.
4. YAML provenance updates as geometry lands; extend `check_config.py` if schema grows.
