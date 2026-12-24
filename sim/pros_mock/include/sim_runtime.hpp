#pragma once

#include <cstdint>

#include "protocol.hpp"

namespace sim::runtime {
void apply_frame(const sim::ipc::Frame& frame);
void fill_state(sim::ipc::State& state);
std::uint64_t time_ms();
}

namespace sim::sched {
enum PumpStatus {
	PumpParked = 0,
	PumpLifecycleDone = 1,
	PumpBudgetExceeded = 2,
};
void* create_task(void (*function)(void*), void* parameters, std::uint32_t priority, std::uint16_t stack_depth, const char* name);
void start(void (*lifecycle)(void*), void* parameters);
void set_time(std::uint64_t ms);
std::uint64_t now_ms();
std::uint64_t next_wake_ms();
void delay(std::uint32_t ms);
void delay_until(std::uint32_t* prev_time, std::uint32_t delta);
void suspend_task(void* handle);
void resume_task(void* handle);
int pump();
std::uint64_t dispatch_count();
}
