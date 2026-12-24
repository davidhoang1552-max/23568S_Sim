import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from ipc import protocol


def test_state_roundtrip():
    state = protocol.State(
        seq=7,
        time_ms=1234,
        next_wake_ms=99999,
        flags=protocol.STATE_DONE,
        motor_mv=tuple(range(-12000, 12000, 1091)),
        adi_out=0b10101010,
    )
    assert len(state.motor_mv) == protocol.PORTS
    data = state.pack()
    assert len(data) == protocol.STATE_SIZE
    decoded = protocol.State.unpack(data)
    assert decoded.seq == state.seq
    assert decoded.time_ms == state.time_ms
    assert decoded.next_wake_ms == state.next_wake_ms
    assert decoded.flags == state.flags
    assert decoded.motor_mv == state.motor_mv
    assert decoded.adi_out == state.adi_out
    assert decoded.magic == protocol.MAGIC
    assert decoded.kind == protocol.KIND_STATE


def test_frame_roundtrip():
    frame = protocol.Frame(
        seq=3,
        time_ms=42,
        flags=protocol.FRAME_AUTONOMOUS | protocol.FRAME_CONNECTED,
        digital_mask=(1 << 17) | (1 << 6),
        analog=(-127, 0, 64, 127),
        motor_pos=tuple(float(i) * 1.5 for i in range(protocol.PORTS)),
        motor_vel=tuple(float(i) for i in range(protocol.PORTS)),
        motor_current=tuple(float(i) * 2 for i in range(protocol.PORTS)),
        imu_rotation_deg=359.5,
        imu_heading_deg=12.25,
        imu_pitch_deg=0.5,
        imu_roll_deg=-0.5,
        imu_yaw_deg=180.0,
        imu_accel=(0.1, 0.2, 9.8),
        imu_gyro=(1.0, -1.0, 0.0),
        optical_hue=359.0,
        optical_saturation=0.75,
        optical_brightness=0.5,
        optical_proximity=200,
    )
    data = frame.pack()
    assert len(data) == protocol.FRAME_SIZE
    decoded = protocol.Frame.unpack(data)
    assert decoded.seq == frame.seq
    assert decoded.time_ms == frame.time_ms
    assert decoded.flags == frame.flags
    assert decoded.digital_mask == frame.digital_mask
    assert decoded.analog == frame.analog
    assert decoded.motor_pos == frame.motor_pos
    assert decoded.motor_vel == frame.motor_vel
    assert decoded.motor_current == frame.motor_current
    assert decoded.imu_rotation_deg == frame.imu_rotation_deg
    assert decoded.optical_hue == frame.optical_hue
    assert decoded.optical_proximity == frame.optical_proximity


def test_hello_welcome_sizes_match_cpp():
    assert protocol.HELLO_SIZE == 16
    assert protocol.WELCOME_SIZE == 16
    assert protocol.STATE_SIZE == 120
    assert protocol.FRAME_SIZE == 688
