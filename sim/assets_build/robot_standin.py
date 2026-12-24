"""Parametric stand-in robot solids with mass properties from build123d + trimesh.

Every dimension and mass here is an ASSUMED stand-in value until the real robot
is measured (see docs/ASSUMPTIONS.md). Inertia is never hand-entered: each part
solid is exported to a dense STL and its inertia tensor comes from trimesh's
moment-of-inertia integration at the part density.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import trimesh
from build123d import Box, Cylinder, export_stl

STL_CACHE = Path(os.environ.get("SIM_STL_CACHE", Path(tempfile.gettempdir()) / "sim_stl"))

CHASSIS_MASS = 4.2
WHEEL_MASS = 0.15
LIFT_ARM_MASS = 0.45
CLAW_MASS = 0.2
TOGGLER_MASS = 0.25

CHASSIS_SIZE = (0.44, 0.44, 0.08)
WHEEL_RADIUS = 0.041275
WHEEL_WIDTH = 0.035
LIFT_ARM_SIZE = (0.38, 0.04, 0.04)
CLAW_FINGER_SIZE = (0.015, 0.05, 0.06)
TOGGLER_SIZE = (0.16, 0.06, 0.06)


def _mass_properties(name: str, solid, mass: float) -> dict:
    STL_CACHE.mkdir(parents=True, exist_ok=True)
    stl_path = STL_CACHE / f"{name}.stl"
    export_stl(solid, stl_path, tolerance=0.0005)
    mesh = trimesh.load(stl_path)
    volume = float(abs(mesh.volume))
    mesh.density = mass / volume
    props = mesh.mass_properties
    inertia = props.inertia
    return {
        "mass": float(props.mass),
        "com": [float(v) for v in props.center_mass],
        "fullinertia": [
            float(inertia[0][0]),
            float(inertia[1][1]),
            float(inertia[2][2]),
            float(inertia[0][1]),
            float(inertia[0][2]),
            float(inertia[1][2]),
        ],
    }


def chassis_properties() -> dict:
    solid = Box(*CHASSIS_SIZE)
    return _mass_properties("chassis", solid, CHASSIS_MASS)


def wheel_properties() -> dict:
    solid = Cylinder(radius=WHEEL_RADIUS, height=WHEEL_WIDTH)
    return _mass_properties("wheel", solid, WHEEL_MASS)


def lift_arm_properties() -> dict:
    solid = Box(*LIFT_ARM_SIZE)
    return _mass_properties("lift_arm", solid, LIFT_ARM_MASS)


def claw_properties() -> dict:
    solid = Box(*CLAW_FINGER_SIZE)
    return _mass_properties("claw", solid, CLAW_MASS)


def toggler_properties() -> dict:
    solid = Box(*TOGGLER_SIZE)
    return _mass_properties("toggler", solid, TOGGLER_MASS)
