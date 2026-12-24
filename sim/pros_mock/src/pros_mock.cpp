#include "api.h"

#include "sim_runtime.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>

namespace {
struct PortState {
	std::int32_t logical_mv = 0;
	bool reversed = false;
	double enc_offset = 0.0;
	std::int32_t brake = 0;
};

std::array<PortState, 22> g_ports{};
sim::ipc::Frame g_frame{};
std::uint32_t g_digital = 0;
std::uint32_t g_digital_prev = 0;
bool g_digital_seeded = false;
std::array<std::int32_t, 4> g_analog{};
std::uint32_t g_adi_out = 0;
std::uint64_t g_imu_cal_start = 0;
bool g_imu_calibrating = false;
double g_rot_offset = 0.0;
double g_heading_offset = 0.0;

std::size_t port_index(std::int8_t port) {
	const auto magnitude = static_cast<std::uint8_t>(port < 0 ? -port : port);
	return magnitude < g_ports.size() ? static_cast<std::size_t>(magnitude) : 0;
}

PortState& ps(std::int8_t port) {
	return g_ports[port_index(port)];
}

double wrap360(double deg) {
	double value = std::fmod(deg, 360.0);
	if (value < 0.0) {
		value += 360.0;
	}
	return value;
}

double logical_ticks(const PortState& state, std::size_t index) {
	const double raw = g_frame.motor_pos[index];
	return state.reversed ? -raw : raw;
}

double logical_rpm(const PortState& state, std::size_t index) {
	const double raw = g_frame.motor_vel[index];
	return state.reversed ? -raw : raw;
}

unsigned adi_bit_index(std::uint8_t port) {
	if (port >= 1 && port <= 8) {
		return static_cast<unsigned>(port - 1);
	}
	if (port >= 'A' && port <= 'H') {
		return static_cast<unsigned>(port - 'A');
	}
	if (port >= 'a' && port <= 'h') {
		return static_cast<unsigned>(port - 'a');
	}
	return 8;
}

void adi_set(unsigned bit, bool on) {
	if (bit >= 8) {
		return;
	}
	if (on) {
		g_adi_out |= (1u << bit);
	} else {
		g_adi_out &= ~(1u << bit);
	}
}
}

namespace sim::runtime {
void apply_frame(const sim::ipc::Frame& frame) {
	if (g_digital_seeded) {
		g_digital_prev = g_digital;
	} else {
		g_digital_prev = frame.digital_mask;
		g_digital_seeded = true;
	}
	g_frame = frame;
	g_digital = frame.digital_mask;
	for (std::size_t i = 0; i < g_analog.size(); ++i) {
		g_analog[i] = frame.analog[i];
	}
}

void fill_state(sim::ipc::State& state) {
	state.magic = sim::ipc::kMagic;
	state.version = sim::ipc::kVersion;
	state.kind = sim::ipc::kKindState;
	const std::uint64_t now = time_ms();
	state.time_ms = static_cast<std::uint32_t>(std::min<std::uint64_t>(now, 0xFFFFFFFFull));
	const std::uint64_t wake = sim::sched::next_wake_ms();
	state.next_wake_ms = static_cast<std::uint32_t>(std::min<std::uint64_t>(wake, 0xFFFFFFFFull));
	state.motor_mv[0] = 0;
	for (std::size_t index = 1; index < g_ports.size(); ++index) {
		const PortState& port = g_ports[index];
		state.motor_mv[index] = port.reversed ? -port.logical_mv : port.logical_mv;
	}
	state.adi_out = g_adi_out;
}

std::uint64_t time_ms() {
	return sim::sched::now_ms();
}
}

namespace pros {
namespace c {
extern "C" {
std::uint32_t millis(void) {
	return static_cast<std::uint32_t>(sim::runtime::time_ms());
}

std::uint64_t micros(void) {
	return sim::runtime::time_ms() * 1000ull;
}

void delay(const std::uint32_t milliseconds) {
	sim::sched::delay(milliseconds);
}

void task_delay(const std::uint32_t milliseconds) {
	sim::sched::delay(milliseconds);
}

void task_delay_until(std::uint32_t* const prev_time, const std::uint32_t delta) {
	sim::sched::delay_until(prev_time, delta);
}
}
}

namespace usd {
std::int32_t is_installed(void) {
	return 0;
}
}

namespace competition {
std::uint8_t is_connected(void) {
	return (g_frame.flags & sim::ipc::kFrameConnected) ? 1 : 0;
}

std::uint8_t is_disabled(void) {
	return (g_frame.flags & sim::ipc::kFrameDisabled) ? 1 : 0;
}

std::uint8_t is_autonomous(void) {
	return (g_frame.flags & sim::ipc::kFrameAutonomous) ? 1 : 0;
}
}

namespace lcd {
bool clear(void) {
	return true;
}

bool clear_line(std::int16_t) {
	return true;
}

bool initialize(void) {
	return true;
}

bool is_initialized(void) {
	return true;
}

bool set_text(std::int16_t, std::string) {
	return true;
}

bool shutdown(void) {
	return true;
}

void register_btn0_cb(void (*)(void)) {}

void register_btn2_cb(void (*)(void)) {}
}

namespace screen {
std::uint32_t draw_rect(std::int16_t, std::int16_t, std::int16_t, std::int16_t) {
	return 0;
}

std::uint32_t fill_rect(std::int16_t, std::int16_t, std::int16_t, std::int16_t) {
	return 0;
}

std::uint32_t set_pen(std::uint32_t color) {
	return color;
}
}

namespace adi {
Port::Port(std::uint8_t adi_port, adi_port_config_e_t) : _smart_port(0), _adi_port(adi_port) {}

Port::Port(ext_adi_port_pair_t port_pair, adi_port_config_e_t) : _smart_port(port_pair.first), _adi_port(port_pair.second) {}

DigitalOut::DigitalOut(std::uint8_t adi_port, bool init_state) : Port(adi_port, E_ADI_DIGITAL_OUT) {
	adi_set(adi_bit_index(adi_port), init_state);
}

DigitalOut::DigitalOut(ext_adi_port_pair_t port_pair, bool init_state) : Port(port_pair, E_ADI_DIGITAL_OUT) {
	adi_set(adi_bit_index(port_pair.second), init_state);
}

ext_adi_port_tuple_t Port::get_port(void) const {
	return std::make_tuple(_smart_port, _adi_port, static_cast<std::uint8_t>(0));
}

ext_adi_port_tuple_t Encoder::get_port(void) const {
	return std::make_tuple(_port_pair.first, _port_pair.second, static_cast<std::uint8_t>(0));
}

std::int32_t Port::set_value(std::int32_t value) const {
	adi_set(adi_bit_index(_adi_port), value != 0);
	return 1;
}

std::int32_t DigitalIn::get_new_press(void) const {
	return 0;
}

Encoder::Encoder(std::uint8_t adi_port_top, std::uint8_t adi_port_bottom, bool reversed) : Port(adi_port_top, E_ADI_LEGACY_ENCODER), _port_pair(0, adi_port_top) {
	(void)adi_port_bottom;
	(void)reversed;
}

Encoder::Encoder(ext_adi_port_tuple_t port_tuple, bool reversed) : Port(std::make_pair(std::get<0>(port_tuple), std::get<1>(port_tuple)), E_ADI_LEGACY_ENCODER), _port_pair(std::get<0>(port_tuple), std::get<1>(port_tuple)) {
	(void)reversed;
}

std::int32_t Encoder::get_value(void) const {
	return 0;
}

std::int32_t Encoder::reset(void) const {
	return 1;
}
}

namespace rtos {
Mutex::Mutex() : mutex(std::make_shared<int>(0)) {}

bool Mutex::give(void) {
	return true;
}

bool Mutex::take(void) {
	return true;
}

Task::Task(task_fn_t function, void* parameters, std::uint32_t priority, std::uint16_t stack_depth, const char* name)
    : task(sim::sched::create_task(function, parameters, priority, stack_depth, name)) {}

void Task::suspend(void) {
	sim::sched::suspend_task(task);
}

void Task::resume(void) {
	sim::sched::resume_task(task);
}
}

inline namespace v5 {
Device::Device(const std::uint8_t port) : _port(port), _deviceType(DeviceType::none) {}

bool Device::is_installed(void) {
	return true;
}

Controller::Controller(controller_id_e_t id) : _id(id) {}

std::int32_t Controller::clear_line(std::uint8_t) {
	return 1;
}

std::int32_t Controller::get_analog(controller_analog_e_t channel) {
	const unsigned index = static_cast<unsigned>(channel);
	return index < g_analog.size() ? g_analog[index] : 0;
}

std::int32_t Controller::get_digital(controller_digital_e_t button) {
	return (g_digital >> static_cast<unsigned>(button)) & 1;
}

std::int32_t Controller::get_digital_new_press(controller_digital_e_t button) {
	const unsigned bit = static_cast<unsigned>(button);
	const bool current = ((g_digital >> bit) & 1) != 0;
	const bool previous = ((g_digital_prev >> bit) & 1) != 0;
	return current && !previous ? 1 : 0;
}

std::int32_t Controller::rumble(const char*) {
	return 1;
}

std::int32_t Controller::set_text(std::uint8_t, std::uint8_t, const char*) {
	return 1;
}

std::int32_t Controller::set_text(std::uint8_t, std::uint8_t, const std::string&) {
	return 1;
}

std::int32_t Imu::reset(bool) const {
	g_imu_cal_start = sim::runtime::time_ms();
	g_imu_calibrating = true;
	return 1;
}

std::int32_t Imu::set_data_rate(std::uint32_t) const {
	return 1;
}

double Imu::get_rotation() const {
	return wrap360(g_frame.imu_rotation_deg + g_rot_offset);
}

double Imu::get_heading() const {
	return wrap360(g_frame.imu_heading_deg + g_heading_offset);
}

pros::quaternion_s_t Imu::get_quaternion() const {
	pros::quaternion_s_t value{};
	value.w = 1.0;
	return value;
}

pros::euler_s_t Imu::get_euler() const {
	pros::euler_s_t value{};
	value.pitch = g_frame.imu_pitch_deg;
	value.roll = g_frame.imu_roll_deg;
	value.yaw = g_frame.imu_yaw_deg;
	return value;
}

double Imu::get_pitch() const {
	return g_frame.imu_pitch_deg;
}

double Imu::get_roll() const {
	return g_frame.imu_roll_deg;
}

double Imu::get_yaw() const {
	return g_frame.imu_yaw_deg;
}

pros::imu_gyro_s_t Imu::get_gyro_rate() const {
	pros::imu_gyro_s_t value{};
	value.x = g_frame.imu_gyro[0];
	value.y = g_frame.imu_gyro[1];
	value.z = g_frame.imu_gyro[2];
	return value;
}

pros::imu_accel_s_t Imu::get_accel() const {
	pros::imu_accel_s_t value{};
	value.x = g_frame.imu_accel[0];
	value.y = g_frame.imu_accel[1];
	value.z = g_frame.imu_accel[2];
	return value;
}

std::int32_t Imu::tare_rotation() const {
	return set_rotation(0.0);
}

std::int32_t Imu::tare_heading() const {
	return set_heading(0.0);
}

std::int32_t Imu::tare_pitch() const {
	return 1;
}

std::int32_t Imu::tare_yaw() const {
	return 1;
}

std::int32_t Imu::tare_roll() const {
	return 1;
}

std::int32_t Imu::tare() const {
	return 1;
}

std::int32_t Imu::tare_euler() const {
	return 1;
}

std::int32_t Imu::set_heading(double value) const {
	g_heading_offset = value - g_frame.imu_heading_deg;
	return 1;
}

std::int32_t Imu::set_rotation(double value) const {
	g_rot_offset = value - g_frame.imu_rotation_deg;
	return 1;
}

std::int32_t Imu::set_yaw(double) const {
	return 1;
}

std::int32_t Imu::set_pitch(double) const {
	return 1;
}

std::int32_t Imu::set_roll(double) const {
	return 1;
}

std::int32_t Imu::set_euler(pros::euler_s_t) const {
	return 1;
}

ImuStatus Imu::get_status() const {
	return ImuStatus::ready;
}

bool Imu::is_calibrating() const {
	return g_imu_calibrating && (sim::runtime::time_ms() - g_imu_cal_start) < 1200;
}

imu_orientation_e_t Imu::get_physical_orientation() const {
	return E_IMU_Z_UP;
}

Optical::Optical(std::uint8_t port) : Device(port, DeviceType::optical) {}

double Optical::get_hue() {
	return g_frame.optical_hue;
}

double Optical::get_saturation() {
	return g_frame.optical_saturation;
}

double Optical::get_brightness() {
	return g_frame.optical_brightness;
}

std::int32_t Optical::get_proximity() {
	return g_frame.optical_proximity;
}

std::int32_t Optical::set_led_pwm(std::uint8_t) {
	return 1;
}

std::int32_t Optical::get_led_pwm() {
	return 0;
}

pros::c::optical_rgb_s_t Optical::get_rgb() {
	return pros::c::optical_rgb_s_t{};
}

pros::c::optical_raw_s_t Optical::get_raw() {
	return pros::c::optical_raw_s_t{};
}

pros::c::optical_direction_e_t Optical::get_gesture() {
	return pros::c::optical_direction_e_t{};
}

pros::c::optical_gesture_s_t Optical::get_gesture_raw() {
	return pros::c::optical_gesture_s_t{};
}

std::int32_t Optical::enable_gesture() {
	return 1;
}

std::int32_t Optical::disable_gesture() {
	return 1;
}

Rotation::Rotation(std::int8_t port) : Device(static_cast<std::uint8_t>(port), DeviceType::rotation) {}

std::int32_t Rotation::reset() {
	return 1;
}

std::int32_t Rotation::set_data_rate(std::uint32_t) const {
	return 1;
}

std::int32_t Rotation::set_position(std::uint32_t) const {
	return 1;
}

std::int32_t Rotation::reset_position(void) const {
	return 1;
}

std::int32_t Rotation::get_position(void) const {
	return 0;
}

std::int32_t Rotation::get_velocity(void) const {
	return 0;
}

std::int32_t Rotation::get_angle(void) const {
	return 0;
}

std::int32_t Rotation::set_reversed(bool) const {
	return 1;
}

std::int32_t Rotation::reverse(void) const {
	return 1;
}

std::int32_t Rotation::get_reversed(void) const {
	return 0;
}

Motor::Motor(std::int8_t port, MotorGears gearset, MotorUnits encoder_units) : Device(static_cast<std::uint8_t>(port < 0 ? -port : port), DeviceType::motor), _port(port) {
	PortState& state = ps(_port);
	state.brake = static_cast<std::int32_t>(MotorBrake::coast);
	state.reversed = _port < 0;
	(void)gearset;
	(void)encoder_units;
}

std::int32_t Motor::move(std::int32_t voltage) const {
	const double millivolts = static_cast<double>(voltage) * (12000.0 / 127.0);
	ps(_port).logical_mv = static_cast<std::int32_t>(std::clamp(millivolts, -12000.0, 12000.0));
	return 1;
}

std::int32_t Motor::move_absolute(double, std::int32_t) const {
	return 1;
}

std::int32_t Motor::move_relative(double, std::int32_t) const {
	return 1;
}

std::int32_t Motor::move_velocity(std::int32_t velocity) const {
	ps(_port).logical_mv = std::clamp(velocity, -12000, 12000);
	return 1;
}

std::int32_t Motor::move_voltage(std::int32_t voltage) const {
	ps(_port).logical_mv = std::clamp(voltage, -12000, 12000);
	return 1;
}

std::int32_t Motor::brake(void) const {
	ps(_port).logical_mv = 0;
	return 1;
}

std::int32_t Motor::modify_profiled_velocity(std::int32_t velocity) const {
	return velocity;
}

double Motor::get_target_position(std::uint8_t) const {
	return 0.0;
}

std::vector<double> Motor::get_target_position_all(void) const {
	return std::vector<double>(1, 0.0);
}

std::int32_t Motor::get_target_velocity(std::uint8_t) const {
	return 0;
}

std::vector<std::int32_t> Motor::get_target_velocity_all(void) const {
	return std::vector<std::int32_t>(1, 0);
}

double Motor::get_actual_velocity(std::uint8_t) const {
	return logical_rpm(ps(_port), port_index(_port));
}

std::vector<double> Motor::get_actual_velocity_all(void) const {
	return std::vector<double>(1, get_actual_velocity(0));
}

std::int32_t Motor::get_current_draw(std::uint8_t) const {
	return static_cast<std::int32_t>(g_frame.motor_current[port_index(_port)]);
}

std::vector<std::int32_t> Motor::get_current_draw_all(void) const {
	return std::vector<std::int32_t>(1, get_current_draw(0));
}

std::int32_t Motor::get_direction(std::uint8_t) const {
	return logical_rpm(ps(_port), port_index(_port)) > 0.0 ? 1 : (logical_rpm(ps(_port), port_index(_port)) < 0.0 ? -1 : 0);
}

std::vector<std::int32_t> Motor::get_direction_all(void) const {
	return std::vector<std::int32_t>(1, get_direction(0));
}

double Motor::get_efficiency(std::uint8_t) const {
	return 0.0;
}

std::vector<double> Motor::get_efficiency_all(void) const {
	return std::vector<double>(1, 0.0);
}

std::uint32_t Motor::get_faults(std::uint8_t) const {
	return 0;
}

std::vector<std::uint32_t> Motor::get_faults_all(void) const {
	return std::vector<std::uint32_t>(1, 0);
}

std::uint32_t Motor::get_flags(std::uint8_t) const {
	return 0;
}

std::vector<std::uint32_t> Motor::get_flags_all(void) const {
	return std::vector<std::uint32_t>(1, 0);
}

double Motor::get_position(std::uint8_t) const {
	const std::size_t index = port_index(_port);
	return logical_ticks(ps(_port), index) - ps(_port).enc_offset;
}

std::vector<double> Motor::get_position_all(void) const {
	return std::vector<double>(1, get_position(0));
}

double Motor::get_power(std::uint8_t) const {
	return 0.0;
}

std::vector<double> Motor::get_power_all(void) const {
	return std::vector<double>(1, 0.0);
}

std::int32_t Motor::get_raw_position(std::uint32_t* const timestamp, std::uint8_t) const {
	if (timestamp != nullptr) {
		*timestamp = static_cast<std::uint32_t>(sim::runtime::time_ms());
	}
	return static_cast<std::int32_t>(get_position(0));
}

std::vector<std::int32_t> Motor::get_raw_position_all(std::uint32_t* const) const {
	return std::vector<std::int32_t>(1, 0);
}

double Motor::get_temperature(std::uint8_t) const {
	return 25.0;
}

std::vector<double> Motor::get_temperature_all(void) const {
	return std::vector<double>(1, 25.0);
}

double Motor::get_torque(std::uint8_t) const {
	return 0.0;
}

std::vector<double> Motor::get_torque_all(void) const {
	return std::vector<double>(1, 0.0);
}

std::int32_t Motor::get_voltage(std::uint8_t) const {
	return ps(_port).logical_mv;
}

std::vector<std::int32_t> Motor::get_voltage_all(void) const {
	return std::vector<std::int32_t>(1, get_voltage(0));
}

std::int32_t Motor::is_over_current(std::uint8_t) const {
	return 0;
}

std::vector<std::int32_t> Motor::is_over_current_all(void) const {
	return std::vector<std::int32_t>(1, 0);
}

std::int32_t Motor::is_over_temp(std::uint8_t) const {
	return 0;
}

std::vector<std::int32_t> Motor::is_over_temp_all(void) const {
	return std::vector<std::int32_t>(1, 0);
}

MotorBrake Motor::get_brake_mode(std::uint8_t) const {
	return static_cast<MotorBrake>(ps(_port).brake);
}

std::vector<MotorBrake> Motor::get_brake_mode_all(void) const {
	return std::vector<MotorBrake>(1, get_brake_mode(0));
}

std::int32_t Motor::get_current_limit(std::uint8_t) const {
	return 2500;
}

std::vector<std::int32_t> Motor::get_current_limit_all(void) const {
	return std::vector<std::int32_t>(1, 2500);
}

MotorUnits Motor::get_encoder_units(std::uint8_t) const {
	return MotorUnits::degrees;
}

std::vector<MotorUnits> Motor::get_encoder_units_all(void) const {
	return std::vector<MotorUnits>(1, MotorUnits::degrees);
}

MotorGears Motor::get_gearing(std::uint8_t) const {
	return MotorGears::green;
}

std::vector<MotorGears> Motor::get_gearing_all(void) const {
	return std::vector<MotorGears>(1, MotorGears::green);
}

std::int32_t Motor::get_voltage_limit(std::uint8_t) const {
	return 12000;
}

std::vector<std::int32_t> Motor::get_voltage_limit_all(void) const {
	return std::vector<std::int32_t>(1, 12000);
}

std::int32_t Motor::is_reversed(std::uint8_t) const {
	return ps(_port).reversed ? 1 : 0;
}

std::vector<std::int32_t> Motor::is_reversed_all(void) const {
	return std::vector<std::int32_t>(1, is_reversed(0));
}

std::int32_t Motor::set_brake_mode(MotorBrake mode, std::uint8_t) const {
	ps(_port).brake = static_cast<std::int32_t>(mode);
	return 1;
}

std::int32_t Motor::set_brake_mode(pros::motor_brake_mode_e_t mode, std::uint8_t) const {
	ps(_port).brake = static_cast<std::int32_t>(mode);
	return 1;
}

std::int32_t Motor::set_current_limit(std::int32_t, std::uint8_t) const {
	return 1;
}

std::int32_t Motor::set_encoder_units(MotorUnits, std::uint8_t) const {
	return 1;
}

std::int32_t Motor::set_encoder_units(pros::motor_encoder_units_e_t, std::uint8_t) const {
	return 1;
}

std::int32_t Motor::set_gearing(MotorGears, std::uint8_t) const {
	return 1;
}

std::int32_t Motor::set_gearing(pros::motor_gearset_e_t, std::uint8_t) const {
	return 1;
}

std::int32_t Motor::set_reversed(bool reverse, std::uint8_t) {
	ps(_port).reversed = reverse;
	return 1;
}

std::int32_t Motor::set_voltage_limit(std::int32_t, std::uint8_t) const {
	return 1;
}

std::int32_t Motor::set_zero_position(double position, std::uint8_t) const {
	const std::size_t index = port_index(_port);
	ps(_port).enc_offset = logical_ticks(ps(_port), index) - position;
	return 1;
}

std::int32_t Motor::tare_position(std::uint8_t) const {
	const std::size_t index = port_index(_port);
	ps(_port).enc_offset = logical_ticks(ps(_port), index);
	return 1;
}

std::int8_t Motor::size(void) const {
	return 1;
}

std::int8_t Motor::get_port(std::uint8_t) const {
	return _port;
}

std::vector<std::int8_t> Motor::get_port_all(void) const {
	return std::vector<std::int8_t>(1, _port);
}

std::int32_t Motor::set_brake_mode_all(MotorBrake mode) const {
	return set_brake_mode(mode, 0);
}

std::int32_t Motor::set_brake_mode_all(pros::motor_brake_mode_e_t mode) const {
	return set_brake_mode(mode, 0);
}

std::int32_t Motor::set_current_limit_all(std::int32_t limit) const {
	return set_current_limit(limit, 0);
}

std::int32_t Motor::set_encoder_units_all(MotorUnits units) const {
	return set_encoder_units(units, 0);
}

std::int32_t Motor::set_encoder_units_all(pros::motor_encoder_units_e_t units) const {
	return set_encoder_units(units, 0);
}

std::int32_t Motor::set_gearing_all(MotorGears gearset) const {
	return set_gearing(gearset, 0);
}

std::int32_t Motor::set_gearing_all(pros::motor_gearset_e_t gearset) const {
	return set_gearing(gearset, 0);
}

std::int32_t Motor::set_reversed_all(bool reverse) {
	return set_reversed(reverse, 0);
}

std::int32_t Motor::set_voltage_limit_all(std::int32_t limit) const {
	return set_voltage_limit(limit, 0);
}

std::int32_t Motor::set_zero_position_all(double position) const {
	return set_zero_position(position, 0);
}

std::int32_t Motor::tare_position_all(void) const {
	return tare_position(0);
}

MotorGroup::MotorGroup(std::initializer_list<std::int8_t> ports, MotorGears, MotorUnits) : _ports(ports) {}

std::int32_t MotorGroup::move(std::int32_t voltage) const {
	const double millivolts = static_cast<double>(voltage) * (12000.0 / 127.0);
	const std::int32_t logical = static_cast<std::int32_t>(std::clamp(millivolts, -12000.0, 12000.0));
	for (const auto port : _ports) {
		ps(port).logical_mv = logical;
		ps(port).reversed = port < 0;
	}
	return 1;
}

std::int32_t MotorGroup::move_absolute(double, std::int32_t) const {
	return 1;
}

std::int32_t MotorGroup::move_relative(double, std::int32_t) const {
	return 1;
}

std::int32_t MotorGroup::move_velocity(std::int32_t velocity) const {
	return move(velocity);
}

std::int32_t MotorGroup::move_voltage(std::int32_t voltage) const {
	const std::int32_t logical = std::clamp(voltage, -12000, 12000);
	for (const auto port : _ports) {
		ps(port).logical_mv = logical;
		ps(port).reversed = port < 0;
	}
	return 1;
}

std::int32_t MotorGroup::brake(void) const {
	return move(0);
}

std::int32_t MotorGroup::modify_profiled_velocity(std::int32_t velocity) const {
	return velocity;
}

std::int32_t MotorGroup::set_brake_mode(pros::motor_brake_mode_e_t mode, std::uint8_t) const {
	for (const auto port : _ports) {
		ps(port).brake = static_cast<std::int32_t>(mode);
	}
	return 1;
}

std::int32_t MotorGroup::set_brake_mode(MotorBrake mode, std::uint8_t) const {
	for (const auto port : _ports) {
		ps(port).brake = static_cast<std::int32_t>(mode);
	}
	return 1;
}

std::int32_t MotorGroup::set_brake_mode_all(pros::motor_brake_mode_e_t mode) const {
	return set_brake_mode(mode, 0);
}

std::int32_t MotorGroup::set_brake_mode_all(MotorBrake mode) const {
	return set_brake_mode(mode, 0);
}

std::int32_t MotorGroup::tare_position(std::uint8_t) const {
	for (const auto port : _ports) {
		const std::size_t index = port_index(port);
		ps(port).enc_offset = logical_ticks(ps(port), index);
	}
	return 1;
}

std::int32_t MotorGroup::tare_position_all(void) const {
	return tare_position(0);
}

double MotorGroup::get_position(std::uint8_t) const {
	double total = 0.0;
	for (const auto port : _ports) {
		const std::size_t index = port_index(port);
		total += logical_ticks(ps(port), index) - ps(port).enc_offset;
	}
	return _ports.empty() ? 0.0 : total / static_cast<double>(_ports.size());
}

std::int8_t MotorGroup::size(void) const {
	return static_cast<std::int8_t>(_ports.size());
}

std::int8_t MotorGroup::get_port(std::uint8_t index) const {
	return index < _ports.size() ? _ports[index] : 0;
}

std::vector<std::int8_t> MotorGroup::get_port_all(void) const {
	return _ports;
}

double MotorGroup::get_target_position(std::uint8_t) const { return 0.0; }
double MotorGroup::get_actual_velocity(std::uint8_t) const {
	double total = 0.0;
	for (const auto port : _ports) {
		total += logical_rpm(ps(port), port_index(port));
	}
	return _ports.empty() ? 0.0 : total / static_cast<double>(_ports.size());
}
double MotorGroup::get_efficiency(std::uint8_t) const { return 0.0; }
double MotorGroup::get_power(std::uint8_t) const { return 0.0; }
double MotorGroup::get_temperature(std::uint8_t) const { return 25.0; }
double MotorGroup::get_torque(std::uint8_t) const { return 0.0; }
std::int32_t MotorGroup::get_target_velocity(std::uint8_t) const { return 0; }
std::int32_t MotorGroup::get_current_draw(std::uint8_t) const {
	double total = 0.0;
	for (const auto port : _ports) {
		total += g_frame.motor_current[port_index(port)];
	}
	return static_cast<std::int32_t>(_ports.empty() ? 0.0 : total / static_cast<double>(_ports.size()));
}
std::int32_t MotorGroup::get_direction(std::uint8_t) const { return 0; }
std::uint32_t MotorGroup::get_faults(std::uint8_t) const { return 0; }
std::uint32_t MotorGroup::get_flags(std::uint8_t) const { return 0; }
std::int32_t MotorGroup::get_raw_position(std::uint32_t* const, std::uint8_t) const { return 0; }
std::int32_t MotorGroup::get_voltage(std::uint8_t) const { return _ports.empty() ? 0 : ps(_ports[0]).logical_mv; }
std::int32_t MotorGroup::is_over_current(std::uint8_t) const { return 0; }
std::int32_t MotorGroup::is_over_temp(std::uint8_t) const { return 0; }
std::int32_t MotorGroup::get_current_limit(std::uint8_t) const { return 2500; }
std::int32_t MotorGroup::get_voltage_limit(std::uint8_t) const { return 12000; }
std::int32_t MotorGroup::is_reversed(std::uint8_t index) const { return get_port(index) < 0 ? 1 : 0; }

MotorBrake MotorGroup::get_brake_mode(std::uint8_t) const { return MotorBrake::coast; }
MotorUnits MotorGroup::get_encoder_units(std::uint8_t) const { return MotorUnits::degrees; }
MotorGears MotorGroup::get_gearing(std::uint8_t) const { return MotorGears::green; }

std::vector<double> MotorGroup::get_target_position_all(void) const { return std::vector<double>(_ports.size(), 0.0); }
std::vector<double> MotorGroup::get_actual_velocity_all(void) const { return std::vector<double>(_ports.size(), 0.0); }
std::vector<double> MotorGroup::get_efficiency_all(void) const { return std::vector<double>(_ports.size(), 0.0); }
std::vector<double> MotorGroup::get_position_all(void) const { return std::vector<double>(_ports.size(), get_position(0)); }
std::vector<double> MotorGroup::get_power_all(void) const { return std::vector<double>(_ports.size(), 0.0); }
std::vector<double> MotorGroup::get_temperature_all(void) const { return std::vector<double>(_ports.size(), 25.0); }
std::vector<double> MotorGroup::get_torque_all(void) const { return std::vector<double>(_ports.size(), 0.0); }
std::vector<std::int32_t> MotorGroup::get_target_velocity_all(void) const { return std::vector<std::int32_t>(_ports.size(), 0); }
std::vector<std::int32_t> MotorGroup::get_current_draw_all(void) const { return std::vector<std::int32_t>(_ports.size(), 0); }
std::vector<std::int32_t> MotorGroup::get_direction_all(void) const { return std::vector<std::int32_t>(_ports.size(), 0); }
std::vector<std::uint32_t> MotorGroup::get_faults_all(void) const { return std::vector<std::uint32_t>(_ports.size(), 0); }
std::vector<std::uint32_t> MotorGroup::get_flags_all(void) const { return std::vector<std::uint32_t>(_ports.size(), 0); }
std::vector<std::int32_t> MotorGroup::get_raw_position_all(std::uint32_t* const) const { return std::vector<std::int32_t>(_ports.size(), 0); }
std::vector<std::int32_t> MotorGroup::get_voltage_all(void) const { return std::vector<std::int32_t>(_ports.size(), 0); }
std::vector<std::int32_t> MotorGroup::is_over_current_all(void) const { return std::vector<std::int32_t>(_ports.size(), 0); }
std::vector<std::int32_t> MotorGroup::is_over_temp_all(void) const { return std::vector<std::int32_t>(_ports.size(), 0); }
std::vector<std::int32_t> MotorGroup::get_current_limit_all(void) const { return std::vector<std::int32_t>(_ports.size(), 2500); }
std::vector<std::int32_t> MotorGroup::get_voltage_limit_all(void) const { return std::vector<std::int32_t>(_ports.size(), 12000); }
std::vector<std::int32_t> MotorGroup::is_reversed_all(void) const { return std::vector<std::int32_t>(_ports.size(), 0); }
std::vector<MotorBrake> MotorGroup::get_brake_mode_all(void) const { return std::vector<MotorBrake>(_ports.size(), MotorBrake::coast); }
std::vector<MotorUnits> MotorGroup::get_encoder_units_all(void) const { return std::vector<MotorUnits>(_ports.size(), MotorUnits::degrees); }
std::vector<MotorGears> MotorGroup::get_gearing_all(void) const { return std::vector<MotorGears>(_ports.size(), MotorGears::green); }

std::int32_t MotorGroup::set_current_limit(std::int32_t, std::uint8_t) const { return 1; }
std::int32_t MotorGroup::set_current_limit_all(std::int32_t limit) const { return set_current_limit(limit, 0); }
std::int32_t MotorGroup::set_encoder_units(MotorUnits, std::uint8_t) const { return 1; }
std::int32_t MotorGroup::set_encoder_units(pros::motor_encoder_units_e_t, std::uint8_t) const { return 1; }
std::int32_t MotorGroup::set_encoder_units_all(MotorUnits units) const { return set_encoder_units(units, 0); }
std::int32_t MotorGroup::set_encoder_units_all(pros::motor_encoder_units_e_t units) const { return set_encoder_units(units, 0); }
std::int32_t MotorGroup::set_gearing(MotorGears, std::uint8_t) const { return 1; }
std::int32_t MotorGroup::set_gearing(pros::motor_gearset_e_t, std::uint8_t) const { return 1; }
std::int32_t MotorGroup::set_gearing_all(MotorGears gearset) const { return set_gearing(gearset, 0); }
std::int32_t MotorGroup::set_gearing_all(pros::motor_gearset_e_t gearset) const { return set_gearing(gearset, 0); }
std::int32_t MotorGroup::set_reversed(bool, std::uint8_t) { return 1; }
std::int32_t MotorGroup::set_reversed_all(bool reverse) { return set_reversed(reverse, 0); }
std::int32_t MotorGroup::set_voltage_limit(std::int32_t, std::uint8_t) const { return 1; }
std::int32_t MotorGroup::set_voltage_limit_all(std::int32_t limit) const { return set_voltage_limit(limit, 0); }
std::int32_t MotorGroup::set_zero_position(double, std::uint8_t) const { return 1; }
std::int32_t MotorGroup::set_zero_position_all(double position) const { return set_zero_position(position, 0); }
}
}
