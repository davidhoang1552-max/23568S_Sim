# Vendor and Header Staging Patches

The simulator never edits the pinned robot checkout (`sim/.cache/robot-src/`) or the vendored EZ-Template tree (`sim/vendor/EZ-Template/`). Each `sim/scripts/build_brain.ps1` run copies the inputs into ignored staging directories under `sim/.cache/` and applies exactly the two text substitutions below. Nothing else in the copies is changed.

| # | Upstream source | Staged copy | Original text | Staged text | Why |
|---|---|---|---|---|---|
| 1 | `sim/.cache/robot-src/include/pros/llemu.h` | `sim/.cache/pros-include/pros/llemu.h` | `bool __attribute__((weak)) lcd_print(int16_t line, const char* fmt, ...)  {` | `inline bool lcd_print(int16_t line, const char* fmt, ...)  {` | MSVC ignores GNU weak linkage on functions defined in headers, so every translation unit that includes `api.h` emitted a strong definition and the link failed with LNK2005. `inline` keeps a single definition per binary, and `sim/pros_mock/src/pros_mock.cpp` already supplies the runtime symbol. |
| 2 | `sim/.cache/robot-src/include/pros/screen.hpp` | `sim/.cache/pros-include/pros/screen.hpp` | `extern __attribute__((weak)) void lvgl_init() {}` | `inline void lvgl_init() {}` | Same LNK2005 duplicate-definition failure for the weak header stub. |
| 3 | `sim/vendor/EZ-Template/src/EZ-Template/drive/pid_tasks.cpp` | `sim/.cache/ez-build/src/EZ-Template/drive/pid_tasks.cpp` | `case TURN ... TURN_TO_POINT:` | `case TURN:` followed by `case TURN_TO_POINT:` | GNU case ranges are a GCC extension rejected by MSVC C++20 (C2059/C2196). Splitting into two labels is semantically identical for the two enum values used. |

`build_brain.ps1` verifies each original pattern exists before replacing and verifies each replacement is present afterwards, so a changed upstream pin fails the build instead of silently dropping a patch. All other compatibility behavior is supplied from outside the upstream trees:

- `sim/pros_mock/include/msvc_compat.h` is force-included (`/FI`) to define `_USE_MATH_DEFINES`, pull in `<cmath>`, and neutralize the remaining `__attribute__` uses for MSVC.
- `sim/pros_mock/include/bits/stdc++.h` provides the GCC-only aggregate header that EZ-Template includes; it includes only standard C++ headers.
- `sim/pros_mock/src/pros_mock.cpp` implements the PROS symbols referenced by the robot and EZ-Template against the real pinned PROS headers. Unresolved-symbol baseline before mocks: `sim/.cache/probe/unresolved_clean.txt` (153 symbols). After mocks, the link has zero unresolved symbols.
- Compiler warnings that remain are upstream only: one `printf` format warning (`%i` with `uint64_t`) at `ez-build/src/EZ-Template/drive/exit_conditions.cpp:399`.
