#pragma once

#include <cstdint>

namespace sim::ipc {
constexpr std::uint32_t kMagic = 0x314D4953u;
constexpr std::uint16_t kVersion = 1;
constexpr std::uint16_t kKindHello = 1;
constexpr std::uint16_t kKindWelcome = 2;
constexpr std::uint16_t kKindState = 3;
constexpr std::uint16_t kKindFrame = 4;
constexpr std::uint32_t kStateDone = 1u << 0;
constexpr std::uint32_t kFrameRunEnd = 1u << 0;
constexpr std::uint32_t kFrameConnected = 1u << 1;
constexpr std::uint32_t kFrameDisabled = 1u << 2;
constexpr std::uint32_t kFrameAutonomous = 1u << 3;
constexpr int kPorts = 22;
constexpr int kAdiPorts = 8;
constexpr int kAnalogChannels = 4;

#pragma pack(push, 1)
struct Hello {
	std::uint32_t magic;
	std::uint16_t version;
	std::uint16_t kind;
	std::uint32_t state_size;
	std::uint32_t frame_size;
};

struct Welcome {
	std::uint32_t magic;
	std::uint16_t version;
	std::uint16_t kind;
	std::uint32_t status;
	std::uint32_t reserved;
};

struct State {
	std::uint32_t magic;
	std::uint16_t version;
	std::uint16_t kind;
	std::uint32_t seq;
	std::uint32_t time_ms;
	std::uint32_t next_wake_ms;
	std::uint32_t flags;
	std::uint32_t reserved;
	std::int32_t motor_mv[kPorts];
	std::uint32_t adi_out;
};

struct Frame {
	std::uint32_t magic;
	std::uint16_t version;
	std::uint16_t kind;
	std::uint32_t seq;
	std::uint32_t time_ms;
	std::uint32_t flags;
	std::uint32_t digital_mask;
	std::int32_t analog[kAnalogChannels];
	double motor_pos[kPorts];
	double motor_vel[kPorts];
	double motor_current[kPorts];
	double imu_rotation_deg;
	double imu_heading_deg;
	double imu_pitch_deg;
	double imu_roll_deg;
	double imu_yaw_deg;
	double imu_accel[3];
	double imu_gyro[3];
	double optical_hue;
	double optical_saturation;
	double optical_brightness;
	std::int32_t optical_proximity;
	std::uint32_t reserved;
};
#pragma pack(pop)

static_assert(sizeof(Hello) == 16, "Hello layout changed");
static_assert(sizeof(Welcome) == 16, "Welcome layout changed");
static_assert(sizeof(State) == 120, "State layout changed");
static_assert(sizeof(Frame) == 688, "Frame layout changed");
}
