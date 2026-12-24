from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Tuple

MAGIC = 0x314D4953
VERSION = 1
KIND_HELLO = 1
KIND_WELCOME = 2
KIND_STATE = 3
KIND_FRAME = 4
STATE_DONE = 1 << 0
FRAME_RUN_END = 1 << 0
FRAME_CONNECTED = 1 << 1
FRAME_DISABLED = 1 << 2
FRAME_AUTONOMOUS = 1 << 3
PORTS = 22
ADI_PORTS = 8
ANALOG_CHANNELS = 4

_HELLO = struct.Struct("<IHHII")
_WELCOME = struct.Struct("<IHHII")
_STATE = struct.Struct("<IHHIIIII22iI")
_FRAME = struct.Struct("<IHHIIII4i22d22d22d5d3d3d3diI")

HELLO_SIZE = _HELLO.size
WELCOME_SIZE = _WELCOME.size
STATE_SIZE = _STATE.size
FRAME_SIZE = _FRAME.size

assert HELLO_SIZE == 16
assert WELCOME_SIZE == 16
assert STATE_SIZE == 120
assert FRAME_SIZE == 688


@dataclass(frozen=True)
class Hello:
    magic: int = MAGIC
    version: int = VERSION
    kind: int = KIND_HELLO
    state_size: int = STATE_SIZE
    frame_size: int = FRAME_SIZE

    def pack(self) -> bytes:
        return _HELLO.pack(self.magic, self.version, self.kind, self.state_size, self.frame_size)

    @staticmethod
    def unpack(data: bytes) -> "Hello":
        return Hello(*_HELLO.unpack(data))


@dataclass(frozen=True)
class Welcome:
    magic: int = MAGIC
    version: int = VERSION
    kind: int = KIND_WELCOME
    status: int = 0
    reserved: int = 0

    def pack(self) -> bytes:
        return _WELCOME.pack(self.magic, self.version, self.kind, self.status, self.reserved)

    @staticmethod
    def unpack(data: bytes) -> "Welcome":
        return Welcome(*_WELCOME.unpack(data))


@dataclass(frozen=True)
class State:
    seq: int
    time_ms: int
    next_wake_ms: int
    flags: int
    motor_mv: Tuple[int, ...]
    adi_out: int = 0
    magic: int = MAGIC
    version: int = VERSION
    kind: int = KIND_STATE
    reserved: int = 0

    def pack(self) -> bytes:
        return _STATE.pack(
            self.magic,
            self.version,
            self.kind,
            self.seq,
            self.time_ms,
            self.next_wake_ms,
            self.flags,
            self.reserved,
            *self.motor_mv,
            self.adi_out,
        )

    @staticmethod
    def unpack(data: bytes) -> "State":
        fields = _STATE.unpack(data)
        return State(
            magic=fields[0],
            version=fields[1],
            kind=fields[2],
            seq=fields[3],
            time_ms=fields[4],
            next_wake_ms=fields[5],
            flags=fields[6],
            reserved=fields[7],
            motor_mv=tuple(fields[8:8 + PORTS]),
            adi_out=fields[8 + PORTS],
        )


@dataclass(frozen=True)
class Frame:
    seq: int
    time_ms: int
    flags: int
    digital_mask: int
    analog: Tuple[int, ...]
    motor_pos: Tuple[float, ...]
    motor_vel: Tuple[float, ...]
    motor_current: Tuple[float, ...]
    imu_rotation_deg: float
    imu_heading_deg: float
    imu_pitch_deg: float
    imu_roll_deg: float
    imu_yaw_deg: float
    imu_accel: Tuple[float, float, float]
    imu_gyro: Tuple[float, float, float]
    optical_hue: float
    optical_saturation: float
    optical_brightness: float
    optical_proximity: int
    reserved: int = 0
    magic: int = MAGIC
    version: int = VERSION
    kind: int = KIND_FRAME

    def pack(self) -> bytes:
        return _FRAME.pack(
            self.magic,
            self.version,
            self.kind,
            self.seq,
            self.time_ms,
            self.flags,
            self.digital_mask,
            *self.analog,
            *self.motor_pos,
            *self.motor_vel,
            *self.motor_current,
            self.imu_rotation_deg,
            self.imu_heading_deg,
            self.imu_pitch_deg,
            self.imu_roll_deg,
            self.imu_yaw_deg,
            *self.imu_accel,
            *self.imu_gyro,
            self.optical_hue,
            self.optical_saturation,
            self.optical_brightness,
            self.optical_proximity,
            self.reserved,
        )

    @staticmethod
    def unpack(data: bytes) -> "Frame":
        f = _FRAME.unpack(data)
        idx = 0
        magic, version, kind, seq, time_ms, flags, digital_mask = f[:7]
        idx = 7
        analog = tuple(f[idx:idx + 4])
        idx += 4
        motor_pos = tuple(f[idx:idx + PORTS])
        idx += PORTS
        motor_vel = tuple(f[idx:idx + PORTS])
        idx += PORTS
        motor_current = tuple(f[idx:idx + PORTS])
        idx += PORTS
        imu_rotation_deg, imu_heading_deg, imu_pitch_deg, imu_roll_deg, imu_yaw_deg = f[idx:idx + 5]
        idx += 5
        imu_accel = tuple(f[idx:idx + 3])
        idx += 3
        imu_gyro = tuple(f[idx:idx + 3])
        idx += 3
        optical_hue, optical_saturation, optical_brightness = f[idx:idx + 3]
        idx += 3
        optical_proximity = f[idx]
        idx += 1
        reserved = f[idx]
        return Frame(
            magic=magic,
            version=version,
            kind=kind,
            seq=seq,
            time_ms=time_ms,
            flags=flags,
            digital_mask=digital_mask,
            analog=analog,
            motor_pos=motor_pos,
            motor_vel=motor_vel,
            motor_current=motor_current,
            imu_rotation_deg=imu_rotation_deg,
            imu_heading_deg=imu_heading_deg,
            imu_pitch_deg=imu_pitch_deg,
            imu_roll_deg=imu_roll_deg,
            imu_yaw_deg=imu_yaw_deg,
            imu_accel=imu_accel,
            imu_gyro=imu_gyro,
            optical_hue=optical_hue,
            optical_saturation=optical_saturation,
            optical_brightness=optical_brightness,
            optical_proximity=optical_proximity,
            reserved=reserved,
        )
