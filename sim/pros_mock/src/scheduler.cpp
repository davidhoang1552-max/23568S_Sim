#include "sim_runtime.hpp"

#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>

#include <algorithm>
#include <limits>
#include <vector>

namespace sim::sched {
namespace {

enum class RunState {
	Ready,
	Parked,
	Suspended,
	Finished,
};

struct TaskDesc {
	void (*function)(void*) = nullptr;
	void* parameters = nullptr;
	std::uint32_t id = 0;
	void* fiber = nullptr;
	RunState state = RunState::Ready;
	std::uint64_t wake_ms = 0;
	bool lifecycle = false;
};

struct Registry {
	std::vector<TaskDesc*> pending;
	std::vector<TaskDesc*> tasks;
	void* scheduler_fiber = nullptr;
	std::uint64_t now_ms = 0;
	std::uint64_t next_id = 0;
	bool lifecycle_done = false;
	std::uint64_t dispatches = 0;
	TaskDesc* current = nullptr;

	~Registry() {
		for (TaskDesc* task : pending) {
			delete task;
		}
		for (TaskDesc* task : tasks) {
			delete task;
		}
	}
};

Registry& registry() {
	static Registry instance;
	return instance;
}

constexpr std::uint64_t kDispatchBudget = 100000;

void WINAPI fiber_main(void* parameter) {
	TaskDesc* task = static_cast<TaskDesc*>(parameter);
	registry().current = task;
	task->function(task->parameters);
	registry().current = nullptr;
	task->state = RunState::Finished;
	if (task->lifecycle) {
		registry().lifecycle_done = true;
	}
	SwitchToFiber(registry().scheduler_fiber);
}

void park_current(std::uint64_t wake) {
	TaskDesc* self = registry().current;
	self->wake_ms = wake;
	self->state = RunState::Parked;
	SwitchToFiber(registry().scheduler_fiber);
	registry().current = self;
}

void yield_current() {
	TaskDesc* self = registry().current;
	self->state = RunState::Ready;
	SwitchToFiber(registry().scheduler_fiber);
	registry().current = self;
}

TaskDesc* pick_next_ready(std::size_t& cursor) {
	Registry& reg = registry();
	const std::size_t count = reg.tasks.size();
	for (std::size_t offset = 0; offset < count; ++offset) {
		TaskDesc* task = reg.tasks[(cursor + offset) % count];
		if (task->state == RunState::Ready) {
			cursor = ((cursor + offset) % count + 1) % count;
			return task;
		}
	}
	return nullptr;
}

}

void* create_task(void (*function)(void*), void* parameters, std::uint32_t, std::uint16_t, const char*) {
	if (function == nullptr) {
		return nullptr;
	}
	Registry& reg = registry();
	TaskDesc* task = new TaskDesc();
	task->function = function;
	task->parameters = parameters;
	if (reg.scheduler_fiber == nullptr) {
		reg.pending.push_back(task);
	} else {
		task->id = static_cast<std::uint32_t>(reg.next_id++);
		task->fiber = CreateFiber(1024 * 1024, fiber_main, task);
		reg.tasks.push_back(task);
	}
	return task;
}

void start(void (*lifecycle)(void*), void* parameters) {
	Registry& reg = registry();
	if (reg.scheduler_fiber == nullptr) {
		reg.scheduler_fiber = ConvertThreadToFiber(nullptr);
	}
	TaskDesc* lifecycle_task = new TaskDesc();
	lifecycle_task->function = lifecycle;
	lifecycle_task->parameters = parameters;
	lifecycle_task->lifecycle = true;
	lifecycle_task->fiber = CreateFiber(1024 * 1024, fiber_main, lifecycle_task);
	reg.tasks.push_back(lifecycle_task);
	for (TaskDesc* task : reg.pending) {
		task->fiber = CreateFiber(1024 * 1024, fiber_main, task);
		reg.tasks.push_back(task);
	}
	reg.pending.clear();
	reg.next_id = static_cast<std::uint64_t>(reg.tasks.size());
	for (std::size_t index = 0; index < reg.tasks.size(); ++index) {
		reg.tasks[index]->id = static_cast<std::uint32_t>(index);
	}
}

void set_time(std::uint64_t ms) {
	registry().now_ms = ms;
}

std::uint64_t now_ms() {
	return registry().now_ms;
}

std::uint64_t next_wake_ms() {
	Registry& reg = registry();
	std::uint64_t wake = std::numeric_limits<std::uint64_t>::max();
	for (TaskDesc* task : reg.tasks) {
		if (task->state == RunState::Parked && task->wake_ms < wake) {
			wake = task->wake_ms;
		}
	}
	return wake;
}

void delay(std::uint32_t ms) {
	if (registry().current == nullptr) {
		return;
	}
	if (ms == 0) {
		yield_current();
		return;
	}
	park_current(registry().now_ms + ms);
}

void delay_until(std::uint32_t* prev_time, std::uint32_t delta) {
	if (prev_time == nullptr || registry().current == nullptr) {
		return;
	}
	*prev_time += delta;
	const std::uint64_t target = *prev_time;
	if (target > registry().now_ms) {
		park_current(target);
	}
}

void suspend_task(void* handle) {
	TaskDesc* task = static_cast<TaskDesc*>(handle);
	if (task == nullptr || task->state == RunState::Finished) {
		return;
	}
	task->state = RunState::Suspended;
	if (registry().current == task) {
		SwitchToFiber(registry().scheduler_fiber);
		registry().current = task;
	}
}

void resume_task(void* handle) {
	TaskDesc* task = static_cast<TaskDesc*>(handle);
	if (task == nullptr || task->state != RunState::Suspended) {
		return;
	}
	task->state = RunState::Ready;
}

int pump() {
	Registry& reg = registry();
	if (reg.lifecycle_done) {
		return PumpLifecycleDone;
	}
	for (TaskDesc* task : reg.tasks) {
		if (task->state == RunState::Parked && task->wake_ms <= reg.now_ms) {
			task->state = RunState::Ready;
		}
	}
	std::uint64_t budget = kDispatchBudget;
	std::size_t cursor = 0;
	while (true) {
		TaskDesc* task = pick_next_ready(cursor);
		if (task == nullptr) {
			return reg.lifecycle_done ? PumpLifecycleDone : PumpParked;
		}
		if (budget == 0) {
			return PumpBudgetExceeded;
		}
		--budget;
		++reg.dispatches;
		SwitchToFiber(task->fiber);
		if (reg.lifecycle_done) {
			return PumpLifecycleDone;
		}
	}
}

std::uint64_t dispatch_count() {
	return registry().dispatches;
}

}
