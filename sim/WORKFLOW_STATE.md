# Workflow State

Last updated: 2026-12-31

## Current phase

**P2B COMPLETE, P3 COMPLETE. Viewer (`6dc883b`), match rules (`6828bb6`), reporting + telemetry/replay + real-log compare (`9c91e6e`), and camera/HUD presets + keyboard/gamepad mapping delivered. VSim 2 surveyed observation-only (no code/assets copied). Full pytest 50 passed, 0 skipped; fast and task gates PASS. P3 exit gate met: all optional features have tests and do not affect physics (byte-identical autonomous command logs asserted with remapped controls and alternate camera/HUD).**

## P3 evidence (viewer + VSim 2-inspired match rules)

| Item | Evidence | Result |
|---|---|---|
| Live MuJoCo viewer (`6dc883b`) | `session.py --view` / `run_sim.ps1 -View` uses `mujoco.viewer.launch_passive` synced after each lock-step state; live demo goalRushRed on full_match exit 0; offscreen render test for both presets. | PASS |
| VSim 2 survey | https://vsim.robostem.org/override inspected observation-only via in-app browser (UI/behavior only; proprietary notice forbids copying/deobfuscation/RE, nothing extracted). Menu/settings/auton-creator/in-match HUD/auton & skills flows captured in session notes. | DONE (observation only) |
| Match rules (`host/match.py`, `calibration.yaml match:`) | Knobs mirroring the VSim setup menu: `enabled` (default false preserves legacy single-phase sessions), `autonomous_enabled`, `auton_ms` 15000, `driver_ms` 105000, `infinite_time`, `heading_offset_deg`. `build_schedule` produces disabled/autonomous/driver phases with duration cap or infinite tail; `session.py` drives FRAME_DISABLED/AUTONOMOUS flags and RUN_END from the schedule, logs `phase` per state, returns `match` + `schedule` summaries; `World.heading_offset_deg` offsets only reported IMU heading/yaw (pose/physics unchanged, asserted in test). CLI: `--match`, `--no-autonomous-period`, `--auton-ms`, `--driver-ms`, `--infinite-time`, `--heading-offset-deg`; `run_sim.ps1` equivalents. `test_match.py` 5 tests; smoke `run_sim.ps1 -Match -NoAutonPeriod -HeadingOffsetDeg 15 -DurationMs 500` exit 0, log phase=driver. | PASS |
| Reporting (`host/report.py`, `scripts/report_runs.ps1`) | Parallel log summarization (ThreadPoolExecutor, sorted deterministic output) of states, phases, max |mV|, active ports, ADI changes, active fraction; skips `*.telemetry.jsonl`/`*.real.jsonl` directory scans; JSON and Markdown export. `test_report_summarizes_logs_in_parallel_and_skips_telemetry`. | PASS |
| Telemetry + replay (`host/telemetry.py`, `scripts/replay_run.ps1`) | `session.py --telemetry <path>` / `run_sim.ps1 -Telemetry` records pose, chassis, joints, sensors, motors, inputs, command per state; legacy `--log` format unchanged. `World.robot_pose`/`robot_joints`/`apply_robot_state`; replay applies poses/joints to a fresh World with optional stride/speed/viewer. `test_telemetry_record_roundtrip_and_replay_pose`, `test_replay_records_applies_frames_and_validates_stride`, `test_session_telemetry_logging_and_replay`. Smoke: 300 ms session telemetry 30 records; replay stride 5 applied 7; exit 0. | PASS |
| Real-log compare (`host/compare.py`, `scripts/compare_logs.ps1`) | JSONL import (flat or nested sensors/pose/motors/motor_pos) paired to nearest sim sample within `max_dt_ms`; wrapped differences for heading/yaw/hue; configurable tolerances, non-blocking until verified baseline; non-zero exit on tolerance failure. `test_compare_identical_wrap_and_tolerance_cli`; smoke telemetry-vs-self 30 samples, all metrics PASS, exit 0. | PASS |
| Camera presets + HUD (`host/view.py`) | `field`/`top`/`robot`/`free` presets apply to `MjvCamera` and render offscreen; HUD shows phase, auton, time, pose, heading, optical hue/proximity, ADI, max mV, active ports. Viewer keys `1`-`4`/`C` switch camera, `H` toggles HUD. Config `view:` in `calibration.yaml`; CLI `--camera`, `--no-hud` / `run_sim.ps1 -Camera`, `-NoHud`. `test_camera_presets_apply_and_render`, `test_hud_lines_overlay_texts_and_viewer_state`. | PASS |
| Keyboard/gamepad mapping (`host/controls.py`) | `controls:` block in `calibration.yaml` (defaults preserve WASD + I/J/K/L); `--controls` override YAML; `--gamepad` optional Windows joystick reader with deadzone/axis-invert/button mapping and graceful no-device zero reading. `controls.py` CLI validates and reports availability (exit 0, no device). `test_keyboard_mapping_remap_and_validation`, `test_gamepad_mapping_and_reader_graceful`, `test_view_and_controls_settings_do_not_change_physics` (byte-identical autonomous logs). Smoke `run_sim.ps1 -DurationMs 300 -Controls ... -Camera top -NoHud` exit 0, 30 states. | PASS |
| Gates (2026-12-31, after P3 view/controls) | `sim\scripts\check.ps1 -Gate fast` exit 0 PASS (8 checks); `sim\scripts\check.ps1 -Gate task` exit 0 PASS (9 checks incl. clean build, binary hash `8ff19407c41b60b691798e77d0b5d16b93611c4ea1ca3fdbe8792f08b1020b7d`, determinism 3x5000 ms identical); reports in `sim/.artifacts/gates/fast.json`, `task.json`. Full pytest `sim\.venv\Scripts\python.exe -X utf8 -m pytest sim\tests -q -p no:cacheprovider` -> 50 passed, 0 skipped. | PASS |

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

## P2A-2 exit evidence

| Exit criterion | Evidence | Result |
|---|---|---|
| Mini-Sandbox presets | `field_build.FieldSpec` + `resolve_preset`: `fast_dev` (3 Pins, 3 Cups, 1 Goal, 1 Toggle) default from `calibration.yaml field.preset`; `full_match` raises `NotImplementedError` until P2B; unknown names raise `ValueError`. Cups are 8-segment convex-wall compounds (mass 0.05 kg each, 9 geoms: base + 8 walls); cup1/cup2 red at (0.62,±0.16), cup3 gray at (0.78,0). `test_field_preset_resolution_and_counts`, `test_fast_dev_cups_present_with_ring_geometry_and_mass`. | PASS |
| Optical vs new field | pin1 nearest in cone: hue 0, proximity 115; pin1 moved behind: cups still red (proximity 63, farther); pin1+cup1+cup2 moved behind: gray cup3 stays in cone but reads neutral 120 / 0. `test_optical_reports_red_pin_in_cone_and_neutral_behind` updated for the red-cup layout. | PASS |
| Slip / drift (anisotropic tires) | No-motor shove 0.5 m/s: longitudinal rolls 0.0463 m @200 ms (front traction wheel 2.47 rad/s), 0.0606 m @800 ms, back-EMF brakes to 0.0016 m/s; lateral slides 0.0134 m @200 ms then grips (0 velocity, wheels ~0 rad/s); longitudinal/lateral ratio 4.5x. `test_anisotropic_tires_roll_longitudinally_and_grip_laterally`. | PASS |
| Motor curves (11 W only) | `subsystems.hpp` shows every motor 11 W (red cartridges lift/toggle); no 5.5 W motors exist, so only the 11 W curve applies (kt 0.191 rotor-side, full reductions in `world.py`). Brake-mode/velocity-PID deferred (back-EMF braking active at V=0; EZ-Template runs its own PID; needs protocol v2). `docs/CALIBRATION.md` updated. | PASS (scoped) |
| Auton selection protocol | Disabled-phase D-pad pulses: `selection_mask` pulses DIGITAL_RIGHT (bit 13) 60 ms every 120 ms from 2800 ms, one pulse per index; disabled phase lasts `2800 + index*120 + 200` ms, `run_end` delayed to match; `--preset`/`--auton` validated before spawn (no brain process on bad input). `test_auton_index_and_selection_pulses`, `test_session_rejects_unknown_auton_and_preset_mismatch`, `test_auton_selection_delays_autonomous_run_end` (skips without brain). | PASS |
| Script plumbing | `run_sim.ps1 -Preset fast_dev -Auton goalRushRedV2` (matches AGENTS.md usage; `$Args` renamed `$SessionArgs`); `check.ps1 Invoke-Session` accepts optional `-Preset`. | PASS |

pytest (2026-12-28, Windows PowerShell, Python 3.13.18 venv): `sim\.venv\Scripts\python.exe -m pytest sim\tests -q -p no:cacheprovider` -> 23 passed, 8 skipped (brain-dependent; no MSVC Build Tools on this machine). `test_scheduler.py` `import pytest` fix included.

Policy checks: `comment_policy=ok`, `config_check=ok files=3`.

## P2B-1 exit evidence (field STEP inventory)

| Exit criterion | Evidence | Result |
|---|---|---|
| STEP instance inventory | `sim/tools/field_cad/inspect_step.py` parses PRODUCT / PRODUCT_DEFINITION / PRODUCT_DEFINITION_FORMATION / NEXT_ASSEMBLY_USAGE_OCCURRENCE of the staged 276-9250 full-field STEP (131.9 MB, AP214, SolidWorks 2024). 92 products, 562 placed instances. Output snapshot: `sim/assets/field-cad/INVENTORY.yaml`. | PASS |
| Counts reconcile with game manual | Game manual v2.2 Appendix A + 276-9250 kit contents: 56 Cups (`276-9250-81x` x56), 63 Pins (`276-9250-80x_*` 20+20+19+4), 9 Goals (`276-9250-840_*` = 5 neutral + 2 red + 2 blue), 4 Toggles (`276-9250-830_831` x2 + `830_832` x2). `reconciles=ok`. `test_field_cad.py` (synthetic STEP) pins the parser. | PASS |

pytest: `test_field_cad.py` 2 passed; full suite 25 passed, 8 skipped. `comment_policy=ok`.

Manual element specs for P2B-2 (Appendix A): Cup h 164.5 mm, top Ø80.2, mid Ø59; Pin h 165 mm, hex Ø76.8 outer / Ø35.6 bore; Goal octagonal R81.9, central bore Ø71.3, h 82.5 (short) / 146.5 / 222.7 (tall); Toggle 51.6 x 30.2 mm plate. Field 12 ft x 12 ft mat.

## P2B-2 exit evidence (full_match preset)

| Exit criterion | Evidence | Result |
|---|---|---|
| Exact part counts | `field_build._full_match_spec` places 56 Cups (8-segment convex compounds, Appendix A dims h 164.5 mm / top Ø80.2), 63 Pins (h 165 mm), 9 Goals (3x3 grid: 2 red + 2 blue + 5 neutral incl. 1 tall), 4 Toggles (static). `World(preset="full_match")` builds 143 bodies / 592 geoms. `test_full_match_builds_with_exact_counts` asserts 56/63/9/4 body counts. | PASS |
| Stable world | 2 s settle: all positions finite, cups rest at z 0.0002, pins stand at z 0.0825 (upright). No NaN/explosion. | PASS |
| Optical on full_match | Spawn reads red (proximity 42, red pin ahead in cone); robot moved to (0.45, 0.95) reads red goal at proximity 215. Red-zone pins/cups + red goals carry RED_HUE; blue/neutral are neutral. | PASS |
| Layout provenance | Documented as assumed in `docs/ASSUMPTIONS.md`: staged STEP has no per-instance placement transforms (all 562 NAUOs lack location args; only ~62 unique solids / 52 shape reps), so exact positions await deeper CAD extraction or the manual layout drawings. | PASS (assumed) |

pytest: full suite 26 passed, 8 skipped. `comment_policy=ok`.

## P2B tooling + hygiene (2026-12-28)

| Item | Evidence | Result |
|---|---|---|
| `.opencode/` removed from repo root | Moved to `C:\Users\david\AppData\Local\Temp\opencode\opencode-root-backup\.opencode` (user-approved); root now holds only `.git` + `sim`. | DONE |
| Hygiene gate | `check.ps1 -Gate hygiene`: robot_pin, outside_sim, comment_policy, config_check all PASS; report `sim/.artifacts/gates/hygiene.json`. | PASS |
| `run_all_autons.ps1` | Iterates the 8 autons via `session.py --auton --preset --duration-ms --log`; defaults `-Preset full_match -DurationMs 15000`. Fails cleanly with a build_brain/MSVC message when `sim_brain.exe` is absent (verified, exit 1). Untested end-to-end until the brain builds. | WRITTEN |
| `generate_assets.ps1` + `tools/assets/generate.py` | Regenerates the robot mass-property snapshot to `sim/.cache/assets/robot_properties.json` (build123d -> trimesh) and validates both preset counts. Runs Python-only: exit 0, `fast_dev` 3/3/1/1 and `full_match` 56/63/9/4 confirmed, JSON written. UTF-8 stdout guard added for the non-ASCII workspace path. | PASS |

## P2B-3 exit evidence (brain build + all-eight-auton validation)

| Exit criterion | Evidence | Result |
|---|---|---|
| Brain compiles | MSVC Build Tools 17.14.38010.16 installed (winget + `setup.exe modify --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended`, user-approved UAC; toolset 14.44). `build_brain.ps1` rewritten to import the vcvars environment into PowerShell and invoke `cl.exe`/`link.exe` directly (per-file compile with explicit `/Fo<obj>`, `/Brepro` link): the old ASCII-encoded `.cmd` intermediary corrupted the non-ASCII OneDrive workspace path (`Tài liệu` -> `T?i li?u`). 27/27 TUs compile; incremental manifest now UTF-8 (ASCII rule lines previously forced a spurious full rebuild every run). | PASS |
| All eight autons on full_match (15 s cap) | `run_all_autons.ps1 -Preset full_match -DurationMs 15000`, one session per auton, all brain_exit=0: goalRushRed run_end@18000; goalRushRedV2 done@11110; goalRushBlue done@13800; goalRushBlueV2 exit 0; programming_skills done@8520; rushRedStraightV2 completed (90864 B log); rushBlueStraight run_end@18720; rushBlueStraightV2 run_end@18840. Logs in `sim/.artifacts/runs/auton_*.jsonl`. 3 routines finish, 5 hit the timeout cleanly. | PASS |
| Host robustness | `session.py`: brain stdout now drained by a daemon thread (a verbose auton filled the pipe, blocking the brain mid-printf and freezing both processes at 0 CPU), plus 30 s timeouts on accept/handshake/recv so failures surface as errors. Diagnosed from frozen-process signatures during the first validation attempts; earlier "hangs" were mostly parallel automation-spawned sessions contending (automation deleted after its build-kickstart job was done). | PASS |
| Gates with compiled brain | `check.ps1 -Gate fast` PASS (8 checks); `check.ps1 -Gate task` PASS (10 checks: build_brain_clean, binary_hash sha256=8ff19407c41b60b691798e77d0b5d16b93611c4ea1ca3fdbe8792f08b1020b7d, brain_determinism 3x5000 ms identical, background_tasks_exit, unit_tests). Reports in `sim/.artifacts/gates/`. | PASS |
| Full pytest | 34 passed, 0 skipped — first run with the brain built, so every previously skipped brain-dependent test executes. | PASS |

**P2B exit criteria (PLAN.md): full preset validates with exact part counts + all eight routines start and finish or hit the 15 s timeout cleanly. BOTH MET.**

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
- Python: 3.13.18 in `sim/.venv`: mujoco 4.2.0, build123d 0.15.0, trimesh 5.2.6, coacd 1.0.14, numpy 2.2.6, scipy 1.16.2, PyYAML 6.0.5, pytest 9.1.1
- Robot pin: `80eca52fdd3106940a4f0e40ef3005f880f16b24` in `sim/.cache/robot-src` (read-only; never edited)
- EZ-Template: v3.2.2 vendored unmodified at `sim/vendor/EZ-Template`

## Build staging

Documented in `sim/docs/VENDOR_PATCHES.md`. Three text substitutions are applied only to ignored copies under `sim/.cache/pros-include` and `sim/.cache/ez-build`: weak `lcd_print` and `lvgl_init` header stubs become `inline` (MSVC LNK2005), and EZ `case TURN ... TURN_TO_POINT:` becomes two labels (GNU case-range extension). Remaining compile warning: upstream `printf` format mismatch at `exit_conditions.cpp:399` only.

Known MSVC interactions (sim-authored code only): Winsock headers must never be included in the same translation unit as PROS headers (simple-name macros `UP/DOWN/LEFT/RIGHT/ERROR` collide with PROS enums) â€” hence `sim/brain/ipc_socket.cpp` isolates Winsock; `NOMINMAX` required before `windows.h`.

Incremental build cache: `sim/build/brain/inputs.sha256` hashes all brain sources and headers (including `sim/ipc`). The scheduler probe rebuilds whenever `sim/tests/sched_probe.cpp` changes (tracked by `sim/build/brain/sched_probe.key`) or after any full build; brain manifest no-op exits still refresh the probe when stale.

## Blockers / open risks

- No open blockers. MSVC Build Tools 17.14 installed and proven by the fast/task gates; `.opencode/` moved out of the repo root (backup at `C:\Users\david\AppData\Local\Temp\opencode\opencode-root-backup\.opencode`); `full_match` built and validated.
- Robot has no CAD or measured masses yet. Stand-in geometry and all physics values remain `assumed` in `sim/config/calibration.yaml` until measured.
- `full_match` layout (cup/pin zones, 3x3 goal grid, diagonal toggles) is an assumed approximation: the staged field STEP carries no per-instance placement transforms (see `docs/ASSUMPTIONS.md`). Auton trajectories on `full_match` are therefore indicative, not match-accurate.
- Field Toggle geometry is a stand-in (static boxes in `full_match`; domino-hinged paddle in `fast_dev`); official CAD may replace it.
- Auton outcomes are physics-quality sensitive: sessions where the robot plows through cups/pins run ~10x slower in wall time than free-driving sessions (contact count), which matters only for interactive use, not determinism.

## Next actions (P2B complete -> P3 optional)

1. P2B is closed: exact part counts validated, all eight autons validated on `full_match`, fast + task gates PASS, evidence recorded and committed.
2. P3 (optional, per PLAN.md): parallel reporting, real-log import/compare, visual polish, gamepad mapping.
3. Fidelity follow-ups (optional): extract real per-instance placements from the field STEP geometry or the manual layout drawings to replace the assumed `full_match` layout; replace stand-in Toggle/goal geometry with CAD-derived convex meshes; measure real robot masses to replace `assumed` values.
3. P2B-3: validate all eight autons on `full_match` (start + finish or clean 15 s timeout) once the brain builds; add `run_all_autons.ps1` and `generate_assets.ps1` referenced by AGENTS.md.
4. Optional fidelity follow-up: extract real per-instance placements from the field STEP geometry (shape-representation chain) or the manual's layout drawings to replace the assumed `full_match` layout; refine Toggle/goal geometry from CAD (convex decomposition) if match-accuracy demands it.
