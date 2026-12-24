"""fast_dev field props: mat, three Pins, one hinged Toggle, one Goal.

All prop dimensions, masses, and placements are ASSUMED stand-in values for the
Override Mini-Sandbox until official field CAD lands (P2B). Hues are chosen to
match the thresholds in the robot's autons.cpp: red props read hue 0, neutral
surroundings read hue 120.
"""
from __future__ import annotations

PIN_RADIUS = 0.02
PIN_HEIGHT = 0.09
PIN_MASS = 0.08
GOAL_SIZE = (0.22, 0.22, 0.30)
GOAL_MASS = 1.2
TOGGLE_PADDLE_SIZE = (0.24, 0.04, 0.20)
TOGGLE_PADDLE_MASS = 0.12

PIN_POSITIONS = [(0.52, 0.0), (0.30, -0.40), (0.30, 0.40)]
GOAL_POSITION = (1.00, 0.35)
TOGGLE_POSITION = (-0.55, 0.0)

RED_HUE = 0.0
NEUTRAL_HUE = 120.0

_PROPS_XML = """
  <geom name="mat" type="plane" size="6 6 0.1" condim="3" friction="0.9 0.005 0.0001" material="mat"/>
  <body name="pin1" pos="{pin1_x} {pin1_y} {pin_z}">
    <freejoint name="pin1_joint"/>
    <geom name="pin1_geom" type="cylinder" size="{pin_r} {pin_halfh}" mass="{pin_mass}" friction="0.6 0.005 0.0001" material="red"/>
  </body>
  <body name="pin2" pos="{pin2_x} {pin2_y} {pin_z}">
    <freejoint name="pin2_joint"/>
    <geom name="pin2_geom" type="cylinder" size="{pin_r} {pin_halfh}" mass="{pin_mass}" friction="0.6 0.005 0.0001" material="red"/>
  </body>
  <body name="pin3" pos="{pin3_x} {pin3_y} {pin_z}">
    <freejoint name="pin3_joint"/>
    <geom name="pin3_geom" type="cylinder" size="{pin_r} {pin_halfh}" mass="{pin_mass}" friction="0.6 0.005 0.0001" material="red"/>
  </body>
  <body name="goal" pos="{goal_x} {goal_y} {goal_z}">
    <freejoint name="goal_joint"/>
    <geom name="goal_geom" type="box" size="{goal_hx} {goal_hy} {goal_hz}" mass="{goal_mass}" friction="0.5 0.005 0.0001" material="red"/>
  </body>
  <body name="toggle_paddle" pos="{toggle_hinge_x} {toggle_y} 0">
    <joint name="toggle_hinge" type="hinge" axis="0 1 0" range="-1.4 0.1" damping="0.05" frictionloss="0.25"/>
    <geom name="toggle_paddle_geom" type="box" size="{paddle_hx} {paddle_hy} {paddle_hz}" pos="{paddle_hx} 0 {paddle_hz}" mass="{paddle_mass}" friction="0.5 0.005 0.0001" material="red"/>
  </body>
"""

_ASSET_XML = """
  <asset>
    <material name="mat" rgba="0.35 0.35 0.38 1"/>
    <material name="red" rgba="0.85 0.1 0.1 1"/>
    <material name="gray" rgba="0.5 0.5 0.5 1"/>
    <material name="black" rgba="0.15 0.15 0.15 1"/>
  </asset>
"""


def props_xml() -> str:
    pin_z = PIN_HEIGHT / 2.0
    return _PROPS_XML.format(
        pin1_x=f"{PIN_POSITIONS[0][0]:.3f}",
        pin1_y=f"{PIN_POSITIONS[0][1]:.3f}",
        pin2_x=f"{PIN_POSITIONS[1][0]:.3f}",
        pin2_y=f"{PIN_POSITIONS[1][1]:.3f}",
        pin3_x=f"{PIN_POSITIONS[2][0]:.3f}",
        pin3_y=f"{PIN_POSITIONS[2][1]:.3f}",
        pin_z=f"{pin_z:.4f}",
        pin_r=f"{PIN_RADIUS:.4f}",
        pin_halfh=f"{PIN_HEIGHT / 2.0:.4f}",
        pin_mass=f"{PIN_MASS}",
        goal_x=f"{GOAL_POSITION[0]:.3f}",
        goal_y=f"{GOAL_POSITION[1]:.3f}",
        goal_z=f"{GOAL_SIZE[2] / 2.0:.4f}",
        goal_hx=f"{GOAL_SIZE[0] / 2.0:.4f}",
        goal_hy=f"{GOAL_SIZE[1] / 2.0:.4f}",
        goal_hz=f"{GOAL_SIZE[2] / 2.0:.4f}",
        goal_mass=f"{GOAL_MASS}",
        toggle_hinge_x=f"{TOGGLE_POSITION[0] - TOGGLE_PADDLE_SIZE[0] / 2.0:.3f}",
        toggle_y=f"{TOGGLE_POSITION[1]:.3f}",
        paddle_hx=f"{TOGGLE_PADDLE_SIZE[0] / 2.0:.4f}",
        paddle_hy=f"{TOGGLE_PADDLE_SIZE[1] / 2.0:.4f}",
        paddle_hz=f"{TOGGLE_PADDLE_SIZE[2] / 2.0:.4f}",
        paddle_mass=f"{TOGGLE_PADDLE_MASS}",
    )


def assets_xml() -> str:
    return _ASSET_XML


def red_prop_geoms() -> dict:
    return {
        "pin1_geom": RED_HUE,
        "pin2_geom": RED_HUE,
        "pin3_geom": RED_HUE,
        "goal_geom": RED_HUE,
        "toggle_paddle_geom": RED_HUE,
    }
