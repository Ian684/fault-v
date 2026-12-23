// The chip behind the remote_bitbang protocol of OpenOCD: serve <image or -> <port file> [clock cycles per half period of TCK]
// Listens on a free port of 127.0.0.1, writes it to the port file and serves one connection. The chip runs on while nothing arrives.
#include "chip.h"
#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>
int main(int argc, char** argv) {
    Chip c; c.record = false;
    if (std::string(argv[1]) != "-") { if (!c.load(argv[1])) return 2; } else { c.ticks(5); c.t->rst = 0; }
    c.record = false; int half = argc > 3 ? atoi(argv[3]) : 2;
    int s = socket(AF_INET, SOCK_STREAM, 0), one = 1; sockaddr_in a{}; a.sin_family = AF_INET; a.sin_addr.s_addr = htonl(INADDR_LOOPBACK); socklen_t l = sizeof a;
    if (bind(s, (sockaddr*)&a, l) || listen(s, 1) || getsockname(s, (sockaddr*)&a, &l)) return 3;
    std::string tmp = std::string(argv[2]) + ".tmp"; FILE* f = fopen(tmp.c_str(), "w"); fprintf(f, "%d\n", ntohs(a.sin_port)); fclose(f); rename(tmp.c_str(), argv[2]);
    pollfd w{s, POLLIN, 0}; if (poll(&w, 1, 60000) <= 0) return 4;
    int k = accept(s, 0, 0); setsockopt(k, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one); fcntl(k, F_SETFL, O_NONBLOCK);
    char in[65536]; std::string out; long bits = 0;
    for (;;) {
        ssize_t n = read(k, in, sizeof in);
        if (n == 0) break;
        if (n < 0) { c.ticks(500); continue; }
        for (ssize_t i = 0; i < n; i++) {
            char q = in[i];
            if (q >= '0' && q <= '7') { int v = q - '0'; c.t->tck = v >> 2; c.t->tms = v >> 1 & 1; c.t->tdi = v & 1; c.ticks(half); bits++; }
            else if (q == 'R') { c.t->eval(); out += c.t->tdo ? '1' : '0'; }
            else if (q >= 'r' && q <= 'u') { c.t->trst_n = !((q - 'r') >> 1); c.ticks(half); }
            else if (q == 'Q') { fprintf(stderr, "cycles %ld edges %ld\n", c.cycles, bits); return 0; }
        }
        for (size_t o = 0; o < out.size();) { ssize_t m = write(k, out.data() + o, out.size() - o); if (m > 0) o += m; }
        out.clear();
    }
    fprintf(stderr, "cycles %ld edges %ld\n", c.cycles, bits); return 0;
}
