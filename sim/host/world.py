"""MuJoCo world for the 23568S stand-in robot on a field preset.

Robot geometry and inertia come from build123d solids (sim/assets_build/
robot_standin.py); field props from field_build.py. `World` reads
`field.preset` from calibration.yaml unless an explicit preset is passed. All
stand-in dimensions and masses are ASSUMED until the real robot is measured.

Port map (gain = sign of the robot.yaml port entry, the wiring mirror):
  drive   19, 20 (left), 15, 14 (right) -> wheel hinges, ratio 60/36 motor:wheel, blue cartridge
  lift     9, 10 -> single lift hinge (DR4B stand-in), ratio 6x84/12 (red cartridge x external), red cartridge
  toggler  2     -> rear paddle hinge, ratio 6 (red cartridge), red cartridge
Optical sensor is assumed front-mounted: red props inside a forward cone report
hue 0 with proximity from distance, everything else reports the neutral hue.
`match.heading_offset_deg` only offsets the reported IMU heading/yaw; the
physical robot pose and all dynamics are unchanged.
"""
from __future__ import annotations

import math
from pathlib import Path

import mujoco
import numpy as np
import yaml

from assets_build import robot_standin
from host import field_build

TICKS_PER_MOTOR_REV = 500.0

DRIVE_RATIO = 60.0 / 36.0
LIFT_RATIO = (84.0 / 12.0) * 6.0
TOGGLER_RATIO = 6.0

PORT_GAIN = {19: -1.0, 20: -1.0, 15: 1.0, 14: 1.0, 9: 1.0, 10: -1.0, 2: 1.0}
PORT_JOINT = {
    19: "wheel_l_front",
    20: "wheel_l_rear",
    15: "wheel_r_front",
    14: "wheel_r_rear",
    9: "lift",
    10: "lift",
    2: "toggler",
}
PORT_RATIO = {19: DRIVE_RATIO, 20: DRIVE_RATIO, 15: DRIVE_RATIO, 14: DRIVE_RATIO, 9: LIFT_RATIO, 10: LIFT_RATIO, 2: TOGGLER_RATIO}

DRIVE_PORTS = (19, 20, 15, 14)
LIFT_PORTS = (9, 10)
TOGGLER_PORTS = (2,)
ALL_PORTS = DRIVE_PORTS + LIFT_PORTS + TOGGLER_PORTS

ROBOT_JOINT_NAMES = (
    "wheel_l_front",
    "wheel_l_rear",
    "wheel_r_front",
    "wheel_r_rear",
    "wheel_idle_0",
    "wheel_idle_1",
    "lift",
    "claw",
    "toggler",
)

WHEEL_X = {19: 0.15, 15: 0.15, 20: -0.15, 14: -0.15}
WHEEL_Y = {19: -0.22, 15: 0.22, 20: -0.22, 14: 0.22}
IDLE_WHEEL_X = (0.0,)
IDLE_WHEEL_Y = (-0.22, 0.22)

CHASSIS_Z = 0.07
CHASSIS_HALF_H = robot_standin.CHASSIS_SIZE[2] / 2.0
WHEEL_Z = robot_standin.WHEEL_RADIUS - CHASSIS_Z

LIFT_SHOULDER = (0.19, 0.0, 0.05)
CLAW_HINGE = (0.32, 0.0, 0.0)
TOGGLER_HINGE = (-0.22, 0.0, 0.0)

CLAW_OPEN_ANGLE = 1.2
CLAW_CLOSED_ANGLE = 0.0
CLAW_KP = 2.5
CLAW_KD = 0.06
CLAW_TAU_MAX = 6.0

OPTICAL_RANGE_M = 0.6
OPTICAL_COS_LIMIT = 0.90

RobotBodyTemplate = """
    <body name="lift_arm" pos="{sx} {sy} {sz}">
      <joint name="lift" type="hinge" axis="0 -1 0" range="0 1.6" damping="0.01" frictionloss="{lift_friction}" armature="0.01"/>
      <inertial pos="{com}" mass="{mass}" fullinertia="{inertia}"/>
      <geom name="arm_geom" type="box" size="0.19 0.02 0.02" pos="0.19 0 0" friction="0.4 0.005 0.0001" material="gray"/>
      <geom name="claw_jaw" type="box" size="0.0075 0.025 0.03" pos="0.36 0 -0.05" friction="1.2 0.005 0.0001" material="gray"/>
      <body name="claw_finger" pos="{cx} {cy} {cz}">
        <joint name="claw" type="hinge" axis="0 1 0" range="-0.05 1.3" damping="0.02"/>
        <inertial pos="{fcom}" mass="{fmass}" fullinertia="{finertia}"/>
        <geom name="claw_finger_geom" type="box" size="0.0075 0.025 0.03" pos="0 0 -0.03" friction="1.2 0.005 0.0001" material="gray"/>
      </body>
    </body>
    <body name="toggler_paddle" pos="{tx} {ty} {tz}">
      <joint name="toggler" type="hinge" axis="0 1 0" range="-0.35 0.5" damping="0.02" frictionloss="0.05"/>
      <inertial pos="{tcom}" mass="{tmass}" fullinertia="{tinertia}"/>
      <geom name="toggler_geom" type="box" size="0.08 0.03 0.03" pos="-0.08 0 0.06" friction="0.5 0.005 0.0001" material="gray"/>
    </body>
"""

_WHEEL_TEMPLATE = """
    <body name="{name}_body" pos="{x} {y} {z}">
      <joint name="{name}" type="hinge" axis="0 1 0" damping="0.001"/>
      <inertial pos="0 0 0" mass="{mass}" fullinertia="{inertia}"/>
      <geom name="{name}_geom" type="cylinder" size="{radius} {halfw}" quat="0.7071068 0.7071068 0 0" friction="0.9 0.005 0.0001" material="black"/>
    </body>
"""

_XML_TEMPLATE = """
<mujoco model="{model}">
  <compiler angle="radian"/>
  <option timestep="{timestep}" integrator="implicitfast" impratio="10" noslip_iterations="3" noslip_tolerance="1e-6"/>
  {assets}
  <worldbody>
    {props}
    <body name="chassis" pos="0 0 {chassis_z}">
      <freejoint name="root"/>
      <inertial pos="{ccom}" mass="{cmass}" fullinertia="{cinertia}"/>
      <geom name="body_geom" type="box" size="0.22 0.22 {chassis_hh}" friction="0.4 0.005 0.0001" material="gray"/>
      {wheels}
      {mechanisms}
    </body>
  </worldbody>
  <contact>
    {pairs}
  </contact>
</mujoco>
"""


class World:
    """Physics world producing Frame sensor fields from joints, IMU, and props."""

    def __init__(
        self,
        sim_dir: Path | None = None,
        preset: str | None = None,
        heading_offset_deg: float | None = None,
    ) -> None:
        sim_dir = Path(sim_dir) if sim_dir else Path(__file__).resolve().parents[1]
        self._sim_dir = sim_dir
        calib = yaml.safe_load((sim_dir / "config" / "calibration.yaml").read_text())
        self.calib = calib
        match_cfg = calib.get("match") or {}
        if not isinstance(match_cfg, dict):
            raise ValueError("calibration match section must be a mapping")
        offset = match_cfg.get("heading_offset_deg", 0.0) if heading_offset_deg is None else heading_offset_deg
        self.heading_offset_deg = float(offset)
        if not -180.0 <= self.heading_offset_deg <= 180.0:
            raise ValueError("heading_offset_deg must be within [-180, 180]")
        requested_preset = preset if preset is not None else calib.get("field", {}).get("preset")
        self.preset = field_build.resolve_preset(requested_preset)
        self.timestep_s = float(calib["timestep_s"])
        self.seed = int(calib["seed"])
        self.torque_constant = float(calib["motors"]["torque_constant_nm_per_amp"])
        self.drivetrain_watts_max = float(calib["power"]["drivetrain_watts_max"])
        self.total_watts_max = float(calib["power"]["total_watts_max"])
        self.imu_noise_deg = float(calib["sensors"]["imu_heading_noise_deg"])
        self.motor_resistance_ohm = 3.0
        self.max_current_a = 2.5
        self.back_emf_constant = self.torque_constant

        self.wheel_order = (19, 15, 20, 14)
        self.tick_scale = TICKS_PER_MOTOR_REV / (2.0 * math.pi)
        self.current_voltage = {port: 0.0 for port in ALL_PORTS}
        self.adi_out = 0
        self._last_currents = {port: 0.0 for port in ALL_PORTS}
        self.rng = np.random.default_rng(self.seed)

        self.model = mujoco.MjModel.from_xml_string(self._build_mjcf())
        self.data = mujoco.MjData(self.model)

        def joint_id(name: str) -> int:
            found = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, name)
            if found < 0:
                raise ValueError(f"joint {name!r} missing from MJCF")
            return found

        joint_names = (
            set(PORT_JOINT.values())
            | {"claw"}
            | set(ROBOT_JOINT_NAMES)
            | set(field_build.hinge_joints(self.preset))
        )
        self._joint_dof = {
            name: self.model.jnt_dofadr[joint_id(name)]
            for name in sorted(joint_names)
        }
        self._joint_qpos = {
            name: self.model.jnt_qposadr[joint_id(name)]
            for name in sorted(joint_names)
        }
        self._red_bodies = [
            mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_XBODY, body)
            for body in field_build.red_bodies(self.preset)
        ]
        self._chassis_bid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_XBODY, "chassis")
        chassis_qposadr = self.model.jnt_qposadr[self.model.body_jntadr[self._chassis_bid]]
        self._chassis_quat = slice(chassis_qposadr + 3, chassis_qposadr + 7)
        self.data.qpos[self._joint_qpos["claw"]] = CLAW_OPEN_ANGLE
        mujoco.mj_forward(self.model, self.data)

    def _build_mjcf(self) -> str:
        chassis = robot_standin.chassis_properties()
        arm = robot_standin.lift_arm_properties()
        claw = robot_standin.claw_properties()
        toggler = robot_standin.toggler_properties()
        wheel = robot_standin.wheel_properties()

        wheels = []
        for port in self.wheel_order:
            wheels.append(
                _WHEEL_TEMPLATE.format(
                    name=PORT_JOINT[port],
                    x=f"{WHEEL_X[port]:.3f}",
                    y=f"{WHEEL_Y[port]:.3f}",
                    z=f"{WHEEL_Z:.5f}",
                    mass=f"{wheel['mass']:.6f}",
                    inertia=" ".join(f"{v:.8f}" for v in wheel["fullinertia"]),
                    radius=f"{robot_standin.WHEEL_RADIUS:.5f}",
                    halfw=f"{robot_standin.WHEEL_WIDTH / 2.0:.4f}",
                )
            )
        for index, y in enumerate(IDLE_WHEEL_Y):
            wheels.append(
                _WHEEL_TEMPLATE.format(
                    name=f"wheel_idle_{index}",
                    x=f"{IDLE_WHEEL_X[0]:.3f}",
                    y=f"{y:.3f}",
                    z=f"{WHEEL_Z:.5f}",
                    mass=f"{wheel['mass']:.6f}",
                    inertia=" ".join(f"{v:.8f}" for v in wheel["fullinertia"]),
                    radius=f"{robot_standin.WHEEL_RADIUS:.5f}",
                    halfw=f"{robot_standin.WHEEL_WIDTH / 2.0:.4f}",
                )
            )

        mechanisms = RobotBodyTemplate.format(
            sx=f"{LIFT_SHOULDER[0]:.3f}",
            sy=f"{LIFT_SHOULDER[1]:.3f}",
            sz=f"{LIFT_SHOULDER[2]:.3f}",
            lift_friction="1.5",
            com=" ".join(f"{v:.6f}" for v in arm["com"]),
            mass=f"{arm['mass']:.6f}",
            inertia=" ".join(f"{v:.8f}" for v in arm["fullinertia"]),
            ahx=f"{robot_standin.LIFT_ARM_SIZE[0] / 2.0:.4f}",
            ahy=f"{robot_standin.LIFT_ARM_SIZE[1] / 2.0:.4f}",
            ahz=f"{robot_standin.LIFT_ARM_SIZE[2] / 2.0:.4f}",
            apx=f"{robot_standin.LIFT_ARM_SIZE[0] / 2.0:.4f}",
            cx=f"{CLAW_HINGE[0]:.3f}",
            cy=f"{CLAW_HINGE[1]:.3f}",
            cz=f"{CLAW_HINGE[2]:.3f}",
            fcom=" ".join(f"{v:.6f}" for v in claw["com"]),
            fmass=f"{claw['mass']:.6f}",
            finertia=" ".join(f"{v:.8f}" for v in claw["fullinertia"]),
            tx=f"{TOGGLER_HINGE[0]:.3f}",
            ty=f"{TOGGLER_HINGE[1]:.3f}",
            tz=f"{TOGGLER_HINGE[2]:.3f}",
            tcom=" ".join(f"{v:.6f}" for v in toggler["com"]),
            tmass=f"{toggler['mass']:.6f}",
            tinertia=" ".join(f"{v:.8f}" for v in toggler["fullinertia"]),
        )

        return _XML_TEMPLATE.format(
            model=self.preset,
            timestep=f"{self.timestep_s}",
            assets=field_build.assets_xml(self.preset),
            props=field_build.props_xml(self.preset),
            chassis_z=f"{CHASSIS_Z:.4f}",
            chassis_hh=f"{CHASSIS_HALF_H:.4f}",
            ccom=" ".join(f"{v:.6f}" for v in chassis["com"]),
            cmass=f"{chassis['mass']:.6f}",
            cinertia=" ".join(f"{v:.8f}" for v in chassis["fullinertia"]),
            wheels="".join(wheels),
            mechanisms=mechanisms,
            pairs=self._tire_pairs_xml(),
        )

    def _tire_pairs_xml(self) -> str:
        tires = self.calib["tires"]
        traction = (float(tires["traction_longitudinal_mu"]), float(tires["traction_lateral_mu"]))
        omni = (float(tires["omni_longitudinal_mu"]), float(tires["omni_lateral_mu"]))
        rows = []
        for port in self.wheel_order:
            name = PORT_JOINT[port]
            mu = traction
            rows.append(
                f'<pair geom1="{name}_geom" geom2="mat" condim="3" '
                f'friction="{mu[0]:.3f} {mu[1]:.3f} 0.005 0.0001 0.0001"/>'
            )
        for index in range(len(IDLE_WHEEL_Y)):
            mu = omni
            rows.append(
                f'<pair geom1="wheel_idle_{index}_geom" geom2="mat" condim="3" '
                f'friction="{mu[0]:.3f} {mu[1]:.3f} 0.005 0.0001 0.0001"/>'
            )
        return "\n    ".join(rows)

    def apply_state(self, motor_mv, adi_out: int = 0) -> None:
        for port in ALL_PORTS:
            self.current_voltage[port] = float(motor_mv[port])
        self.adi_out = int(adi_out)

    def step_to(self, target_ms: int) -> None:
        target_s = target_ms / 1000.0
        while self.data.time < target_s - self.timestep_s / 2.0:
            self._apply_torques()
            mujoco.mj_step(self.model, self.data)
        self._last_currents = self._compute_currents()

    def _compute_currents(self) -> dict:
        currents = {}
        for port in ALL_PORTS:
            joint = PORT_JOINT[port]
            omega_joint = self.data.qvel[self._joint_dof[joint]]
            omega_elec = PORT_GAIN[port] * omega_joint * PORT_RATIO[port]
            voltage = self.current_voltage[port] / 1000.0
            current = (voltage - self.back_emf_constant * omega_elec) / self.motor_resistance_ohm
            currents[port] = max(-self.max_current_a, min(self.max_current_a, current))
        drive_power = sum(abs(self.current_voltage[p] / 1000.0 * currents[p]) for p in DRIVE_PORTS)
        if drive_power > self.drivetrain_watts_max:
            scale = self.drivetrain_watts_max / drive_power
            for port in DRIVE_PORTS:
                currents[port] *= scale
        total_power = sum(abs(self.current_voltage[p] / 1000.0 * currents[p]) for p in ALL_PORTS)
        if total_power > self.total_watts_max:
            scale = self.total_watts_max / total_power
            for port in ALL_PORTS:
                currents[port] *= scale
        return currents

    def _apply_torques(self) -> None:
        currents = self._compute_currents()
        self.data.qfrc_applied[:] = 0.0
        for port in ALL_PORTS:
            gain = PORT_GAIN[port]
            dof = self._joint_dof[PORT_JOINT[port]]
            tau = gain * self.torque_constant * currents[port] * PORT_RATIO[port]
            if PORT_JOINT[port] in ("lift", "toggler"):
                tau = self._clamp_to_joint_range(PORT_JOINT[port], tau)
            self.data.qfrc_applied[dof] += tau
        claw_dof = self._joint_dof["claw"]
        claw_qpos = self._joint_qpos["claw"]
        target = CLAW_CLOSED_ANGLE if self.adi_out & (1 << 7) else CLAW_OPEN_ANGLE
        angle = self.data.qpos[claw_qpos]
        omega = self.data.qvel[claw_dof]
        tau = CLAW_KP * (target - angle) - CLAW_KD * omega
        self.data.qfrc_applied[claw_dof] += max(-CLAW_TAU_MAX, min(CLAW_TAU_MAX, tau))

    def _clamp_to_joint_range(self, joint: str, tau: float) -> float:
        joint_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, joint)
        lower, upper = self.model.jnt_range[joint_id]
        angle = self.data.qpos[self._joint_qpos[joint]]
        if (angle <= lower + 1e-4 and tau < 0) or (angle >= upper - 1e-4 and tau > 0):
            return 0.0
        return tau

    def _chassis_pose(self) -> tuple:
        pos = self.data.xpos[self.model.body("chassis").id]
        rot = self.data.xmat[self.model.body("chassis").id].reshape(3, 3)
        return pos, rot

    def _optical_sample(self) -> tuple:
        pos, rot = self._chassis_pose()
        sensor = pos + rot @ np.array([0.20, 0.0, 0.05])
        forward = rot @ np.array([1.0, 0.0, 0.0])
        forward_xy = np.array([forward[0], forward[1]])
        norm = np.linalg.norm(forward_xy)
        if norm < 1e-9:
            return field_build.NEUTRAL_HUE, 0.1, 0.4, 0
        forward_xy /= norm
        best_distance = None
        for body_id in self._red_bodies:
            body_pos = self.data.xpos[body_id]
            delta = body_pos - sensor
            distance = float(np.linalg.norm(delta))
            if distance > OPTICAL_RANGE_M or distance < 1e-6:
                continue
            delta_xy = np.array([delta[0], delta[1]])
            delta_norm = np.linalg.norm(delta_xy)
            if delta_norm < 1e-6:
                continue
            if float(np.dot(delta_xy / delta_norm, forward_xy)) < OPTICAL_COS_LIMIT:
                continue
            if best_distance is None or distance < best_distance:
                best_distance = distance
        if best_distance is None:
            return field_build.NEUTRAL_HUE, 0.1, 0.4, 0
        proximity = int(255.0 * max(0.0, 1.0 - best_distance / OPTICAL_RANGE_M))
        return field_build.RED_HUE, 0.8, 0.3, proximity

    def robot_pose(self) -> dict:
        pos = self.data.xpos[self._chassis_bid]
        quat = self.data.qpos[self._chassis_quat]
        w, x, y, z = (float(v) for v in quat)
        forward_y = 2.0 * (w * z + x * y)
        forward_x = 1.0 - 2.0 * (y * y + z * z)
        yaw_ccw_deg = math.degrees(math.atan2(forward_y, forward_x))
        return {
            "x": float(pos[0]),
            "y": float(pos[1]),
            "z": float(pos[2]),
            "yaw_deg": yaw_ccw_deg,
            "heading_deg": (-yaw_ccw_deg) % 360.0,
            "chassis": [float(pos[0]), float(pos[1]), float(pos[2]), w, x, y, z],
        }

    def robot_joints(self) -> dict:
        return {
            name: float(self.data.qpos[self._joint_qpos[name]])
            for name in ROBOT_JOINT_NAMES
        }

    def apply_robot_state(self, chassis: list[float], joints: dict) -> None:
        if len(chassis) != 7:
            raise ValueError("chassis pose must have 7 values (x y z qw qx qy qz)")
        if len(joints) != len(ROBOT_JOINT_NAMES) or any(name not in joints for name in ROBOT_JOINT_NAMES):
            raise ValueError("joints must contain every robot joint")
        self.data.qpos[self._chassis_quat] = chassis[3:7]
        chassis_qposadr = self._chassis_quat.start - 3
        self.data.qpos[chassis_qposadr:chassis_qposadr + 3] = chassis[0:3]
        for name in ROBOT_JOINT_NAMES:
            self.data.qpos[self._joint_qpos[name]] = float(joints[name])
        mujoco.mj_forward(self.model, self.data)

    def sample_frame(self) -> dict:
        motor_pos = [0.0] * 22
        motor_vel = [0.0] * 22
        motor_current = [0.0] * 22
        for port in ALL_PORTS:
            gain = PORT_GAIN[port]
            joint = PORT_JOINT[port]
            angle = self.data.qpos[self._joint_qpos[joint]]
            omega_joint = self.data.qvel[self._joint_dof[joint]]
            motor_pos[port] = gain * angle * PORT_RATIO[port] * self.tick_scale
            motor_vel[port] = gain * omega_joint * PORT_RATIO[port] * 60.0 / (2.0 * math.pi)
            motor_current[port] = abs(self._last_currents[port]) * 1000.0
        quaternion = self.data.qpos[self._chassis_quat]
        w, x, y, z = quaternion
        forward_y = 2.0 * (w * z + x * y)
        forward_x = 1.0 - 2.0 * (y * y + z * z)
        physical_yaw_ccw_deg = math.degrees(math.atan2(forward_y, forward_x))
        yaw_ccw_deg = physical_yaw_ccw_deg - self.heading_offset_deg
        heading = (-yaw_ccw_deg) % 360.0
        noise = float(self.rng.normal(0.0, self.imu_noise_deg))
        chassis_dof = self.model.jnt_dofadr[self.model.body_jntadr[self._chassis_bid]]
        gyro_z = math.degrees(-self.data.qvel[chassis_dof + 5])
        hue, saturation, brightness, proximity = self._optical_sample()
        return {
            "motor_pos": tuple(motor_pos),
            "motor_vel": tuple(motor_vel),
            "motor_current": tuple(motor_current),
            "imu_rotation_deg": heading + noise,
            "imu_heading_deg": heading + noise,
            "imu_pitch_deg": 0.0,
            "imu_roll_deg": 0.0,
            "imu_yaw_deg": yaw_ccw_deg,
            "imu_accel": (0.0, 0.0, 9.81),
            "imu_gyro": (0.0, 0.0, gyro_z),
            "optical_hue": hue,
            "optical_saturation": saturation,
            "optical_brightness": brightness,
            "optical_proximity": proximity,
        }
