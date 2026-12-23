#include "api.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>

namespace {
std::uint32_t g_millis = 0;
std::array<std::int32_t, 22> g_voltage{};
std::array<std::int32_t, 22> g_brake{};
std::array<double, 22> g_position{};

std::size_t port_index(std::int8_t port) {
	const auto magnitude = static_cast<std::uint8_t>(port < 0 ? -port : port);
	return magnitude < g_voltage.size() ? static_cast<std::size_t>(magnitude) : 0;
}
}

namespace pros {
extern "C" {
std::uint32_t millis(void) {
	return g_millis;
}

void delay(const std::uint32_t milliseconds) {
	g_millis += milliseconds;
}

void task_delay(const std::uint32_t milliseconds) {
	g_millis += milliseconds;
}

void task_delay_until(std::uint32_t* const prev_time, const std::uint32_t delta) {
	if (prev_time != nullptr) {
		*prev_time += delta;
		if (*prev_time > g_millis) {
			g_millis = *prev_time;
		}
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
	return 0;
}

std::uint8_t is_disabled(void) {
	return 1;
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
	(void)init_state;
}

DigitalOut::DigitalOut(ext_adi_port_pair_t port_pair, bool init_state) : Port(port_pair, E_ADI_DIGITAL_OUT) {
	(void)init_state;
}

ext_adi_port_tuple_t Port::get_port(void) const {
	return std::make_tuple(_smart_port, _adi_port, static_cast<std::uint8_t>(0));
}

ext_adi_port_tuple_t Encoder::get_port(void) const {
	return std::make_tuple(_port_pair.first, _port_pair.second, static_cast<std::uint8_t>(0));
}

std::int32_t Port::set_value(std::int32_t value) const {
	(void)value;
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

Task::Task(task_fn_t function, void* parameters, std::uint32_t, std::uint16_t, const char*) : task(nullptr) {
	(void)function;
	(void)parameters;
}

void Task::suspend(void) {}

void Task::resume(void) {}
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

std::int32_t Controller::get_analog(controller_analog_e_t) {
	return 0;
}

std::int32_t Controller::get_digital(controller_digital_e_t) {
	return 0;
}

std::int32_t Controller::get_digital_new_press(controller_digital_e_t) {
	return 0;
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
	return 1;
}

std::int32_t Imu::set_data_rate(std::uint32_t) const {
	return 1;
}

double Imu::get_rotation() const {
	return 0.0;
}

double Imu::get_heading() const {
	return 0.0;
}

pros::quaternion_s_t Imu::get_quaternion() const {
	pros::quaternion_s_t value{};
	value.w = 1.0;
	return value;
}

pros::euler_s_t Imu::get_euler() const {
	return pros::euler_s_t{};
}

double Imu::get_pitch() const {
	return 0.0;
}

double Imu::get_roll() const {
	return 0.0;
}

double Imu::get_yaw() const {
	return 0.0;
}

pros::imu_gyro_s_t Imu::get_gyro_rate() const {
	return pros::imu_gyro_s_t{};
}

pros::imu_accel_s_t Imu::get_accel() const {
	return pros::imu_accel_s_t{};
}

std::int32_t Imu::tare_rotation() const {
	return 1;
}

std::int32_t Imu::tare_heading() const {
	return 1;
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

std::int32_t Imu::set_heading(double) const {
	return 1;
}

std::int32_t Imu::set_rotation(double) const {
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
	return false;
}

imu_orientation_e_t Imu::get_physical_orientation() const {
	return E_IMU_Z_UP;
}

Optical::Optical(std::uint8_t port) : Device(port, DeviceType::optical) {}

double Optical::get_hue() {
	return 0.0;
}

double Optical::get_saturation() {
	return 0.0;
}

double Optical::get_brightness() {
	return 0.0;
}

std::int32_t Optical::get_proximity() {
	return 0;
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

Motor::Motor(std::int8_t port, MotorGears gearset, MotorUnits encoder_units) : Device(static_cast<std::uint8_t>(port), DeviceType::motor), _port(port) {
	const auto index = port_index(_port);
	if (index != 0) {
		g_brake[index] = static_cast<std::int32_t>(MotorBrake::coast);
	}
	(void)gearset;
	(void)encoder_units;
}

std::int32_t Motor::move(std::int32_t voltage) const {
	g_voltage[port_index(_port)] = voltage;
	return 1;
}

std::int32_t Motor::move_absolute(double, std::int32_t) const {
	return 1;
}

std::int32_t Motor::move_relative(double, std::int32_t) const {
	return 1;
}

std::int32_t Motor::move_velocity(std::int32_t velocity) const {
	g_voltage[port_index(_port)] = velocity;
	return 1;
}

std::int32_t Motor::move_voltage(std::int32_t voltage) const {
	return move(voltage);
}

std::int32_t Motor::brake(void) const {
	g_voltage[port_index(_port)] = 0;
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
	return 0.0;
}

std::vector<double> Motor::get_actual_velocity_all(void) const {
	return std::vector<double>(1, 0.0);
}

std::int32_t Motor::get_current_draw(std::uint8_t) const {
	return 0;
}

std::vector<std::int32_t> Motor::get_current_draw_all(void) const {
	return std::vector<std::int32_t>(1, 0);
}

std::int32_t Motor::get_direction(std::uint8_t) const {
	return 0;
}

std::vector<std::int32_t> Motor::get_direction_all(void) const {
	return std::vector<std::int32_t>(1, 0);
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
	return g_position[port_index(_port)];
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
		*timestamp = g_millis;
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
	return g_voltage[port_index(_port)];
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
	return static_cast<MotorBrake>(g_brake[port_index(_port)]);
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
	return _port < 0 ? 1 : 0;
}

std::vector<std::int32_t> Motor::is_reversed_all(void) const {
	return std::vector<std::int32_t>(1, is_reversed(0));
}

std::int32_t Motor::set_brake_mode(MotorBrake mode, std::uint8_t) const {
	g_brake[port_index(_port)] = static_cast<std::int32_t>(mode);
	return 1;
}

std::int32_t Motor::set_brake_mode(pros::motor_brake_mode_e_t mode, std::uint8_t) const {
	g_brake[port_index(_port)] = static_cast<std::int32_t>(mode);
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

std::int32_t Motor::set_reversed(bool, std::uint8_t) {
	return 1;
}

std::int32_t Motor::set_voltage_limit(std::int32_t, std::uint8_t) const {
	return 1;
}

std::int32_t Motor::set_zero_position(double position, std::uint8_t) const {
	g_position[port_index(_port)] = position;
	return 1;
}

std::int32_t Motor::tare_position(std::uint8_t) const {
	g_position[port_index(_port)] = 0.0;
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
	for (const auto port : _ports) {
		g_voltage[port_index(port)] = voltage;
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
	return move(voltage);
}

std::int32_t MotorGroup::brake(void) const {
	return move(0);
}

std::int32_t MotorGroup::modify_profiled_velocity(std::int32_t velocity) const {
	return velocity;
}

std::int32_t MotorGroup::set_brake_mode(pros::motor_brake_mode_e_t mode, std::uint8_t) const {
	for (const auto port : _ports) {
		g_brake[port_index(port)] = static_cast<std::int32_t>(mode);
	}
	return 1;
}

std::int32_t MotorGroup::set_brake_mode(MotorBrake mode, std::uint8_t) const {
	for (const auto port : _ports) {
		g_brake[port_index(port)] = static_cast<std::int32_t>(mode);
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
		g_position[port_index(port)] = 0.0;
	}
	return 1;
}

std::int32_t MotorGroup::tare_position_all(void) const {
	return tare_position(0);
}

double MotorGroup::get_position(std::uint8_t) const {
	double total = 0.0;
	for (const auto port : _ports) {
		total += g_position[port_index(port)];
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
double MotorGroup::get_actual_velocity(std::uint8_t) const { return 0.0; }
double MotorGroup::get_efficiency(std::uint8_t) const { return 0.0; }
double MotorGroup::get_power(std::uint8_t) const { return 0.0; }
double MotorGroup::get_temperature(std::uint8_t) const { return 25.0; }
double MotorGroup::get_torque(std::uint8_t) const { return 0.0; }
std::int32_t MotorGroup::get_target_velocity(std::uint8_t) const { return 0; }
std::int32_t MotorGroup::get_current_draw(std::uint8_t) const { return 0; }
std::int32_t MotorGroup::get_direction(std::uint8_t) const { return 0; }
std::uint32_t MotorGroup::get_faults(std::uint8_t) const { return 0; }
std::uint32_t MotorGroup::get_flags(std::uint8_t) const { return 0; }
std::int32_t MotorGroup::get_raw_position(std::uint32_t* const, std::uint8_t) const { return 0; }
std::int32_t MotorGroup::get_voltage(std::uint8_t) const { return 0; }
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
