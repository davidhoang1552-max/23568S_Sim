"""P1 stand-in world: box robot with four driven wheels on an infinite plane.

Non-drivetrain motor ports (lift, toggler) are reported as position 0, velocity
0, current 0; their commands still flow through the IPC state so runs stay
deterministic. Field model (optical zones, game objects) arrives in P2.
"""
from __future__ import annotations

import math
from pathlib import Path

import mujoco
import numpy as np
import yaml

TICKS_PER_MOTOR_REV = 500.0

_XML_TEMPLATE = """
<mujoco model="box_bot_p1">
  <option timestep="{timestep}" integrator="implicitfast"/>
  <worldbody>
    <geom name="ground" type="plane" size="10 10 0.1" condim="3" friction="0.9 0.005 0.0001"/>
    <light pos="0 0 3" dir="0 0 -1"/>
    <body name="chassis" pos="0 0 {body_z}">
      <freejoint name="root"/>
      <geom name="body" type="box" size="0.20 0.23 0.07" mass="5.5" friction="0.4 0.005 0.0001"/>
      {wheels}
    </body>
  </worldbody>
</mujoco>
"""

_WHEEL_TEMPLATE = """
<body name="wheel{index}" pos="{x} {y} -0.07">
  <joint name="wheel{index}_joint" type="hinge" axis="0 1 0" damping="0.001"/>
  <geom name="wheel{index}_geom" type="cylinder" size="{radius} 0.03" quat="0.7071068 0.7071068 0 0" mass="0.4" friction="0.9 0.005 0.0001"/>
</body>
"""


class World:
    """Physics world producing Frame sensor fields from wheel/IMU state."""

    def __init__(self, sim_dir: Path | None = None) -> None:
        sim_dir = Path(sim_dir) if sim_dir else Path(__file__).resolve().parents[1]
        robot_cfg = yaml.safe_load((sim_dir / "config" / "robot.yaml").read_text())
        calib = yaml.safe_load((sim_dir / "config" / "calibration.yaml").read_text())
        drive = robot_cfg["robot"]["drivetrain"]
        self.timestep_s = float(calib["timestep_s"])
        self.seed = int(calib["seed"])
        self.torque_constant = float(calib["motors"]["torque_constant_nm_per_amp"])
        self.drivetrain_watts_max = float(calib["power"]["drivetrain_watts_max"])
        self.imu_noise_deg = float(calib["sensors"]["imu_heading_noise_deg"])
        self.motor_resistance_ohm = 3.0
        self.max_current_a = 2.5
        self.back_emf_constant = self.torque_constant

        left_ports = [abs(p) for p in drive["motor_ports"]["left"]]
        right_ports = [abs(p) for p in drive["motor_ports"]["right"]]
        self.wheel_gains = {port: -1.0 for port in left_ports}
        for port in right_ports:
            self.wheel_gains[port] = 1.0
        self.gear_speed_ratio = float(drive["drive_gear_teeth"]) / float(drive["wheel_gear_teeth"])
        wheel_radius = float(drive["wheel_diameter_in"]) * 0.0254 / 2.0

        self.wheel_order = [left_ports[0], right_ports[0], left_ports[1], right_ports[1]]
        wheel_x = [0.17, 0.17, -0.17, -0.17]
        wheel_y = [-0.19, 0.19, -0.19, 0.19]
        wheels = []
        for index in range(4):
            wheels.append(
                _WHEEL_TEMPLATE.format(
                    index=index,
                    x=f"{wheel_x[index]:.3f}",
                    y=f"{wheel_y[index]:.3f}",
                    radius=f"{wheel_radius:.5f}",
                )
            )
        xml = _XML_TEMPLATE.format(timestep=f"{self.timestep_s}", body_z="0.1113", wheels="".join(wheels))
        self.model = mujoco.MjModel.from_xml_string(xml)
        self.data = mujoco.MjData(self.model)
        self.joint_ids = [
            mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, f"wheel{index}_joint") for index in range(4)
        ]
        self.tick_rad = TICKS_PER_MOTOR_REV / (2.0 * math.pi) / self.gear_speed_ratio
        self.current_voltage = {port: 0.0 for port in self.wheel_order}
        self._last_currents = [0.0] * 4
        self.rng = np.random.default_rng(self.seed)

    def apply_state(self, motor_mv) -> None:
        for port in self.wheel_order:
            self.current_voltage[port] = float(motor_mv[port])

    def step_to(self, target_ms: int) -> None:
        target_s = target_ms / 1000.0
        while self.data.time < target_s - self.timestep_s / 2.0:
            self._apply_wheel_torques()
            mujoco.mj_step(self.model, self.data)
        self._last_currents = self._compute_currents()

    def _compute_currents(self) -> list:
        currents = []
        for index, port in enumerate(self.wheel_order):
            gain = self.wheel_gains[port]
            omega_wheel = self.data.qvel[self.model.jnt_dofadr[self.joint_ids[index]]]
            omega_elec = gain * omega_wheel / self.gear_speed_ratio
            voltage = self.current_voltage[port] / 1000.0
            current = (voltage - self.back_emf_constant * omega_elec) / self.motor_resistance_ohm
            currents.append(max(-self.max_current_a, min(self.max_current_a, current)))
        power = sum(
            abs(self.current_voltage[port] / 1000.0 * currents[index]) for index, port in enumerate(self.wheel_order)
        )
        if power > self.drivetrain_watts_max:
            scale = self.drivetrain_watts_max / power
            currents = [c * scale for c in currents]
        return currents

    def _apply_wheel_torques(self) -> None:
        currents = self._compute_currents()
        for index, port in enumerate(self.wheel_order):
            gain = self.wheel_gains[port]
            torque = gain * self.torque_constant * currents[index] / self.gear_speed_ratio
            self.data.qfrc_applied[self.model.jnt_dofadr[self.joint_ids[index]]] = torque

    def sample_frame(self) -> dict:
        motor_pos = [0.0] * 22
        motor_vel = [0.0] * 22
        motor_current = [0.0] * 22
        for index, port in enumerate(self.wheel_order):
            gain = self.wheel_gains[port]
            joint = self.joint_ids[index]
            angle = self.data.qpos[self.model.jnt_qposadr[joint]]
            omega_wheel = self.data.qvel[self.model.jnt_dofadr[joint]]
            motor_pos[port] = gain * angle * self.tick_rad
            motor_vel[port] = gain * omega_wheel / self.gear_speed_ratio * 60.0 / (2.0 * math.pi)
            motor_current[port] = abs(self._last_currents[index]) * 1000.0
        quaternion = self.data.qpos[3:7]
        w, x, y, z = quaternion
        forward_y = 2.0 * (w * z + x * y)
        forward_x = 1.0 - 2.0 * (y * y + z * z)
        yaw_ccw_deg = math.degrees(math.atan2(forward_y, forward_x))
        heading = (-yaw_ccw_deg) % 360.0
        noise = float(self.rng.normal(0.0, self.imu_noise_deg))
        free_dof = self.model.jnt_dofadr[self.model.body_jntadr[1]]
        gyro_z = math.degrees(-self.data.qvel[free_dof + 5])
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
            "optical_hue": 120.0,
            "optical_saturation": 0.1,
            "optical_brightness": 0.4,
            "optical_proximity": 0,
        }
