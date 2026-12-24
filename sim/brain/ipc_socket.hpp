#pragma once

namespace ipc_socket {
bool open(int port);
bool send_all(const char* buffer, int size);
bool recv_exact(char* buffer, int size);
void close();
}
