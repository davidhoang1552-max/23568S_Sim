import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import mujoco
import pytest

from assets_build import robot_standin
from host import field_build
from host.session import run_session
from host.world import World

SIM = Path(__file__).resolve().parents[1]
BRAIN = SIM / "build" / "brain" / "sim_brain.exe"


def _mv(updates=None):
    mv = [0] * 22
    for port, value in (updates or {}).items():
        mv[port] = value
    return mv


def test_build123d_masses_match_mjcf_bodies():
    world = World()
    expected = {
        "chassis": robot_standin.CHASSIS_MASS,
        "lift_arm": robot_standin.LIFT_ARM_MASS,
        "claw_finger": robot_standin.CLAW_MASS,
        "toggler_paddle": robot_standin.TOGGLER_MASS,
    }
    for name, mass in expected.items():
        assert world.model.body(name).mass[0] == pytest.approx(mass, abs=1e-6)
    wheel_bodies = 0
    for bid in range(world.model.nbody):
        name = mujoco.mj_id2name(world.model, mujoco.mjtObj.mjOBJ_BODY, bid) or ""
        if name.startswith("wheel_"):
            wheel_bodies += 1
            assert world.model.body_mass[bid] == pytest.approx(robot_standin.WHEEL_MASS, abs=1e-6)
    assert wheel_bodies == 6


def test_build123d_inertia_matches_mjcf_chassis():
    world = World()
    props = robot_standin.chassis_properties()
    inertia = world.model.body_inertia[world.model.body("chassis").id]
    assert sorted(inertia) == pytest.approx(sorted(props["fullinertia"][:3]), abs=1e-6)


def test_claw_grips_carries_and_releases_pin():
    world = World()
    pin_bid = world.model.body("pin1").id
    world.apply_state(_mv(), 128)
    world.step_to(800)
    world.apply_state(_mv({9: 12000, 10: -12000}), 128)
    world.step_to(1800)
    lifted_z = world.data.xpos[pin_bid][2]
    assert lifted_z > 0.2
    world.apply_state(_mv(), 0)
    world.step_to(2600)
    assert world.data.xpos[pin_bid][2] < 0.1
    assert world.data.qpos[world._joint_qpos["claw"]] > 1.0


def test_lift_stalls_at_upper_limit_within_current_cap():
    world = World()
    world.apply_state(_mv({9: 12000, 10: -12000}), 0)
    world.step_to(2500)
    arm = world.data.qpos[world._joint_qpos["lift"]]
    assert 1.55 <= arm <= 1.61
    currents = world._compute_currents()
    for port in (9, 10):
        assert abs(currents[port]) <= world.max_current_a + 1e-6


def _place_free_body(world, name, xyz):
    bid = world.model.body(name).id
    qadr = world.model.jnt_qposadr[world.model.body_jntadr[bid]]
    world.data.qpos[qadr:qadr + 3] = xyz


def test_field_preset_resolution_and_counts():
    assert field_build.resolve_preset(None) == "fast_dev"
    assert field_build.resolve_preset("fast_dev") == "fast_dev"
    assert field_build.preset_counts("fast_dev") == {"cups": 3, "pins": 3, "goals": 1, "toggles": 1}
    assert field_build.PRESETS["full_match"]["counts"] == {"cups": 56, "pins": 63, "goals": 9, "toggles": 4}
    with pytest.raises(ValueError):
        field_build.resolve_preset("bogus")
    assert field_build.resolve_preset("full_match") == "full_match"
    assert field_build.preset_counts("full_match") == {"cups": 56, "pins": 63, "goals": 9, "toggles": 4}
    world = World()
    assert world.preset == "fast_dev"
    assert World(preset="fast_dev").preset == "fast_dev"


def test_full_match_builds_with_exact_counts():
    world = World(preset="full_match")
    assert world.preset == "full_match"
    names = [
        mujoco.mj_id2name(world.model, mujoco.mjtObj.mjOBJ_BODY, bid) or ""
        for bid in range(world.model.nbody)
    ]
    assert sum(1 for n in names if n.startswith("cup")) == 56
    assert sum(1 for n in names if n.startswith("pin")) == 63
    assert sum(1 for n in names if n.startswith("goal_")) == 9
    assert sum(1 for n in names if n.startswith("toggle_")) == 4
    assert field_build.hinge_joints("full_match") == ()
    assert len(field_build.red_bodies("full_match")) > 0


def test_fast_dev_cups_present_with_ring_geometry_and_mass():
    world = World()
    red_geoms = field_build.red_prop_geoms()
    assert "cup3" not in field_build.red_bodies()
    assert "cup3_base" not in red_geoms
    for name, _, material in field_build.CUP_LAYOUT:
        bid = world.model.body(name).id
        geoms = [g for g in range(world.model.ngeom) if world.model.geom_bodyid[g] == bid]
        assert len(geoms) == 1 + field_build.CUP_SEGMENTS
        assert world.model.body_mass[bid] == pytest.approx(field_build.CUP_MASS, abs=1e-4)
        for geom in geoms:
            geom_name = mujoco.mj_id2name(world.model, mujoco.mjtObj.mjOBJ_GEOM, geom)
            assert (geom_name in red_geoms) == (material == "red")
    world.apply_state(_mv(), 0)
    world.step_to(2000)
    for name, (x, y), _ in field_build.CUP_LAYOUT:
        pos = world.data.xpos[world.model.body(name).id]
        assert abs(pos[0] - x) < 0.02
        assert abs(pos[1] - y) < 0.02
        assert 0.0 <= pos[2] < 0.01
    frame = world.sample_frame()
    assert frame["optical_hue"] == pytest.approx(field_build.RED_HUE, abs=1e-6)


def test_optical_reports_red_pin_in_cone_and_neutral_behind():
    world = World()
    mujoco.mj_forward(world.model, world.data)
    frame = world.sample_frame()
    assert frame["optical_hue"] == pytest.approx(field_build.RED_HUE, abs=1e-6)
    assert frame["optical_proximity"] > 0
    pin_proximity = frame["optical_proximity"]
    _place_free_body(world, "pin1", (-0.60, 0.0, field_build.PIN_HEIGHT / 2.0))
    mujoco.mj_forward(world.model, world.data)
    frame = world.sample_frame()
    assert frame["optical_hue"] == pytest.approx(field_build.RED_HUE, abs=1e-6)
    assert 0 < frame["optical_proximity"] < pin_proximity
    for cup in ("cup1", "cup2"):
        _place_free_body(world, cup, (-0.60, 0.0, field_build.CUP_HEIGHT / 2.0))
    mujoco.mj_forward(world.model, world.data)
    frame = world.sample_frame()
    assert frame["optical_hue"] == pytest.approx(field_build.NEUTRAL_HUE, abs=1e-6)
    assert frame["optical_proximity"] == 0


def _shove(axis):
    world = World()
    bid = world.model.body("chassis").id
    qadr = world.model.jnt_qposadr[world.model.body_jntadr[bid]]
    dof = world.model.jnt_dofadr[world.model.body_jntadr[bid]]
    world.data.qvel[dof + axis] = 0.5
    world.step_to(200)
    early = (
        float(world.data.qpos[qadr + axis]),
        float(world.data.qvel[dof + axis]),
        float(world.data.qvel[world._joint_dof["wheel_l_front"]]),
    )
    world.step_to(800)
    late = (
        float(world.data.qpos[qadr + axis]),
        float(world.data.qvel[dof + axis]),
    )
    return early, late


def test_anisotropic_tires_roll_longitudinally_and_grip_laterally():
    long_early, long_late = _shove(0)
    lat_early, lat_late = _shove(1)
    assert long_early[0] > 0.04
    assert long_early[2] > 1.0
    assert long_late[0] > 0.05
    assert abs(long_late[1]) < 0.02
    assert 0.0 < lat_early[0] < 0.02
    assert abs(lat_early[2]) < 0.05
    assert abs(lat_late[1]) < 0.01
    assert long_late[0] > 3.0 * lat_late[0]


def test_offscreen_render_shows_robot_and_field():
    for preset in ("fast_dev", "full_match"):
        world = World(preset=preset)
        world.apply_state(_mv(), 0)
        world.step_to(1000)
        mujoco.mj_forward(world.model, world.data)
        renderer = mujoco.Renderer(world.model, height=240, width=320)
        renderer.update_scene(world.data)
        pixels = renderer.render()
        renderer.close()
        assert pixels.shape == (240, 320, 3)
        assert float(pixels.std()) > 5.0


def test_tire_pairs_use_calibration_mus():
    world = World()
    tires = world.calib["tires"]
    traction = (float(tires["traction_longitudinal_mu"]), float(tires["traction_lateral_mu"]))
    omni = (float(tires["omni_longitudinal_mu"]), float(tires["omni_lateral_mu"]))
    assert world.model.npair == 6
    checked = 0
    for pid in range(world.model.npair):
        names = (
            mujoco.mj_id2name(world.model, mujoco.mjtObj.mjOBJ_GEOM, world.model.pair_geom1[pid]) or "",
            mujoco.mj_id2name(world.model, mujoco.mjtObj.mjOBJ_GEOM, world.model.pair_geom2[pid]) or "",
        )
        if "idle" in names[0] + names[1]:
            want = omni
        else:
            want = traction
        for got, expected in zip(world.model.pair_friction[pid][:2], want):
            assert got == pytest.approx(expected, abs=1e-6)
        checked += 1
    assert checked == 6


def test_toggler_flips_field_toggle():
    if not BRAIN.exists():
        pytest.skip("sim_brain.exe not built; run build_brain.ps1")
    world = World()
    peak = [0.0]
    original_step_to = world.step_to

    def step_and_track(target):
        original_step_to(target)
        peak[0] = min(peak[0], world.data.qpos[world._joint_qpos["toggle_hinge"]])

    world.step_to = step_and_track

    def inputs(seq, t_ms):
        digital = (1 << 7) if t_ms >= 2500 else 0
        analog = (0, -127, 0, 0) if 2500 <= t_ms < 4500 else (0, 0, 0, 0)
        return (digital, analog)

    summary = run_session(str(BRAIN), duration_ms=5000, inputs_fn=inputs, world=world)
    assert summary["brain_exit"] == 0
    assert peak[0] < -0.8
