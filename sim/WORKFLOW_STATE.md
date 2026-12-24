# Workflow State

Last updated: 2026-12-24

## Current phase

**P2A-1 complete (mechanisms + field props + optical). P2A-2 in progress: tire contact pairs + corrected motor ratios landed; next Mini-Sandbox presets. P2B started in parallel: official field CAD staged.**

## P2A-1 exit evidence

| Exit criterion | Evidence | Result |
|---|---|---|
| Robot drives / slips / drifts plausibly | `sim/host/world.py` 6-wheel stand-in (build123d solids -> trimesh inertia): forward 1.29-1.36 m/s (physical free speed 1.44), reverse reaches the Toggle at x -0.36 after chassis clearance fix (box height 0.12 -> 0.08, `CHASSIS_HALF_H` derived from `robot_standin.CHASSIS_SIZE`). | PASS |
| Claw grips / releases Pins | Front-entry gripper: fixed jaw (arm-local x 0.36) + hinged finger, CLOSE=0.0 / OPEN=+1.2, kp 2.5 kd 0.06. Pin1 gripped at spawn, carried to 45 cm, released and dropped. `test_claw_grips_carries_and_releases_pin`. | PASS |
| Toggler flips a Toggle | Field paddle re-hinged as domino at its far bottom edge (z=0, was bottom-hinged at z 0.02 which jammed at -0.13 rad: far corner hit the mat). L2 -> port 2 push flips to -1.47 and frictionloss 0.25 holds it (-1.40 final). `test_toggler_flips_field_toggle`. | PASS |
| Lift stalls within limits | Lift hinge range 0..1.6 rad (`angle="radian"`), stall at limit with |current| <= 2.5 A cap (55 W/88 W power caps in `calibration.yaml`, kt rebaselined 0.021 -> 0.4). `test_lift_stalls_at_upper_limit_within_current_cap`. | PASS |
| Optical red / neutral | Front cone (cos 0.90, 0.6 m) reports hue 0 + proximity for red Pin; neutral 120 behind. Thresholds match robot `autons.cpp` (redDetected hue <= 20 / >= 340). `test_optical_reports_red_pin_in_cone_and_neutral_behind`. | PASS |
| Mass provenance | build123d solids -> trimesh mass properties -> MJCF `fullinertia`; masses verified in MJCF (`test_build123d_masses_match_mjcf_bodies`, `test_build123d_inertia_matches_mjcf_chassis`). | PASS |

pytest: 24 tests pass (`test_policy.py` 9, `test_protocol.py` 3, `test_scheduler.py` 2, `test_host.py` 4, `test_mechanisms.py` 6).

## P2A-2 work notes (in progress)

- Motor model corrected to ground truth from `subsystems.hpp`: every robot motor is 11 W (lift/toggle red cartridge, drive blue by free-speed math). PORT_RATIO now models the FULL motor->joint reduction (drive 60/36, lift 6x84/12, toggler 6) and kt 0.191 = 12 V / 600 rpm rotor base. Back-EMF now balances at the observed 1.45 m/s cruise; drive 0.637 m in 0.6 s verified. The planned 5.5 W motor class is dropped (no such motors on this robot). Brake-mode/velocity-PID deferred: back-EMF braking is already active at V=0, EZ-Template runs its own PID in the brain, and brake-mode distinctions would require a protocol v2.
- Anisotropic tires via explicit MuJoCo `<contact>` pairs (per-direction slide1/slide2 friction): 4 driven wheels at traction_longitudinal/traction_lateral mu, 2 idle (omni) wheels at omni mus, all from `calibration.yaml`. Verified: longitudinal shove rolls (0.061 m), lateral shove grips (0.013 m). `test_tire_pairs_use_calibration_mus` pins the wiring.

## P1 exit evidence

| Exit criterion | Evidence | Result |
|---|---|---|
| Deterministic scheduler | `sim/pros_mock/src/scheduler.cpp`: Win32 fibers, lifecycle task id 0, stable task-ID round-robin, park/yield/suspend, 100k dispatch budget per pump, wake promotion on `pump()`. Probe `sim/build/brain/sim_sched_probe.exe` passes 5 scenarios (`order`, `periodic`, `background`, `suspend` exit 0; `runaway` exit 3). | PASS |
| Binary IPC lock-step | `sim/ipc/protocol.{hpp,py}` v1 (Hello 16 / Welcome 16 / State 120 / Frame 688, little-endian packed, size-asserted both sides). Brain `sim/brain/sim_brain.cpp` + `ipc_socket.cpp`: Winsock client, TCP_NODELAY, HELLO/WELCOME validation, FRAMEâ†’applyâ†’pumpâ†’STATE loop, RUN_END/DONE exit 0, budget exit 3. | PASS |
| Fresh-process host | `sim/host/session.py`: ephemeral-port listener, spawns fresh `sim_brain.exe` per run, handshake, lock-step loop, MuJoCo world stepping to `next_wake_ms`, per-state JSONL command log. | PASS |
| Box robot on a plane | `sim/host/world.py`: 4-wheel box bot (ports 19/20 left reversed gain, 15/14 right), kt/I/R motor model with 55 W drivetrain cap, encoder ticks at 500/motor-shaft-rev, IMU heading (clockwise-positive, 0.15Â° seeded noise), neutral optical. Keyboard-driven drive verified: 0.77 m in 3 s at full stick. | PASS |
| Keyboard opcontrol | `run_session(inputs_fn=...)` / `--keyboard`: WASDâ†’left-Y/right-X, I/Kâ†’R1/R2 (lift), J/Lâ†’L1/L2 (claw/toggler). | PASS |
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

Known MSVC interactions (sim-authored code only): Winsock headers must never be included in the same translation unit as PROS headers (simple-name macros `UP/DOWN/LEFT/RIGHT/ERROR` collide with PROS enums) â€” hence `sim/brain/ipc_socket.cpp` isolates Winsock; `NOMINMAX` required before `windows.h`.

Incremental build cache: `sim/build/brain/inputs.sha256` hashes all brain sources and headers (including `sim/ipc`). The scheduler probe rebuilds whenever `sim/tests/sched_probe.cpp` changes (tracked by `sim/build/brain/sched_probe.key`) or after any full build; brain manifest no-op exits still refresh the probe when stale.

## Blockers / open risks

- Official Override field CAD: headless fetch blocked (Cloudflare 403 on vexrobotics.com / link.vex.com). Sources identified for browser-assisted download: `https://link.vex.com/docs/26-27/v5rc/field-cad` (official package redirect), per-element STEP on product pages `276-9250` (full field kit) and `276-9255` (pin + cup kit). Community STL fallbacks: Printables 1703561 (pin) / 1703592 (cup), Thingiverse 7343474 â€” verify against game manual Appendix A before use.
- Robot has no CAD or measured masses yet. Stand-in geometry and all physics values remain `assumed` in `sim/config/calibration.yaml` until measured in P2A/P2B.
- Field Toggle geometry is a stand-in (domino-hinged paddle); official CAD may replace it in P2B.

## Next actions (P2A-2)

1. Anisotropic omni/traction tire friction callback; slip/drift test.
2. Motor curves 11 W / 5.5 W + velocity PID + brake-mode modeling.
3. Mini-Sandbox preset polish (scenario configs). 
