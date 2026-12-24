#include "main.h"

#include "protocol.hpp"
#include "sim_runtime.hpp"
#include "ipc_socket.hpp"

#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace {
void lifecycle(void*) {
	initialize();
	while (true) {
		if (pros::competition::is_disabled()) {
			if (pros::competition::is_connected()) {
				competition_initialize();
			} else {
				disabled();
			}
		} else if (pros::competition::is_autonomous()) {
			autonomous();
			return;
		} else {
			opcontrol();
		}
	}
}
}

int main(int argc, char** argv) {
	int port = 0;
	for (int index = 1; index < argc; ++index) {
		if (std::strcmp(argv[index], "--port") == 0 && index + 1 < argc) {
			port = std::atoi(argv[index + 1]);
		}
	}
	if (port <= 0 || port > 65535) {
		std::printf("usage: sim_brain --port <port>\n");
		return 2;
	}
	if (!ipc_socket::open(port)) {
		std::printf("connect to host failed\n");
		return 1;
	}

	sim::ipc::Hello hello{};
	hello.magic = sim::ipc::kMagic;
	hello.version = sim::ipc::kVersion;
	hello.kind = sim::ipc::kKindHello;
	hello.state_size = sizeof(sim::ipc::State);
	hello.frame_size = sizeof(sim::ipc::Frame);
	if (!ipc_socket::send_all(reinterpret_cast<const char*>(&hello), sizeof(hello))) {
		std::printf("hello send failed\n");
		return 1;
	}
	sim::ipc::Welcome welcome{};
	if (!ipc_socket::recv_exact(reinterpret_cast<char*>(&welcome), sizeof(welcome))) {
		std::printf("welcome receive failed\n");
		return 1;
	}
	if (welcome.magic != sim::ipc::kMagic || welcome.version != sim::ipc::kVersion || welcome.kind != sim::ipc::kKindWelcome || welcome.status != 0) {
		std::printf("welcome rejected\n");
		return 1;
	}

	sim::sched::start(lifecycle, nullptr);

	std::uint32_t state_seq = 0;
	sim::ipc::Frame frame{};
	while (true) {
		if (!ipc_socket::recv_exact(reinterpret_cast<char*>(&frame), sizeof(frame))) {
			std::printf("host disconnected\n");
			return 1;
		}
		if (frame.magic != sim::ipc::kMagic || frame.version != sim::ipc::kVersion || frame.kind != sim::ipc::kKindFrame) {
			std::printf("frame rejected\n");
			return 1;
		}
		if (frame.flags & sim::ipc::kFrameRunEnd) {
			break;
		}
		sim::sched::set_time(frame.time_ms);
		sim::runtime::apply_frame(frame);
		const int status = sim::sched::pump();
		sim::ipc::State state{};
		sim::runtime::fill_state(state);
		state.seq = state_seq++;
		state.flags = status == sim::sched::PumpLifecycleDone ? sim::ipc::kStateDone : 0;
		if (!ipc_socket::send_all(reinterpret_cast<const char*>(&state), sizeof(state))) {
			std::printf("state send failed\n");
			return 1;
		}
		if (status == sim::sched::PumpLifecycleDone) {
			break;
		}
		if (status == sim::sched::PumpBudgetExceeded) {
			std::printf("scheduler dispatch budget exceeded at time %u ms\n", state.time_ms);
			return 3;
		}
	}
	ipc_socket::close();
	return 0;
}
