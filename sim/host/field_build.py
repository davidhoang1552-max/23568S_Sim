"""Field presets for the MuJoCo world.

`fast_dev` is the Mini-Sandbox: mat, three Pins, three Cups, one Goal, and one
hinged Toggle. `full_match` reserves the official Override field counts
(56 Cups, 63 Pins, 9 Goals, 4 Toggles) until the P2B conversion lands. All
stand-in dimensions, masses, and placements are ASSUMED until measured or
derived from the official field CAD. Hues match the robot's autons.cpp
thresholds: red props read hue 0, neutral surroundings read hue 120.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

PIN_RADIUS = 0.02
PIN_HEIGHT = 0.09
PIN_MASS = 0.08
CUP_BOTTOM_RADIUS = 0.035
CUP_TOP_RADIUS = 0.05
CUP_HEIGHT = 0.085
CUP_WALL_THICKNESS = 0.005
CUP_BASE_THICKNESS = 0.006
CUP_SEGMENTS = 8
CUP_MASS = 0.05
GOAL_SIZE = (0.22, 0.22, 0.30)
GOAL_MASS = 1.2
TOGGLE_PADDLE_SIZE = (0.24, 0.04, 0.20)
TOGGLE_PADDLE_MASS = 0.12

PIN_POSITIONS = [(0.52, 0.0), (0.30, -0.40), (0.30, 0.40)]
CUP_LAYOUT = (("cup1", (0.62, -0.16), "red"), ("cup2", (0.62, 0.16), "red"), ("cup3", (0.78, 0.0), "gray"))
GOAL_POSITION = (1.00, 0.35)
TOGGLE_POSITION = (-0.55, 0.0)

RED_HUE = 0.0
NEUTRAL_HUE = 120.0

DEFAULT_PRESET = "fast_dev"
PRESETS = {
    "fast_dev": {
        "available": True,
        "counts": {"cups": 3, "pins": 3, "goals": 1, "toggles": 1},
    },
    "full_match": {
        "available": False,
        "counts": {"cups": 56, "pins": 63, "goals": 9, "toggles": 4},
    },
}

_ASSET_XML = """
  <asset>
    <material name="mat" rgba="0.35 0.35 0.38 1"/>
    <material name="red" rgba="0.85 0.1 0.1 1"/>
    <material name="gray" rgba="0.5 0.5 0.5 1"/>
    <material name="black" rgba="0.15 0.15 0.15 1"/>
  </asset>
"""


@dataclass(frozen=True)
class FieldSpec:
    name: str
    props_xml: str
    red_bodies: tuple[str, ...]
    red_geom_hues: dict[str, float]
    hinge_joints: tuple[str, ...]
    counts: dict[str, int]


def resolve_preset(preset: str | None = None) -> str:
    name = DEFAULT_PRESET if preset is None else str(preset)
    if name not in PRESETS:
        known = ", ".join(sorted(PRESETS))
        raise ValueError(f"unknown field preset {name!r}; expected one of: {known}")
    if not PRESETS[name]["available"]:
        raise NotImplementedError(f"field preset {name!r} requires the P2B official field conversion; use {DEFAULT_PRESET!r}")
    return name


def _pin_xml(index: int, x: float, y: float) -> tuple[str, str, str]:
    name = f"pin{index}"
    geom = f"{name}_geom"
    xml = (
        f'  <body name="{name}" pos="{x:.3f} {y:.3f} {PIN_HEIGHT / 2.0:.4f}">\n'
        f'    <freejoint name="{name}_joint"/>\n'
        f'    <geom name="{geom}" type="cylinder" size="{PIN_RADIUS:.4f} {PIN_HEIGHT / 2.0:.4f}" '
        f'mass="{PIN_MASS}" friction="0.6 0.005 0.0001" material="red"/>\n'
        f"  </body>"
    )
    return name, geom, xml


def _cup_quat(azimuth: float, tilt: float) -> str:
    half_yaw = azimuth / 2.0
    half_tilt = tilt / 2.0
    w = math.cos(half_yaw) * math.cos(half_tilt)
    x = -math.sin(half_yaw) * math.sin(half_tilt)
    y = math.cos(half_yaw) * math.sin(half_tilt)
    z = math.cos(half_tilt) * math.sin(half_yaw)
    return f"{w:.6f} {x:.6f} {y:.6f} {z:.6f}"


def _cup_xml(name: str, x: float, y: float, material: str) -> tuple[str, list[str]]:
    tilt = math.atan2(CUP_TOP_RADIUS - CUP_BOTTOM_RADIUS, CUP_HEIGHT)
    mid_radius = (CUP_BOTTOM_RADIUS + CUP_TOP_RADIUS) / 2.0
    half_height = (CUP_HEIGHT / math.cos(tilt)) / 2.0
    half_thick = CUP_WALL_THICKNESS / 2.0
    half_tangent = mid_radius * math.tan(math.pi / CUP_SEGMENTS) * 1.05
    base_half = CUP_BASE_THICKNESS / 2.0
    wall_mass = CUP_MASS * 0.85 / CUP_SEGMENTS
    base_mass = CUP_MASS * 0.15
    geoms = [f"{name}_base"]
    rows = [
        f'  <body name="{name}" pos="{x:.3f} {y:.3f} 0">',
        f'    <freejoint name="{name}_joint"/>',
        f'    <geom name="{name}_base" type="cylinder" size="{CUP_BOTTOM_RADIUS:.5f} {base_half:.5f}" '
        f'pos="0 0 {base_half:.5f}" mass="{base_mass:.6f}" friction="0.5 0.005 0.0001" material="{material}"/>',
    ]
    for index in range(CUP_SEGMENTS):
        azimuth = 2.0 * math.pi * index / CUP_SEGMENTS
        px = mid_radius * math.cos(azimuth)
        py = mid_radius * math.sin(azimuth)
        quat = _cup_quat(azimuth, tilt)
        geom = f"{name}_wall_{index}"
        geoms.append(geom)
        rows.append(
            f'    <geom name="{geom}" type="box" size="{half_thick:.5f} {half_tangent:.5f} {half_height:.5f}" '
            f'pos="{px:.5f} {py:.5f} {CUP_HEIGHT / 2.0:.5f}" quat="{quat}" mass="{wall_mass:.6f}" '
            f'friction="0.5 0.005 0.0001" material="{material}"/>'
        )
    rows.append("  </body>")
    return "\n".join(rows), geoms


def _goal_xml() -> tuple[str, str, str]:
    geom = "goal_geom"
    xml = (
        f'  <body name="goal" pos="{GOAL_POSITION[0]:.3f} {GOAL_POSITION[1]:.3f} {GOAL_SIZE[2] / 2.0:.4f}">\n'
        f'    <freejoint name="goal_joint"/>\n'
        f'    <geom name="{geom}" type="box" size="{GOAL_SIZE[0] / 2.0:.4f} {GOAL_SIZE[1] / 2.0:.4f} {GOAL_SIZE[2] / 2.0:.4f}" '
        f'mass="{GOAL_MASS}" friction="0.5 0.005 0.0001" material="red"/>\n'
        f"  </body>"
    )
    return "goal", geom, xml


def _toggle_xml() -> tuple[str, str, str]:
    geom = "toggle_paddle_geom"
    hinge_x = TOGGLE_POSITION[0] - TOGGLE_PADDLE_SIZE[0] / 2.0
    xml = (
        f'  <body name="toggle_paddle" pos="{hinge_x:.3f} {TOGGLE_POSITION[1]:.3f} 0">\n'
        f'    <joint name="toggle_hinge" type="hinge" axis="0 1 0" range="-1.4 0.1" damping="0.05" frictionloss="0.25"/>\n'
        f'    <geom name="{geom}" type="box" size="{TOGGLE_PADDLE_SIZE[0] / 2.0:.4f} {TOGGLE_PADDLE_SIZE[1] / 2.0:.4f} '
        f'{TOGGLE_PADDLE_SIZE[2] / 2.0:.4f}" pos="{TOGGLE_PADDLE_SIZE[0] / 2.0:.4f} 0 {TOGGLE_PADDLE_SIZE[2] / 2.0:.4f}" '
        f'mass="{TOGGLE_PADDLE_MASS}" friction="0.5 0.005 0.0001" material="red"/>\n'
        f"  </body>"
    )
    return "toggle_paddle", geom, xml


@lru_cache(maxsize=None)
def _fast_dev_spec() -> FieldSpec:
    rows = ['  <geom name="mat" type="plane" size="6 6 0.1" condim="3" friction="0.9 0.005 0.0001" material="mat"/>']
    red_bodies: list[str] = []
    red_geom_hues: dict[str, float] = {}
    for index, (x, y) in enumerate(PIN_POSITIONS, start=1):
        name, geom, xml = _pin_xml(index, x, y)
        rows.append(xml)
        red_bodies.append(name)
        red_geom_hues[geom] = RED_HUE
    for name, (x, y), material in CUP_LAYOUT:
        xml, geoms = _cup_xml(name, x, y, material)
        rows.append(xml)
        if material == "red":
            red_bodies.append(name)
            for geom in geoms:
                red_geom_hues[geom] = RED_HUE
    goal_name, goal_geom, goal_xml = _goal_xml()
    rows.append(goal_xml)
    red_bodies.append(goal_name)
    red_geom_hues[goal_geom] = RED_HUE
    toggle_name, toggle_geom, toggle_xml = _toggle_xml()
    rows.append(toggle_xml)
    red_bodies.append(toggle_name)
    red_geom_hues[toggle_geom] = RED_HUE
    return FieldSpec(
        name="fast_dev",
        props_xml="\n".join(rows),
        red_bodies=tuple(red_bodies),
        red_geom_hues=red_geom_hues,
        hinge_joints=("toggle_hinge",),
        counts=dict(PRESETS["fast_dev"]["counts"]),
    )


def _spec(preset: str | None = None) -> FieldSpec:
    name = resolve_preset(preset)
    if name == "fast_dev":
        return _fast_dev_spec()
    raise NotImplementedError(f"field preset {name!r} has no builder yet")


def props_xml(preset: str | None = None) -> str:
    return _spec(preset).props_xml


def assets_xml(preset: str | None = None) -> str:
    resolve_preset(preset)
    return _ASSET_XML


def red_bodies(preset: str | None = None) -> tuple[str, ...]:
    return _spec(preset).red_bodies


def red_prop_geoms(preset: str | None = None) -> dict[str, float]:
    return dict(_spec(preset).red_geom_hues)


def hinge_joints(preset: str | None = None) -> tuple[str, ...]:
    return _spec(preset).hinge_joints


def preset_counts(preset: str | None = None) -> dict[str, int]:
    return dict(_spec(preset).counts)
