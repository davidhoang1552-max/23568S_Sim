"""Camera presets and HUD overlays for the live MuJoCo viewer.

Camera presets only change how the viewer looks; they never touch the physics
state. The HUD renders phase, time, robot pose, heading, optical reading, and
active motor outputs as overlay text in the viewer window. Keyboard shortcuts
in the viewer switch presets (1-4 or C to cycle) and toggle the HUD (H).
"""
from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import mujoco

CAMERA_PRESETS = ("field", "top", "robot", "free")
DEFAULT_CAMERA = "field"

FIELD_CENTERS = {
    "fast_dev": (0.65, 0.0, 0.15),
    "full_match": (1.85, 0.0, 0.2),
}
FIELD_DISTANCES = {
    "fast_dev": 2.4,
    "full_match": 5.4,
}
FIELD_TOP_DISTANCES = {
    "fast_dev": 2.2,
    "full_match": 5.0,
}


def camera_preset(name: str | None) -> str:
    value = DEFAULT_CAMERA if name is None else str(name)
    if value not in CAMERA_PRESETS:
        known = ", ".join(CAMERA_PRESETS)
        raise ValueError(f"unknown camera preset {value!r}; expected one of: {known}")
    return value


def apply_camera(cam, world, preset: str | None = None):
    name = camera_preset(preset)
    center = FIELD_CENTERS.get(world.preset, FIELD_CENTERS["fast_dev"])
    if name == "field":
        cam.type = mujoco.mjtCamera.mjCAMERA_FREE
        cam.lookat[:] = center
        cam.distance = FIELD_DISTANCES.get(world.preset, FIELD_DISTANCES["fast_dev"])
        cam.azimuth = 135.0
        cam.elevation = -35.0
        cam.trackbodyid = -1
    elif name == "top":
        cam.type = mujoco.mjtCamera.mjCAMERA_FREE
        cam.lookat[:] = center
        cam.distance = FIELD_TOP_DISTANCES.get(world.preset, FIELD_TOP_DISTANCES["fast_dev"])
        cam.azimuth = 90.0
        cam.elevation = -89.0
        cam.trackbodyid = -1
    elif name == "robot":
        pose = world.robot_pose()
        cam.type = mujoco.mjtCamera.mjCAMERA_TRACKING
        cam.trackbodyid = int(world.model.body("chassis").id)
        cam.lookat[:] = (pose["x"], pose["y"], pose["z"])
        cam.distance = 1.7
        cam.azimuth = 135.0
        cam.elevation = -25.0
    else:
        pose = world.robot_pose()
        cam.type = mujoco.mjtCamera.mjCAMERA_FREE
        cam.lookat[:] = (pose["x"], pose["y"], pose["z"] + 0.1)
        cam.distance = 1.9
        cam.azimuth = 135.0
        cam.elevation = -25.0
        cam.trackbodyid = -1
    return cam


def make_camera(world, preset: str | None = None):
    cam = mujoco.MjvCamera()
    mujoco.mjv_defaultCamera(cam)
    return apply_camera(cam, world, preset)


def hud_lines(
    world,
    *,
    phase: str,
    t_ms: int,
    sensors: dict | None = None,
    motor_mv=None,
    adi_out: int = 0,
    action: str | None = None,
) -> tuple[str, str]:
    readings = world.sample_frame() if sensors is None else sensors
    pose = world.robot_pose()
    active_ports = []
    max_abs_mv = 0
    if motor_mv is not None:
        for port, value in enumerate(motor_mv):
            if value:
                active_ports.append(port)
                max_abs_mv = max(max_abs_mv, abs(int(value)))
    phase_line = f"phase {phase}"
    if action:
        phase_line += f"  auton {action}"
    left = "\n".join(
        (
            phase_line,
            f"t {int(t_ms)} ms",
            f"heading {pose['heading_deg']:.1f} deg",
            f"pose x={pose['x']:.2f} y={pose['y']:.2f} z={pose['z']:.2f}",
        )
    )
    right = "\n".join(
        (
            f"hue {float(readings['optical_hue']):.0f} prox {float(readings['optical_proximity']):.0f}",
            f"ADI {int(adi_out)}",
            f"max mv {max_abs_mv}",
            "ports " + (",".join(str(port) for port in active_ports) if active_ports else "-"),
        )
    )
    return left, right


def overlay_texts(
    world,
    *,
    phase: str,
    t_ms: int,
    sensors: dict | None = None,
    motor_mv=None,
    adi_out: int = 0,
    action: str | None = None,
    show_hud: bool = True,
) -> list[tuple]:
    if not show_hud:
        return []
    left, right = hud_lines(
        world,
        phase=phase,
        t_ms=t_ms,
        sensors=sensors,
        motor_mv=motor_mv,
        adi_out=adi_out,
        action=action,
    )
    return [
        (
            int(mujoco.mjtFontScale.mjFONTSCALE_150),
            int(mujoco.mjtGridPos.mjGRID_TOPLEFT),
            left,
            right,
        )
    ]


class ViewerState:
    """Tracks camera preset and HUD toggle for one passive viewer handle."""

    def __init__(self, world, camera: str | None = None, hud: bool = True):
        self.world = world
        self.camera = camera_preset(camera)
        self.hud = bool(hud)
        self.handle = None

    def attach(self, handle) -> None:
        self.handle = handle
        self.apply_camera()

    def apply_camera(self, camera: str | None = None) -> None:
        if camera is not None:
            self.camera = camera_preset(camera)
        if self.handle is not None:
            apply_camera(self.handle.cam, self.world, self.camera)

    def cycle_camera(self) -> str:
        index = (CAMERA_PRESETS.index(self.camera) + 1) % len(CAMERA_PRESETS)
        self.camera = CAMERA_PRESETS[index]
        self.apply_camera()
        return self.camera

    def toggle_hud(self) -> bool:
        self.hud = not self.hud
        if self.handle is not None and not self.hud:
            self.handle.clear_texts()
        return self.hud

    def handle_key(self, keycode) -> bool:
        if isinstance(keycode, str):
            ch = keycode.lower()
        else:
            try:
                ch = chr(int(keycode)).lower()
            except (TypeError, ValueError):
                return False
        if ch in "1234":
            self.camera = CAMERA_PRESETS[int(ch) - 1]
            self.apply_camera()
            return True
        if ch == "c":
            self.cycle_camera()
            return True
        if ch == "h":
            self.toggle_hud()
            return True
        return False

    def sync(
        self,
        *,
        phase: str,
        t_ms: int,
        sensors: dict | None = None,
        motor_mv=None,
        adi_out: int = 0,
        action: str | None = None,
    ) -> None:
        if self.handle is None:
            return
        if not self.handle.is_running():
            return
        if self.hud:
            texts = overlay_texts(
                self.world,
                phase=phase,
                t_ms=t_ms,
                sensors=sensors,
                motor_mv=motor_mv,
                adi_out=adi_out,
                action=action,
                show_hud=True,
            )
            self.handle.set_texts(texts)
        self.handle.sync()
