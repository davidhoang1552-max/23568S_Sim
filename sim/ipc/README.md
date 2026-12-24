# Simulator IPC protocol v1

Little-endian, packed, fixed-size packets over localhost TCP with `TCP_NODELAY`.
Sizes are enforced in C++ (`static_assert`) and Python (`struct.Struct`).

| Packet | Direction | Size | Kind |
|---|---|---:|---:|
| `Hello` | brain to host | 16 | 1 |
| `Welcome` | host to brain | 16 | 2 |
| `State` | brain to host | 120 | 3 |
| `Frame` | host to brain | 688 | 4 |

Magic is `0x314D4953` (`SIM1` in little-endian bytes). Version is 1.

## Exchange

1. Brain connects to the host's listening port and sends `Hello`.
2. Host validates magic, version, kind, and struct sizes, then sends `Welcome`.
3. Host sends the initial `Frame` (`seq=0`, `time_ms=0`).
4. Brain runs every ready task at the current virtual time until all remaining tasks are parked, then sends `State` with `seq`, `time_ms`, `next_wake_ms`, flags, motor commands, and ADI outputs.
5. Host applies motor commands, advances MuJoCo to `next_wake_ms`, samples sensors, and sends the next `Frame` with `time_ms=next_wake_ms`.
6. Brain resumes tasks whose wake time is due, repeating step 4.
7. `State.flags & 1` means the lifecycle task returned (`autonomous()` returned); the host stops without sending another frame and the brain exits 0.
8. `Frame.flags & 1` means host run end (duration limit or window closed); the brain exits 0 without sending another state.

## State fields

- `seq`: state counter starting at 0.
- `time_ms`: scheduler virtual time when the state was produced.
- `next_wake_ms`: earliest wake time among parked tasks.
- `flags`: bit 0 `DONE`.
- `reserved`: zero.
- `motor_mv[0..21]`: commanded port voltage in millivolts, index by smart port 1..21, slot 0 unused, raw port orientation after reversal handling.
- `adi_out`: bits 0..7 for ADI output letters A..H.

## Frame fields

- `seq`: frame counter, 0 for initial frame, then one per received `State`.
- `time_ms`: host physics time.
- `flags`: bit 0 `RUN_END`; bit 1 `CONNECTED`; bit 2 `DISABLED`; bit 3 `AUTONOMOUS`.
- `digital_mask`: controller master digital buttons indexed by `controller_digital_e_t`.
- `analog[0..3]`: left X, left Y, right X, right Y in -127..127.
- `motor_pos`, `motor_vel`, `motor_current`: raw port-orientation encoder ticks (500 per motor-shaft revolution), RPM, mA for ports 1..21.
- `imu_rotation_deg`, `imu_heading_deg`, `imu_pitch_deg`, `imu_roll_deg`, `imu_yaw_deg`, `imu_accel[3]`, `imu_gyro[3]`.
- `optical_hue` (degrees), `optical_saturation`, `optical_brightness`, `optical_proximity`.
- `reserved`: zero.
