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
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ipc import protocol
from host.controls import ControlsConfig, GamepadReader, apply_gamepad_state, parse_keyboard_keys
from host.match import (
    PHASE_AUTONOMOUS,
    PHASE_DISABLED,
    MatchRules,
    build_schedule,
)
from host.telemetry import make_record
from host.view import CAMERA_PRESETS, ViewerState, camera_preset
from host.world import World

NO_WAKE = 0xFFFFFFFF
HANDSHAKE_TIMEOUT_S = 30

AUTON_ROUTINES = (
    "goalRushRed",
    "goalRushRedV2",
    "goalRushBlue",
    "goalRushBlueV2",
    "programming_skills",
    "rushRedStraightV2",
    "rushBlueStraight",
    "rushBlueStraightV2",
)

DIGITAL_LEFT = 1 << 12
DIGITAL_RIGHT = 1 << 13
SELECTION_START_MS = 2800
SELECTION_PULSE_MS = 120
SELECTION_PRESS_MS = 60
SELECTION_END_MARGIN_MS = 200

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


def keyboard_inputs(config: ControlsConfig | None = None) -> tuple[int, tuple[int, int, int, int]]:
    import msvcrt

    chars = ""
    while msvcrt.kbhit():
        key = msvcrt.getwch()
        if key == "\x1b":
            raise KeyboardInterrupt
        chars += key
    return parse_keyboard_keys(chars, config)


def auton_index(auton: str) -> int:
    if auton not in AUTON_ROUTINES:
        known = ", ".join(AUTON_ROUTINES)
        raise ValueError(f"unknown auton {auton!r}; expected one of: {known}")
    return AUTON_ROUTINES.index(auton)


def selection_mask(index: int, now_ms: int) -> int:
    if index <= 0:
        return 0
    offset = now_ms - SELECTION_START_MS
    if offset < 0:
        return 0
    slot = offset // SELECTION_PULSE_MS
    if slot >= index:
        return 0
    if offset % SELECTION_PULSE_MS < SELECTION_PRESS_MS:
        return DIGITAL_RIGHT
    return 0


def selection_end_ms(index: int) -> int:
    if index <= 0:
        return SELECTION_START_MS + SELECTION_END_MARGIN_MS
    return SELECTION_START_MS + index * SELECTION_PULSE_MS + SELECTION_END_MARGIN_MS


def run_session(
    brain_exe: str,
    autonomous: bool = False,
    duration_ms: int | None = None,
    log_path: Path | None = None,
    keyboard: bool = False,
    max_states: int = 200000,
    inputs_fn=None,
    world: World | None = None,
    preset: str | None = None,
    auton: str | None = None,
    view: bool = False,
    match_overrides: dict | None = None,
    telemetry_path: Path | None = None,
    controls: ControlsConfig | None = None,
    gamepad: bool | None = None,
    camera: str | None = None,
    hud: bool | None = None,
) -> dict:
    selected_index = None if auton is None else auton_index(auton)
    if world is None:
        world = World(preset=preset)
    elif preset is not None and world.preset != preset:
        raise ValueError(f"world preset {world.preset!r} does not match requested {preset!r}")
    rules = MatchRules.from_config(world.calib)
    if match_overrides:
        rules = rules.with_overrides(**match_overrides)
    world.heading_offset_deg = rules.heading_offset_deg
    controls_cfg = controls or ControlsConfig.from_config(world.calib)
    gamepad_enabled = bool(controls_cfg.gamepad["enabled"]) if gamepad is None else bool(gamepad)
    gamepad_reader = GamepadReader() if gamepad_enabled else None
    view_cfg = world.calib.get("view") if isinstance(world.calib, dict) else None
    if not isinstance(view_cfg, dict):
        view_cfg = {}
    chosen_camera = camera_preset(camera if camera is not None else view_cfg.get("camera", "field"))
    chosen_hud = bool(view_cfg.get("hud", True)) if hud is None else bool(hud)
    autonomous_requested = bool(autonomous or selected_index is not None)
    selection_end = selection_end_ms(selected_index) if selected_index is not None else 0
    schedule = build_schedule(
        rules,
        selection_end_ms=selection_end,
        autonomous_requested=autonomous_requested,
        duration_ms=duration_ms,
    )
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    server.settimeout(HANDSHAKE_TIMEOUT_S)
    port = server.getsockname()[1]
    brain = subprocess.Popen(
        [brain_exe, "--port", str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    stdout_lines = []

    def drain_brain_stdout():
        while True:
            line = brain.stdout.readline()
            if not line:
                break
            stdout_lines.append(line)

    drain_thread = threading.Thread(target=drain_brain_stdout, daemon=True)
    drain_thread.start()
    viewer = None
    view_state = None
    if view:
        import mujoco.viewer

        view_state = ViewerState(world, chosen_camera, chosen_hud)
        viewer = mujoco.viewer.launch_passive(world.model, world.data, key_callback=view_state.handle_key)
        view_state.attach(viewer)
        viewer.sync()
    try:
        # critical: the brain's stdout pipe must be drained during the run; a verbose auton fills it and deadlocks the brain mid-printf
        try:
            conn, _ = server.accept()
        except socket.timeout:
            raise RuntimeError("brain never connected: " + "".join(stdout_lines)) from None
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        conn.settimeout(HANDSHAKE_TIMEOUT_S)
        hello = protocol.Hello.unpack(recv_exact(conn, protocol.HELLO_SIZE))
        if hello.magic != protocol.MAGIC or hello.version != protocol.VERSION or hello.kind != protocol.KIND_HELLO:
            raise ValueError(f"bad hello from brain: {hello}")
        if hello.state_size != protocol.STATE_SIZE or hello.frame_size != protocol.FRAME_SIZE:
            raise ValueError("size mismatch with brain")
        conn.sendall(protocol.Welcome().pack())

        base_flags = (protocol.FRAME_CONNECTED | protocol.FRAME_AUTONOMOUS) if autonomous_requested else 0
        seq = 0
        now_ms = 0
        states = 0
        end_reason = None
        log_file = log_path.open("w", encoding="ascii") if log_path else None
        telemetry_file = telemetry_path.open("w", encoding="ascii") if telemetry_path else None
        try:
            while True:
                phase = schedule.phase_at(now_ms)
                if phase == PHASE_DISABLED:
                    flags = protocol.FRAME_CONNECTED | protocol.FRAME_DISABLED
                    digital_mask = selection_mask(selected_index or 0, now_ms) if selected_index is not None else 0
                    analog = (0, 0, 0, 0)
                else:
                    if rules.enabled:
                        flags = protocol.FRAME_CONNECTED | (protocol.FRAME_AUTONOMOUS if phase == PHASE_AUTONOMOUS else 0)
                    else:
                        flags = base_flags
                    if schedule.end_ms is not None and now_ms >= schedule.end_ms:
                        flags |= protocol.FRAME_RUN_END
                    digital_mask, analog = 0, (0, 0, 0, 0)
                    if inputs_fn is not None:
                        digital_mask, analog = inputs_fn(seq, now_ms)
                    else:
                        if keyboard:
                            digital_mask, analog = keyboard_inputs(controls_cfg)
                        if gamepad_reader is not None:
                            reading = gamepad_reader.poll()
                            if reading is not None:
                                pad_digital, pad_analog = apply_gamepad_state(
                                    controls_cfg, reading[0], reading[1]
                                )
                                digital_mask |= pad_digital
                                analog = tuple(
                                    current if abs(current) >= abs(pad) else pad
                                    for current, pad in zip(analog, pad_analog)
                                )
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
                                "phase": phase,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                if telemetry_file:
                    record = make_record(
                        world,
                        sensors,
                        seq=state.seq,
                        t=state.time_ms,
                        phase=phase,
                        digital_mask=digital_mask,
                        analog=analog,
                        motor_mv=state.motor_mv,
                        adi_out=state.adi_out,
                    )
                    telemetry_file.write(json.dumps(record, separators=(",", ":")) + "\n")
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
                if view_state is not None:
                    view_state.sync(
                        phase=phase,
                        t_ms=state.time_ms,
                        sensors=sensors,
                        motor_mv=state.motor_mv,
                        adi_out=state.adi_out,
                        action=auton,
                    )
        finally:
            if log_file:
                log_file.close()
            if telemetry_file:
                telemetry_file.close()
            conn.close()
    finally:
        if viewer is not None:
            viewer.close()
        if brain.poll() is None:
            brain.wait(timeout=30)
        drain_thread.join(timeout=5)
        brain_stdout = "".join(stdout_lines)
        server.close()
    return {
        "end_reason": end_reason,
        "states": states,
        "final_time_ms": now_ms,
        "brain_exit": brain.returncode,
        "brain_output": (brain_stdout or "").strip(),
        "preset": world.preset,
        "auton": auton,
        "match": rules.to_summary(),
        "schedule": schedule.to_summary(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="run one lock-step simulator session")
    parser.add_argument("--brain", default=str(Path(__file__).resolve().parents[1] / "build" / "brain" / "sim_brain.exe"))
    parser.add_argument("--autonomous", action="store_true", help="run the selected autonomous routine")
    parser.add_argument("--preset", default=None, help="field preset name (default: calibration.yaml field.preset)")
    parser.add_argument("--auton", default=None, help="auton routine name to select over the disabled D-pad protocol")
    parser.add_argument("--view", action="store_true", help="open a live MuJoCo viewer window during the run")
    parser.add_argument("--duration-ms", type=int, default=None, help="optional cap in ms (default 3000 unless match rules are enabled)")
    parser.add_argument("--keyboard", action="store_true", help="read mapped keyboard keys as controller input")
    parser.add_argument("--gamepad", action="store_true", help="read a gamepad through the mapped joystick backend")
    parser.add_argument("--controls", default=None, help="controls mapping YAML override path")
    parser.add_argument("--camera", choices=CAMERA_PRESETS, default=None, help="viewer camera preset")
    parser.add_argument("--no-hud", action="store_true", help="disable the viewer HUD overlay")
    parser.add_argument("--log", default=None, help="write per-state command log to this path")
    parser.add_argument("--telemetry", default=None, help="write per-state pose/sensor telemetry JSONL to this path")
    parser.add_argument("--match", action="store_true", help="use match rules from calibration.yaml (autonomous + driver periods)")
    parser.add_argument("--no-autonomous-period", action="store_true", help="match rule: skip the autonomous period")
    parser.add_argument("--auton-ms", type=int, default=None, help="match rule: autonomous period length")
    parser.add_argument("--driver-ms", type=int, default=None, help="match rule: driver period length")
    parser.add_argument("--infinite-time", action="store_true", help="match rule: no automatic match end")
    parser.add_argument("--heading-offset-deg", type=float, default=None, help="match rule: IMU heading presentation offset")
    args = parser.parse_args()
    log_path = Path(args.log) if args.log else None
    if log_path:
        log_path.parent.mkdir(parents=True, exist_ok=True)
    telemetry_path = Path(args.telemetry) if args.telemetry else None
    if telemetry_path:
        telemetry_path.parent.mkdir(parents=True, exist_ok=True)
    overrides: dict = {}
    if args.match:
        overrides["enabled"] = True
    if args.no_autonomous_period:
        overrides["autonomous_enabled"] = False
    if args.auton_ms is not None:
        overrides["auton_ms"] = args.auton_ms
    if args.driver_ms is not None:
        overrides["driver_ms"] = args.driver_ms
    if args.infinite_time:
        overrides["infinite_time"] = True
    if args.heading_offset_deg is not None:
        overrides["heading_offset_deg"] = args.heading_offset_deg
    if overrides and "enabled" not in overrides:
        overrides["enabled"] = True
    controls_cfg = ControlsConfig.from_yaml(Path(args.controls)) if args.controls else None
    summary = run_session(
        args.brain,
        autonomous=args.autonomous,
        duration_ms=args.duration_ms,
        log_path=log_path,
        keyboard=args.keyboard,
        preset=args.preset,
        auton=args.auton,
        view=args.view,
        match_overrides=overrides or None,
        telemetry_path=telemetry_path,
        controls=controls_cfg,
        gamepad=True if args.gamepad else None,
        camera=args.camera,
        hud=False if args.no_hud else None,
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
