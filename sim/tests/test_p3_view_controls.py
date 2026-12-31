import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import mujoco
import pytest

from host import controls, view
from host.controls import ControlsConfig, apply_gamepad_state, parse_keyboard_keys
from host.session import run_session
from host.world import World


def _parked_world():
    world = World(preset="fast_dev")
    world.apply_state([0] * 22, 0)
    world.step_to(100)
    return world


def test_camera_presets_apply_and_render():
    world = _parked_world()
    chassis_id = int(world.model.body("chassis").id)
    seen = set()
    renderer = mujoco.Renderer(world.model, height=120, width=160)
    try:
        for preset in view.CAMERA_PRESETS:
            cam = view.make_camera(world, preset)
            if preset == "field":
                assert cam.type == mujoco.mjtCamera.mjCAMERA_FREE
                assert cam.trackbodyid == -1
                assert tuple(round(v, 3) for v in cam.lookat) == view.FIELD_CENTERS["fast_dev"]
            elif preset == "top":
                assert cam.type == mujoco.mjtCamera.mjCAMERA_FREE
                assert cam.elevation == pytest.approx(-89.0)
                assert cam.distance == pytest.approx(view.FIELD_TOP_DISTANCES["fast_dev"])
            elif preset == "robot":
                assert cam.type == mujoco.mjtCamera.mjCAMERA_TRACKING
                assert cam.trackbodyid == chassis_id
            else:
                assert cam.type == mujoco.mjtCamera.mjCAMERA_FREE
                assert cam.trackbodyid == -1
            renderer.update_scene(world.data, camera=cam)
            pixels = renderer.render()
            assert pixels.shape == (120, 160, 3)
            assert float(pixels.std()) > 1.0
            seen.add(preset)
    finally:
        renderer.close()
    assert seen == set(view.CAMERA_PRESETS)
    assert view.make_camera(world, None).type == mujoco.mjtCamera.mjCAMERA_FREE
    with pytest.raises(ValueError):
        view.make_camera(world, "missing_camera")
    with pytest.raises(ValueError):
        run_session("missing_brain.exe", world=world, camera="missing_camera")


def test_hud_lines_overlay_texts_and_viewer_state():
    world = _parked_world()
    sensors = world.sample_frame()
    motors = [0] * 22
    motors[19] = 500
    motors[9] = -250
    left, right = view.hud_lines(
        world,
        phase="autonomous",
        t_ms=1234,
        sensors=sensors,
        motor_mv=motors,
        adi_out=128,
        action="goalRushRed",
    )
    assert "phase autonomous" in left
    assert "auton goalRushRed" in left
    assert "t 1234 ms" in left
    assert "heading" in left
    assert "pose x=" in left
    assert "hue" in right and "prox" in right
    assert "ADI 128" in right
    assert "max mv 500" in right
    assert right.endswith("ports 9,19")
    texts = view.overlay_texts(world, phase="driver", t_ms=10, sensors=sensors, show_hud=True)
    assert len(texts) == 1
    font, gridpos, first, second = texts[0]
    assert font == int(mujoco.mjtFontScale.mjFONTSCALE_150)
    assert gridpos == int(mujoco.mjtGridPos.mjGRID_TOPLEFT)
    assert "phase driver" in first and "max mv 0" in second
    assert view.overlay_texts(world, phase="driver", t_ms=10, sensors=sensors, show_hud=False) == []

    class FakeHandle:
        def __init__(self):
            self.cam = mujoco.MjvCamera()
            mujoco.mjv_defaultCamera(self.cam)
            self.texts = []
            self.cleared = 0
            self.syncs = 0
            self.running = True

        def is_running(self):
            return self.running

        def set_texts(self, values):
            self.texts = list(values)

        def clear_texts(self):
            self.cleared += 1

        def sync(self):
            self.syncs += 1

    state = view.ViewerState(world, camera="field", hud=True)
    handle = FakeHandle()
    state.attach(handle)
    assert handle.cam.type == mujoco.mjtCamera.mjCAMERA_FREE
    assert state.handle_key("2") is True
    assert state.camera == "top"
    assert handle.cam.elevation == pytest.approx(-89.0)
    assert state.handle_key("c") is True
    assert state.camera == "robot"
    assert handle.cam.type == mujoco.mjtCamera.mjCAMERA_TRACKING
    assert state.handle_key("z") is False
    state.sync(phase="driver", t_ms=50, sensors=sensors)
    assert handle.syncs == 1
    assert handle.texts and "phase driver" in handle.texts[0][2]
    assert state.handle_key("h") is True
    assert state.hud is False
    assert handle.cleared == 1
    state.sync(phase="driver", t_ms=60, sensors=sensors)
    assert handle.syncs == 2
    assert handle.texts and "phase driver" in handle.texts[0][2]
    state.handle_key(ord("4"))
    assert state.camera == "free"
    with pytest.raises(ValueError):
        view.ViewerState(world, camera="bad")


def test_keyboard_mapping_remap_and_validation(tmp_path):
    default = ControlsConfig.from_config({})
    assert parse_keyboard_keys("w", default) == (0, (127, 0, 0, 0))
    assert parse_keyboard_keys("s", default) == (0, (-127, 0, 0, 0))
    assert parse_keyboard_keys("a", default) == (0, (0, 0, -127, 0))
    assert parse_keyboard_keys("d", default) == (0, (0, 0, 127, 0))
    assert parse_keyboard_keys("j", default) == (1 << 6, (0, 0, 0, 0))
    assert parse_keyboard_keys("l", default) == (1 << 7, (0, 0, 0, 0))
    assert parse_keyboard_keys("i", default) == (1 << 8, (0, 0, 0, 0))
    assert parse_keyboard_keys("k", default) == (1 << 9, (0, 0, 0, 0))
    assert parse_keyboard_keys("", default) == (0, (0, 0, 0, 0))
    assert parse_keyboard_keys("x", default) == (0, (0, 0, 0, 0))
    remapped = ControlsConfig.from_config(
        {
            "controls": {
                "keyboard": {
                    "forward": ["t"],
                    "backward": ["g"],
                    "left": ["f"],
                    "right": ["h"],
                    "digital_l1": ["q"],
                    "digital_r1": ["e"],
                }
            }
        }
    )
    assert parse_keyboard_keys("t", remapped) == (0, (127, 0, 0, 0))
    assert parse_keyboard_keys("w", remapped) == (0, (0, 0, 0, 0))
    assert parse_keyboard_keys("fq", remapped) == (1 << 6, (0, 0, -127, 0))
    assert parse_keyboard_keys("e", remapped) == (1 << 8, (0, 0, 0, 0))
    assert parse_keyboard_keys("I", default) == (1 << 8, (0, 0, 0, 0))
    yaml_path = tmp_path / "controls.yaml"
    yaml_path.write_text("controls:\n  keyboard:\n    forward: [x]\n", encoding="utf-8")
    loaded = ControlsConfig.from_yaml(yaml_path)
    assert parse_keyboard_keys("x", loaded) == (0, (127, 0, 0, 0))
    with pytest.raises(ValueError):
        ControlsConfig.from_config({"controls": {"keyboard": {"jump": ["x"]}}})
    with pytest.raises(ValueError):
        ControlsConfig.from_config({"controls": {"keyboard": {"forward": ["ww"]}}})
    with pytest.raises(ValueError):
        ControlsConfig.from_config({"controls": {"keyboard": {"forward": []}}})
    with pytest.raises(ValueError):
        ControlsConfig.from_config({"controls": "bad"})
    with pytest.raises(ValueError):
        ControlsConfig.from_config({"controls": {"gamepad": {"deadzone": 1.0}}})
    with pytest.raises(ValueError):
        ControlsConfig.from_config({"controls": {"gamepad": {"analog": {"0": {"axis": 9}}}}})
    with pytest.raises(ValueError):
        ControlsConfig.from_config({"controls": {"gamepad": {"buttons": {"jump": 1}}}})


def test_gamepad_mapping_and_reader_graceful(tmp_path, capsys):
    default = ControlsConfig.from_config({})
    assert default.gamepad["enabled"] is False
    axes = [0.0, -1.0, 1.0, 0.0]
    buttons = [False] * 32
    buttons[4] = True
    digital, analog = apply_gamepad_state(default, axes, buttons)
    assert digital == 1 << 6
    assert analog == (127, 0, 127, 0)
    dead = apply_gamepad_state(default, [0.1, -0.1, 0.1, -0.1], buttons)
    assert dead == (1 << 6, (0, 0, 0, 0))
    strict = apply_gamepad_state(default, axes, buttons, deadzone=0.05)
    assert strict[1] == (127, 0, 127, 0)
    with pytest.raises(ValueError):
        apply_gamepad_state(default, axes, buttons, deadzone=1.0)
    custom = ControlsConfig.from_config(
        {
            "controls": {
                "gamepad": {
                    "enabled": True,
                    "deadzone": 0.2,
                    "analog": {"0": {"axis": 0, "invert": False}, "2": {"axis": 1, "invert": True}},
                    "buttons": {"digital_r2": 9},
                }
            }
        }
    )
    assert custom.gamepad["enabled"] is True
    assert custom.gamepad["deadzone"] == 0.2
    assert apply_gamepad_state(custom, [0.5, 0.8, 0.0, 0.0], [False] * 9 + [True]) == (
        1 << 9,
        (64, 64, -102, 0),
    )
    reader = controls.GamepadReader()
    reading = reader.poll()
    if reading is None:
        assert reader.available is False
    else:
        assert len(reading[0]) == 4 and len(reading[1]) == 32
    override = tmp_path / "gamepad.yaml"
    override.write_text("controls:\n  gamepad:\n    enabled: true\n    deadzone: 0.25\n", encoding="utf-8")
    assert controls.main([str(override)]) == 0
    assert "gamepad enabled=True deadzone=0.25" in capsys.readouterr().out
    world = World(preset="fast_dev")
    loaded = ControlsConfig.from_config(world.calib)
    assert loaded.keyboard["forward"] == ("w",)
    assert loaded.gamepad["enabled"] is False
    assert world.calib["view"]["camera"] == "field"
    assert world.calib["view"]["hud"] is True


def test_view_and_controls_settings_do_not_change_physics(tmp_path):
    brain = Path(__file__).resolve().parents[1] / "build" / "brain" / "sim_brain.exe"
    if not brain.exists():
        pytest.skip("sim_brain.exe not built; run build_brain.ps1")
    baseline_log = tmp_path / "baseline.jsonl"
    custom_log = tmp_path / "custom.jsonl"
    baseline = run_session(str(brain), autonomous=True, duration_ms=500, log_path=baseline_log)
    custom = ControlsConfig.from_config(
        {
            "controls": {
                "keyboard": {"forward": ["t"], "left": ["f"]},
                "gamepad": {"enabled": False, "deadzone": 0.3},
            },
            "view": {"camera": "top", "hud": False},
        }
    )
    changed = run_session(
        str(brain),
        autonomous=True,
        duration_ms=500,
        log_path=custom_log,
        controls=custom,
        camera="robot",
        hud=False,
    )
    assert baseline["brain_exit"] == 0 and changed["brain_exit"] == 0
    assert baseline_log.read_text(encoding="utf-8") == custom_log.read_text(encoding="utf-8")
