"""Lock-step host: drives sim_brain over the binary IPC protocol.

Each round: send a Frame, let the brain pump its scheduler, receive a State,
advance the MuJoCo world to the state's next wake time, sample sensors.
"""
from __future__ import annotations

import argparse
import json
import socket
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ipc import protocol
from host.world import World

NO_WAKE = 0xFFFFFFFF

KEY_DIGITAL = {
    "j": 1 << 6,
    "l": 1 << 7,
    "i": 1 << 8,
    "k": 1 << 9,
}

KEY_ANALOG = {
    "w": (0, 127),
    "s": (0, -127),
    "a": (2, -127),
    "d": (2, 127),
}


def recv_exact(conn: socket.socket, size: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < size:
        chunk = conn.recv(size - len(chunks))
        if not chunk:
            raise ConnectionError("brain closed the connection")
        chunks.extend(chunk)
    return bytes(chunks)


def keyboard_inputs() -> tuple[int, tuple[int, int, int, int]]:
    import msvcrt

    digital = 0
    analog = [0, 0, 0, 0]
    while msvcrt.kbhit():
        key = msvcrt.getwch().lower()
        if key == "\x1b":
            raise KeyboardInterrupt
        digital |= KEY_DIGITAL.get(key, 0)
        if key in KEY_ANALOG:
            channel, value = KEY_ANALOG[key]
            analog[channel] = value
    return digital, tuple(analog)


def run_session(
    brain_exe: str,
    autonomous: bool = False,
    duration_ms: int = 3000,
    log_path: Path | None = None,
    keyboard: bool = False,
    max_states: int = 200000,
    inputs_fn=None,
    world: World | None = None,
) -> dict:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]
    brain = subprocess.Popen(
        [brain_exe, "--port", str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        conn, _ = server.accept()
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        hello = protocol.Hello.unpack(recv_exact(conn, protocol.HELLO_SIZE))
        if hello.magic != protocol.MAGIC or hello.version != protocol.VERSION or hello.kind != protocol.KIND_HELLO:
            raise ValueError(f"bad hello from brain: {hello}")
        if hello.state_size != protocol.STATE_SIZE or hello.frame_size != protocol.FRAME_SIZE:
            raise ValueError("size mismatch with brain")
        conn.sendall(protocol.Welcome().pack())

        world = world if world is not None else World()
        base_flags = (protocol.FRAME_CONNECTED | protocol.FRAME_AUTONOMOUS) if autonomous else 0
        seq = 0
        now_ms = 0
        states = 0
        end_reason = None
        log_file = log_path.open("w", encoding="ascii") if log_path else None
        try:
            while True:
                flags = base_flags
                if now_ms >= duration_ms:
                    flags |= protocol.FRAME_RUN_END
                if inputs_fn is not None:
                    digital_mask, analog = inputs_fn(seq, now_ms)
                elif keyboard:
                    digital_mask, analog = keyboard_inputs()
                else:
                    digital_mask, analog = 0, (0, 0, 0, 0)
                sensors = world.sample_frame()
                frame = protocol.Frame(
                    seq=seq,
                    time_ms=now_ms,
                    flags=flags,
                    digital_mask=digital_mask,
                    analog=analog,
                    motor_pos=sensors["motor_pos"],
                    motor_vel=sensors["motor_vel"],
                    motor_current=sensors["motor_current"],
                    imu_rotation_deg=sensors["imu_rotation_deg"],
                    imu_heading_deg=sensors["imu_heading_deg"],
                    imu_pitch_deg=sensors["imu_pitch_deg"],
                    imu_roll_deg=sensors["imu_roll_deg"],
                    imu_yaw_deg=sensors["imu_yaw_deg"],
                    imu_accel=sensors["imu_accel"],
                    imu_gyro=sensors["imu_gyro"],
                    optical_hue=sensors["optical_hue"],
                    optical_saturation=sensors["optical_saturation"],
                    optical_brightness=sensors["optical_brightness"],
                    optical_proximity=sensors["optical_proximity"],
                )
                conn.sendall(frame.pack())
                if flags & protocol.FRAME_RUN_END:
                    end_reason = "run_end"
                    break

                state = protocol.State.unpack(recv_exact(conn, protocol.STATE_SIZE))
                if state.magic != protocol.MAGIC or state.version != protocol.VERSION or state.kind != protocol.KIND_STATE:
                    raise ValueError(f"bad state from brain: seq={state.seq}")
                states += 1
                if log_file:
                    log_file.write(
                        json.dumps(
                            {
                                "seq": state.seq,
                                "t": state.time_ms,
                                "mv": list(state.motor_mv),
                                "adi": state.adi_out,
                                "wake": state.next_wake_ms,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                if state.flags & protocol.STATE_DONE:
                    end_reason = "done"
                    break
                if state.next_wake_ms == NO_WAKE:
                    end_reason = "no_wake"
                    break
                if states > max_states:
                    end_reason = "max_states"
                    break
                world.apply_state(state.motor_mv, state.adi_out)
                target = max(int(state.next_wake_ms), now_ms + 1)
                world.step_to(target)
                now_ms = target
                seq += 1
        finally:
            if log_file:
                log_file.close()
            conn.close()
    finally:
        if brain.poll() is None:
            brain.wait(timeout=30)
        brain_stdout = brain.stdout.read() if brain.stdout else ""
        server.close()
    return {
        "end_reason": end_reason,
        "states": states,
        "final_time_ms": now_ms,
        "brain_exit": brain.returncode,
        "brain_output": (brain_stdout or "").strip(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="run one lock-step simulator session")
    parser.add_argument("--brain", default=str(Path(__file__).resolve().parents[1] / "build" / "brain" / "sim_brain.exe"))
    parser.add_argument("--autonomous", action="store_true", help="run the selected autonomous routine")
    parser.add_argument("--duration-ms", type=int, default=3000)
    parser.add_argument("--keyboard", action="store_true", help="read WASD/IK/JL as controller input")
    parser.add_argument("--log", default=None, help="write per-state command log to this path")
    args = parser.parse_args()
    log_path = Path(args.log) if args.log else None
    if log_path:
        log_path.parent.mkdir(parents=True, exist_ok=True)
    summary = run_session(
        args.brain,
        autonomous=args.autonomous,
        duration_ms=args.duration_ms,
        log_path=log_path,
        keyboard=args.keyboard,
    )
    print(
        f"session end={summary['end_reason']} states={summary['states']} "
        f"t={summary['final_time_ms']} brain_exit={summary['brain_exit']}"
    )
    if summary["brain_output"]:
        print(summary["brain_output"])
    if summary["end_reason"] in ("no_wake", "max_states") or summary["brain_exit"] != 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
