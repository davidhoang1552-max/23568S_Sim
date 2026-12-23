# Workflow State

Last updated: 2026-12-23

## Current phase

**P0 complete. Next: P1 (deterministic scheduler, binary IPC, fresh-process host, box robot on a plane).**

## P0 exit evidence

| Exit criterion | Evidence | Result |
|---|---|---|
| Build exits 0 | `sim/scripts/build_brain.ps1 -Clean`: 25 translation units (2 unmodified robot sources + 21 vendored EZ-Template sources + `pros_mock.cpp` + `sim_brain.cpp`; duplicate basenames rejected) compiled with MSVC C++20 and linked. Full build 33.8 s; incremental no-op 4.4 s; single changed `.cpp` 6.8 s. | PASS |
| Binary hash recorded | `sim/build/brain/sim_brain.sha256` = `ee9d2a2f00e89c55046a3dc119dd1e57373661ef854b6a0c9009c5c91a248e9c`. Reproduced identically by three separate clean builds. `sim_brain.exe` prints `sim_brain p0` and exits 0. | PASS |
| No changes outside `sim/` | `sim/scripts/check.ps1 -Gate milestone` check `outside_sim`: repository root contains only `sim/` and `.git`; every `git status` path is under `sim/`. Pinned robot cache `git status --porcelain` is empty. | PASS |
| Comment policy | `check_comments.py` tokenizer passes on all authored C++/Python/PowerShell under `sim/` (`comment_policy=ok`); 9 policy/config tests pass. | PASS |
| Config validity | `check_config.py`: `config_check=ok files=3`; JSON/YAML parse, vendored EZ version matches lock (`3.2.2`). | PASS |

Gate runs on 2026-12-23 (Windows PowerShell 5.1, workdir repository root):

| Command | Exit | Result | Report |
|---|---|---|---|
| `sim/scripts/check.ps1 -Gate hygiene` | 0 | PASS (4 checks) | `sim/.artifacts/gates/hygiene.json` |
| `sim/scripts/check.ps1 -Gate fast` | 0 | PASS (7 checks, 12.4 s warm) | `sim/.artifacts/gates/fast.json` |
| `sim/scripts/check.ps1 -Gate task` | 0 | PASS (8 checks, 39.9 s, clean build) | `sim/.artifacts/gates/task.json` |
| `sim/scripts/check.ps1 -Gate milestone` | 0 | PASS (8 checks, 38.7 s) | archived at `sim/gates/p0-milestone.json` |

## Environment (golden baseline)

- OS: Windows 11 Home 64-bit
- Compiler: MSVC Build Tools 2022, toolset 14.44.35207, `/std:c++20`, `/Brepro` deterministic link
- Python: 3.13.7 in `sim/.venv`, pinned by `sim/requirements.txt`: mujoco 4.2.0, build123d 0.15.0, trimesh 5.2.6, coacd 1.0.14, numpy 2.2.6, scipy 1.16.2, PyYAML 6.0.5, pytest 9.1.1 (all import-verified)
- Robot pin: `80eca52fdd3106940a4f0e40ef3005f880f16b24` in `sim/.cache/robot-src` (read-only; never edited)
- EZ-Template: v3.2.2 vendored unmodified at `sim/vendor/EZ-Template`

## Build staging

Documented in `sim/docs/VENDOR_PATCHES.md`. Three text substitutions are applied only to ignored copies under `sim/.cache/pros-include` and `sim/.cache/ez-build`: weak `lcd_print` and `lvgl_init` header stubs become `inline` (MSVC LNK2005), and EZ `case TURN ... TURN_TO_POINT:` becomes two labels (GNU case-range extension). Remaining compile warning: upstream `printf` format mismatch at `exit_conditions.cpp:399` only.

Incremental build cache: `sim/build/brain/inputs.sha256` hashes all sources and headers. No input change skips compile; changed `.cpp` rebuilds only those objects; any header, new/removed source, flag, or link change triggers a full rebuild. A failed compile does not update the manifest.

## Blockers / open risks

- Official Override field CAD link is behind Cloudflare (403 for plain HTTP). Not blocking P0/P1; Mini-Sandbox is generated locally in P2A, and `fetch_field_cad.ps1` will use browser-assisted download with checksum/manifest when available.
- Robot has no CAD or measured masses yet. Stand-in geometry and all physics values remain `assumed` in `sim/config/calibration.yaml` until measured in P2A/P2B.

## Next actions (P1)

1. Replace P0 stub `pros::delay` with deterministic cooperative task scheduler: virtual time, stable task-ID order, park on delay, runaway step budget, autons exit cleanly without joining detached tasks.
2. Define versioned fixed-size binary IPC packet layout shared by C++ (`sim/ipc`) and Python (`sim/host`), localhost TCP with `TCP_NODELAY`.
3. Implement `sim/host/session.py` fresh-subprocess lifecycle and host lock-step loop; box robot on a plane with keyboard opcontrol.
4. Extend gates: scheduler unit tests, clean autonomous exit, three fresh runs with identical timestamps and motor commands.
