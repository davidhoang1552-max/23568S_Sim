#include <winsock2.h>
#include <ws2tcpip.h>

#include "ipc_socket.hpp"

#pragma comment(lib, "ws2_32.lib")

namespace {
SOCKET g_socket = INVALID_SOCKET;
}

namespace ipc_socket {
bool open(int port) {
	WSADATA wsa{};
	if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) {
		return false;
	}
	g_socket = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
	if (g_socket == INVALID_SOCKET) {
		WSACleanup();
		return false;
	}
	sockaddr_in address{};
	address.sin_family = AF_INET;
	address.sin_port = htons(static_cast<u_short>(port));
	inet_pton(AF_INET, "127.0.0.1", &address.sin_addr);
	if (connect(g_socket, reinterpret_cast<sockaddr*>(&address), sizeof(address)) != 0) {
		closesocket(g_socket);
		g_socket = INVALID_SOCKET;
		WSACleanup();
		return false;
	}
	BOOL nodelay = TRUE;
	setsockopt(g_socket, IPPROTO_TCP, TCP_NODELAY, reinterpret_cast<const char*>(&nodelay), sizeof(nodelay));
	return true;
}

bool send_all(const char* buffer, int size) {
	int sent = 0;
	while (sent < size) {
		const int chunk = send(g_socket, buffer + sent, size - sent, 0);
		if (chunk <= 0) {
			return false;
		}
		sent += chunk;
	}
	return true;
}

bool recv_exact(char* buffer, int size) {
	int received = 0;
	while (received < size) {
		const int chunk = recv(g_socket, buffer + received, size - received, 0);
		if (chunk <= 0) {
			return false;
		}
		received += chunk;
	}
	return true;
}

void close() {
	if (g_socket != INVALID_SOCKET) {
		closesocket(g_socket);
		g_socket = INVALID_SOCKET;
	}
	WSACleanup();
}
}
