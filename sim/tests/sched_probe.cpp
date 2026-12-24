#include "sim_runtime.hpp"

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

namespace {
std::vector<std::string> g_events;

std::string tag(const char* name) {
	return std::string(name) + "@" + std::to_string(sim::sched::now_ms());
}

void expect_events(const std::vector<std::string>& expected) {
	if (g_events.size() != expected.size()) {
		std::printf("probe event count mismatch: got %zu want %zu\n", g_events.size(), expected.size());
		for (const std::string& event : g_events) {
			std::printf("  got %s\n", event.c_str());
		}
		std::exit(1);
	}
	for (std::size_t index = 0; index < expected.size(); ++index) {
		if (g_events[index] != expected[index]) {
			std::printf("probe event %zu mismatch: got %s want %s\n", index, g_events[index].c_str(), expected[index].c_str());
			std::exit(1);
		}
	}
}

int drive(std::uint64_t max_ms) {
	sim::sched::set_time(0);
	while (true) {
		const int status = sim::sched::pump();
		if (status == sim::sched::PumpLifecycleDone) {
			return 0;
		}
		if (status == sim::sched::PumpBudgetExceeded) {
			return 3;
		}
		const std::uint64_t wake = sim::sched::next_wake_ms();
		if (wake == 0xFFFFFFFFFFFFFFFFull || wake > max_ms) {
			return 4;
		}
		sim::sched::set_time(wake);
	}
}

void task_a(void*) {
	for (int round = 0; round < 3; ++round) {
		g_events.push_back(tag("a"));
		sim::sched::delay(10);
	}
}

void task_b(void*) {
	for (int round = 0; round < 3; ++round) {
		g_events.push_back(tag("b"));
		sim::sched::delay(10);
	}
}

void life_order(void*) {
	g_events.push_back(tag("init"));
	sim::sched::delay(40);
}

int scenario_order() {
	sim::sched::create_task(task_a, nullptr, 8, 0x2000, "a");
	sim::sched::create_task(task_b, nullptr, 8, 0x2000, "b");
	sim::sched::start(life_order, nullptr);
	const int status = drive(1000);
	if (status != 0) {
		return status;
	}
	expect_events({"init@0", "a@0", "b@0", "a@10", "b@10", "a@20", "b@20"});
	if (sim::sched::dispatch_count() == 0) {
		std::printf("probe dispatch_count is zero\n");
		return 1;
	}
	return 0;
}

void task_periodic(void*) {
	std::uint32_t previous = 0;
	for (int round = 0; round < 4; ++round) {
		g_events.push_back(tag("p"));
		sim::sched::delay_until(&previous, 30);
	}
}

void life_periodic(void*) {
	sim::sched::delay(130);
}

int scenario_periodic() {
	sim::sched::create_task(task_periodic, nullptr, 8, 0x2000, "p");
	sim::sched::start(life_periodic, nullptr);
	const int status = drive(1000);
	if (status != 0) {
		return status;
	}
	expect_events({"p@0", "p@30", "p@60", "p@90"});
	return 0;
}

void task_background(void*) {
	while (true) {
		sim::sched::delay(20);
	}
}

void life_background(void*) {
	sim::sched::delay(100);
}

int scenario_background() {
	sim::sched::create_task(task_background, nullptr, 8, 0x2000, "bg");
	sim::sched::start(life_background, nullptr);
	const int status = drive(1000);
	if (status != 0) {
		return status;
	}
	if (sim::sched::now_ms() != 100) {
		std::printf("probe lifecycle done at wrong time: %llu\n", static_cast<unsigned long long>(sim::sched::now_ms()));
		return 1;
	}
	return 0;
}

void task_spin(void*) {
	while (true) {
		sim::sched::delay(0);
	}
}

void life_spin(void*) {
	sim::sched::delay(50);
}

int scenario_runaway() {
	sim::sched::create_task(task_spin, nullptr, 8, 0x2000, "spin");
	sim::sched::start(life_spin, nullptr);
	return drive(1000);
}

void* g_victim = nullptr;

void task_victim(void*) {
	g_events.push_back(tag("v"));
	sim::sched::suspend_task(g_victim);
	g_events.push_back(tag("v"));
	sim::sched::delay(10);
}

void task_resumer(void*) {
	sim::sched::delay(10);
	g_events.push_back(tag("r"));
	sim::sched::resume_task(g_victim);
}

void life_suspend(void*) {
	sim::sched::delay(60);
}

int scenario_suspend() {
	g_victim = sim::sched::create_task(task_victim, nullptr, 8, 0x2000, "victim");
	sim::sched::create_task(task_resumer, nullptr, 8, 0x2000, "resumer");
	sim::sched::start(life_suspend, nullptr);
	sim::sched::set_time(0);
	int status = sim::sched::pump();
	if (status != sim::sched::PumpParked) {
		std::printf("probe first pump status unexpected: %d\n", status);
		return 1;
	}
	if (sim::sched::next_wake_ms() != 10) {
		std::printf("probe suspended task still counted in next_wake: %llu\n", static_cast<unsigned long long>(sim::sched::next_wake_ms()));
		return 1;
	}
	while (status == sim::sched::PumpParked) {
		const std::uint64_t wake = sim::sched::next_wake_ms();
		if (wake == 0xFFFFFFFFFFFFFFFFull || wake > 1000) {
			std::printf("probe suspend scenario never finished\n");
			return 4;
		}
		sim::sched::set_time(wake);
		status = sim::sched::pump();
	}
	if (status != sim::sched::PumpLifecycleDone) {
		std::printf("probe suspend lifecycle status unexpected: %d\n", status);
		return 1;
	}
	expect_events({"v@0", "r@10", "v@10"});
	return 0;
}
}

int main(int argc, char** argv) {
	if (argc < 2) {
		std::printf("usage: sim_sched_probe <order|periodic|background|runaway|suspend>\n");
		return 2;
	}
	const char* scenario = argv[1];
	int status;
	if (std::strcmp(scenario, "order") == 0) {
		status = scenario_order();
	} else if (std::strcmp(scenario, "periodic") == 0) {
		status = scenario_periodic();
	} else if (std::strcmp(scenario, "background") == 0) {
		status = scenario_background();
	} else if (std::strcmp(scenario, "runaway") == 0) {
		status = scenario_runaway();
	} else if (std::strcmp(scenario, "suspend") == 0) {
		status = scenario_suspend();
	} else {
		std::printf("probe unknown scenario: %s\n", scenario);
		return 2;
	}
	if (status == 0) {
		std::printf("probe=%s ok\n", scenario);
		return 0;
	}
	if (status == 3) {
		std::printf("probe=%s budget-exceeded\n", scenario);
		return 3;
	}
	return status;
}
