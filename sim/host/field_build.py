"""Field presets for the MuJoCo world.

`fast_dev` is the Mini-Sandbox: mat, three Pins, three Cups, one Goal, and one
hinged Toggle. `full_match` is the official Override field: 56 Cups, 63 Pins,
9 Goals, and 4 Toggles on a 12 ft x 12 ft mat. Element dimensions come from the
game manual Appendix A; the layout is an approximate official-style arrangement
(cup/pin zones, a 3x3 goal grid, diagonal toggles) because the staged field STEP
carries no per-instance placement transforms. Placements are ASSUMED until
extracted from the official field CAD. Hues match the robot's autons.cpp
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

FULL_MATCH_FIELD_SIZE = 3.6576
CUP_FULL_HEIGHT = 0.1645
CUP_FULL_TOP_RADIUS = 0.0401
CUP_FULL_BOTTOM_RADIUS = 0.0295
CUP_FULL_MASS = 0.06
PIN_FULL_HEIGHT = 0.165
PIN_FULL_RADIUS = 0.0302
PIN_FULL_MASS = 0.10
GOAL_FULL_SHORT_SIZE = (0.14, 0.14, 0.083)
GOAL_FULL_TALL_SIZE = (0.14, 0.14, 0.223)
GOAL_FULL_MASS = 1.5
TOGGLE_FULL_SIZE = (0.20, 0.05, 0.15)
TOGGLE_FULL_MASS = 0.30

FULL_MATCH_ZONES = {
    "red": (0.30, 1.30, -1.50, 1.50),
    "neutral": (1.55, 2.15, -1.50, 1.50),
    "blue": (2.40, 3.40, -1.50, 1.50),
}
FULL_MATCH_ZONE_COUNTS = {
    "red": {"cups": 18, "pins": 21},
    "neutral": {"cups": 20, "pins": 21},
    "blue": {"cups": 18, "pins": 21},
}
FULL_MATCH_ZONE_MATERIALS = {
    "red": ("red", "red"),
    "neutral": ("gray", "yellow"),
    "blue": ("gray", "blue"),
}

RED_HUE = 0.0
NEUTRAL_HUE = 120.0

DEFAULT_PRESET = "fast_dev"
PRESETS = {
    "fast_dev": {
        "available": True,
        "counts": {"cups": 3, "pins": 3, "goals": 1, "toggles": 1},
    },
    "full_match": {
        "available": True,
        "counts": {"cups": 56, "pins": 63, "goals": 9, "toggles": 4},
    },
}

_ASSET_XML = """
  <asset>
    <material name="mat" rgba="0.35 0.35 0.38 1"/>
    <material name="red" rgba="0.85 0.1 0.1 1"/>
    <material name="blue" rgba="0.1 0.25 0.85 1"/>
    <material name="yellow" rgba="0.9 0.8 0.1 1"/>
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
        raise NotImplementedError(f"field preset {name!r} is not built yet; use {DEFAULT_PRESET!r}")
    return name


def _pin_xml(index: int, x: float, y: float, *, height: float = PIN_HEIGHT, radius: float = PIN_RADIUS, mass: float = PIN_MASS, material: str = "red") -> tuple[str, str, str]:
    name = f"pin{index}"
    geom = f"{name}_geom"
    xml = (
        f'  <body name="{name}" pos="{x:.3f} {y:.3f} {height / 2.0:.4f}">\n'
        f'    <freejoint name="{name}_joint"/>\n'
        f'    <geom name="{geom}" type="cylinder" size="{radius:.4f} {height / 2.0:.4f}" '
        f'mass="{mass}" friction="0.6 0.005 0.0001" material="{material}"/>\n'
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


def _cup_xml(name: str, x: float, y: float, material: str, *, height: float = CUP_HEIGHT, bottom_radius: float = CUP_BOTTOM_RADIUS, top_radius: float = CUP_TOP_RADIUS, mass: float = CUP_MASS) -> tuple[str, list[str]]:
    tilt = math.atan2(top_radius - bottom_radius, height)
    mid_radius = (bottom_radius + top_radius) / 2.0
    half_height = (height / math.cos(tilt)) / 2.0
    half_thick = CUP_WALL_THICKNESS / 2.0
    half_tangent = mid_radius * math.tan(math.pi / CUP_SEGMENTS) * 1.05
    base_half = CUP_BASE_THICKNESS / 2.0
    wall_mass = mass * 0.85 / CUP_SEGMENTS
    base_mass = mass * 0.15
    geoms = [f"{name}_base"]
    rows = [
        f'  <body name="{name}" pos="{x:.3f} {y:.3f} 0">',
        f'    <freejoint name="{name}_joint"/>',
        f'    <geom name="{name}_base" type="cylinder" size="{bottom_radius:.5f} {base_half:.5f}" '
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
            f'pos="{px:.5f} {py:.5f} {height / 2.0:.5f}" quat="{quat}" mass="{wall_mass:.6f}" '
            f'friction="0.5 0.005 0.0001" material="{material}"/>'
        )
    rows.append("  </body>")
    return "\n".join(rows), geoms


def _goal_xml(name: str, x: float, y: float, *, size: tuple = GOAL_SIZE, mass: float = GOAL_MASS, material: str = "red", dynamic: bool = True) -> tuple[str, str, str]:
    geom = f"{name}_geom"
    joint = f'    <freejoint name="{name}_joint"/>\n' if dynamic else ""
    xml = (
        f'  <body name="{name}" pos="{x:.3f} {y:.3f} {size[2] / 2.0:.4f}">\n'
        f"{joint}"
        f'    <geom name="{geom}" type="box" size="{size[0] / 2.0:.4f} {size[1] / 2.0:.4f} {size[2] / 2.0:.4f}" '
        f'mass="{mass}" friction="0.5 0.005 0.0001" material="{material}"/>\n'
        f"  </body>"
    )
    return name, geom, xml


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


def _static_box(name: str, x: float, y: float, size: tuple, mass: float, material: str) -> tuple[str, str, str]:
    geom = f"{name}_geom"
    xml = (
        f'  <body name="{name}" pos="{x:.3f} {y:.3f} {size[2] / 2.0:.4f}">\n'
        f'    <geom name="{geom}" type="box" size="{size[0] / 2.0:.4f} {size[1] / 2.0:.4f} {size[2] / 2.0:.4f}" '
        f'mass="{mass}" friction="0.5 0.005 0.0001" material="{material}"/>\n'
        f"  </body>"
    )
    return name, geom, xml


def _scatter(zone: tuple, n_cups: int, n_pins: int) -> tuple[list, list]:
    x0, x1, y0, y1 = zone
    total = n_cups + n_pins
    cols = max(1, math.ceil(math.sqrt(total * (x1 - x0) / max(y1 - y0, 1e-6))))
    rows = math.ceil(total / cols)
    cups: list = []
    pins: list = []
    for i in range(total):
        row, col = divmod(i, cols)
        x = x0 + (x1 - x0) * (col + 0.5) / cols
        y = y0 + (y1 - y0) * (row + 0.5) / rows
        if len(cups) < n_cups and (len(pins) >= n_pins or (i + len(cups)) % 2 == 0):
            cups.append((x, y))
        else:
            pins.append((x, y))
    return cups, pins


FULL_MATCH_GOALS = (
    ("goal_red_1", (0.70, -0.95), "red", GOAL_FULL_SHORT_SIZE),
    ("goal_red_2", (0.70, 0.95), "red", GOAL_FULL_SHORT_SIZE),
    ("goal_blue_1", (2.96, -0.95), "blue", GOAL_FULL_SHORT_SIZE),
    ("goal_blue_2", (2.96, 0.95), "blue", GOAL_FULL_SHORT_SIZE),
    ("goal_neutral_1", (0.70, 0.0), "gray", GOAL_FULL_SHORT_SIZE),
    ("goal_neutral_2", (2.96, 0.0), "gray", GOAL_FULL_SHORT_SIZE),
    ("goal_neutral_3", (1.83, -0.95), "gray", GOAL_FULL_SHORT_SIZE),
    ("goal_neutral_4", (1.83, 0.95), "gray", GOAL_FULL_SHORT_SIZE),
    ("goal_neutral_tall", (1.83, 0.0), "gray", GOAL_FULL_TALL_SIZE),
)
FULL_MATCH_TOGGLES = (
    ("toggle_1", (1.10, -1.30)),
    ("toggle_2", (1.10, 1.30)),
    ("toggle_3", (2.55, -1.30)),
    ("toggle_4", (2.55, 1.30)),
)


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
    goal_name, goal_geom, goal_xml = _goal_xml("goal", *GOAL_POSITION)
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


@lru_cache(maxsize=None)
def _full_match_spec() -> FieldSpec:
    rows = [f'  <geom name="mat" type="plane" size="{FULL_MATCH_FIELD_SIZE} {FULL_MATCH_FIELD_SIZE} 0.1" condim="3" friction="0.9 0.005 0.0001" material="mat"/>']
    red_bodies: list[str] = []
    red_geom_hues: dict[str, float] = {}
    pin_index = 0
    cup_index = 0
    for zone_name in ("red", "neutral", "blue"):
        zone = FULL_MATCH_ZONES[zone_name]
        counts = FULL_MATCH_ZONE_COUNTS[zone_name]
        cup_material, pin_material = FULL_MATCH_ZONE_MATERIALS[zone_name]
        cups, pins = _scatter(zone, counts["cups"], counts["pins"])
        for x, y in cups:
            cup_index += 1
            cup_name = f"cup{cup_index}"
            xml, geoms = _cup_xml(
                cup_name, x, y, cup_material,
                height=CUP_FULL_HEIGHT, bottom_radius=CUP_FULL_BOTTOM_RADIUS, top_radius=CUP_FULL_TOP_RADIUS, mass=CUP_FULL_MASS,
            )
            rows.append(xml)
            if cup_material == "red":
                red_bodies.append(cup_name)
                for geom in geoms:
                    red_geom_hues[geom] = RED_HUE
        for x, y in pins:
            pin_index += 1
            name, geom, xml = _pin_xml(pin_index, x, y, height=PIN_FULL_HEIGHT, radius=PIN_FULL_RADIUS, mass=PIN_FULL_MASS, material=pin_material)
            rows.append(xml)
            if pin_material == "red":
                red_bodies.append(name)
                red_geom_hues[geom] = RED_HUE
    for name, (x, y), material, size in FULL_MATCH_GOALS:
        goal_name, goal_geom, goal_xml = _goal_xml(name, x, y, size=size, mass=GOAL_FULL_MASS, material=material, dynamic=False)
        rows.append(goal_xml)
        if material == "red":
            red_bodies.append(goal_name)
            red_geom_hues[goal_geom] = RED_HUE
    for name, (x, y) in FULL_MATCH_TOGGLES:
        toggle_name, toggle_geom, toggle_xml = _static_box(name, x, y, TOGGLE_FULL_SIZE, TOGGLE_FULL_MASS, "gray")
        rows.append(toggle_xml)
    return FieldSpec(
        name="full_match",
        props_xml="\n".join(rows),
        red_bodies=tuple(red_bodies),
        red_geom_hues=red_geom_hues,
        hinge_joints=(),
        counts=dict(PRESETS["full_match"]["counts"]),
    )


def _spec(preset: str | None = None) -> FieldSpec:
    name = resolve_preset(preset)
    if name == "fast_dev":
        return _fast_dev_spec()
    if name == "full_match":
        return _full_match_spec()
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