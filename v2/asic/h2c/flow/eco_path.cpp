// Shortest legal stub on a non-uniform grid, met1..met4. Called by eco_c4j.py through ctypes. Units nm.
// g++ -O2 -shared -fPIC -o eco_path.so eco_path.cpp
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <queue>
#include <vector>
using namespace std;
static const int SP[4] = {140, 140, 300, 300};

// rects: layer x0 y0 x1 y1 of foreign metal. cuts: kind(0 L1M1,1..3) x y of the net's own vias. half: hx hy for wire l0..l3 (0-3),
// start contact on met1 (4), via k lower and upper pad (5+2k, 6+2k), landing contact (11). starts/lands: centre ranges of L1M1 contacts.
// segs: layer x0 y0 x1 y1 (target wires), points: layer x y (target vias), pens: layer x0 y0 x1 y1 (+400 each).
// wires: existing metal of the net to start from instead of a pin; source: index into wires, or -1.
// Returns the path length written to path (layer, i, j), 0 no path, -1 start pin blocked, -2 goal blocked. target: index into segs, -1 via or vertex, -2 pin contact.
extern "C" int find_path(int nx, const int* xs, int ny, const int* ys, int nr, const int* rects, const int* half, int nc,
                         const int* cuts, const int* cutdist, int ns, const int* starts, int nl, const int* lands, int ng,
                         const int* segs, int np, const int* points, int npen, const int* pens, int maxpath, int* path,
                         int* target, int nw, const int* wires, int* source, int wrong) {
  const int N = nx * ny;
  auto lo = [](const int* v, int n, int a) { return int(lower_bound(v, v + n, a) - v); };
  auto hi = [](const int* v, int n, int a) { return int(upper_bound(v, v + n, a) - v); };
  vector<uint8_t> wire(4 * N), via(3 * N), con(N), dst(N);  // con: start contact, dst: landing contact
  auto fill = [&](uint8_t* m, const int* r, int hx, int hy, int sp) {  // centres closer than spacing
    int i0 = hi(xs, nx, r[1] - hx - sp), i1 = lo(xs, nx, r[3] + hx + sp), j0 = hi(ys, ny, r[2] - hy - sp), j1 = lo(ys, ny, r[4] + hy + sp);
    if (j1 > j0) for (int i = i0; i < i1; i++) memset(m + i * ny + j0, 1, j1 - j0);
  };
  for (int k = 0; k < nr; k++) {
    const int* r = rects + 5 * k; int l = r[0];
    fill(&wire[l * N], r, half[2 * l], half[2 * l + 1], SP[l]);
    if (l == 0) fill(&con[0], r, half[8], half[9], SP[0]), fill(&dst[0], r, half[22], half[23], SP[0]);
    if (l < 3) fill(&via[l * N], r, half[10 + 4 * l], half[11 + 4 * l], SP[l]);
    if (l > 0) fill(&via[(l - 1) * N], r, half[12 + 4 * (l - 1)], half[13 + 4 * (l - 1)], SP[l]);
  }
  for (int k = 0; k < nc; k++) {
    int kind = cuts[3 * k], d = cutdist[kind], r[5] = {0, cuts[3 * k + 1], cuts[3 * k + 2], cuts[3 * k + 1], cuts[3 * k + 2]};
    fill(kind ? &via[(kind - 1) * N] : &con[0], r, 0, 0, d);
    if (!kind) fill(&dst[0], r, 0, 0, d);
  }
  vector<int> pen(4 * N), goal(4 * N, -9), cost(4 * N, INT32_MAX), prev(4 * N, -1);
  for (int k = 0; k < npen; k++) {
    const int* r = pens + 5 * k;
    for (int i = lo(xs, nx, r[1]), e = hi(xs, nx, r[3]); i < e; i++)
      for (int j = lo(ys, ny, r[2]), f = hi(ys, ny, r[4]); j < f; j++) pen[r[0] * N + i * ny + j] += 400;
  }
  auto contacts = [&](int n, const int* R, const vector<uint8_t>& con, auto f) {
    for (int k = 0; k < n; k++)
      for (int i = lo(xs, nx, R[4 * k]), e = hi(xs, nx, R[4 * k + 2]); i < e; i++)
        for (int j = lo(ys, ny, R[4 * k + 1]), g = hi(ys, ny, R[4 * k + 3]); j < g; j++) if (!con[i * ny + j]) f(i * ny + j);
  };
  for (int k = 0; k < np; k++) {
    int i = lo(xs, nx, points[3 * k + 1]), j = lo(ys, ny, points[3 * k + 2]);
    if (i < nx && j < ny && xs[i] == points[3 * k + 1] && ys[j] == points[3 * k + 2]) goal[points[3 * k] * N + i * ny + j] = -1;
  }
  bool any = np > 0;
  for (int k = 0; k < ng; k++) {
    const int* s = segs + 5 * k;
    bool vert = s[1] == s[3];
    int i0 = lo(xs, nx, s[1]), i1 = hi(xs, nx, s[3]), j0 = lo(ys, ny, s[2]), j1 = hi(ys, ny, s[4]);
    if (vert ? (i0 >= nx || xs[i0] != s[1]) : (j0 >= ny || ys[j0] != s[2])) continue;
    for (int i = i0; i < i1; i++) for (int j = j0; j < j1; j++) { int& g = goal[s[0] * N + i * ny + j]; if (g == -9) g = k; any = true; }
  }
  contacts(nl, lands, dst, [&](int u) { goal[u] = -2; any = true; });
  if (!any) return -2;
  typedef pair<int, int> P;
  priority_queue<P, vector<P>, greater<P>> q;
  contacts(ns, starts, con, [&](int u) { if (pen[u] < cost[u]) { cost[u] = pen[u]; q.push({pen[u], u}); } });
  vector<int> from;  // starts on existing wire: layer x0 y0 x1 y1, cost 0
  if (nw) from.assign(4 * N, -1);
  for (int k = 0; k < nw; k++) {
    const int* s = wires + 5 * k;
    int i0 = lo(xs, nx, s[1]), i1 = hi(xs, nx, s[3]), j0 = lo(ys, ny, s[2]), j1 = hi(ys, ny, s[4]);
    for (int i = i0; i < i1; i++) for (int j = j0; j < j1; j++) {
      int u = s[0] * N + i * ny + j;
      if (from[u] < 0) { from[u] = k; cost[u] = pen[u]; q.push({pen[u], u}); }
    }
  }
  if (q.empty()) return -1;
  int end = -1;
  while (!q.empty()) {
    auto [g, u] = q.top(); q.pop();
    if (g != cost[u]) continue;
    if (goal[u] != -9) { end = u; break; }
    int l = u / N, i = u % N / ny, j = u % N % ny, c = i * ny + j;
    auto go = [&](int v, int d) { d += g + pen[v]; if (d < cost[v]) { cost[v] = d; prev[v] = u; q.push({d, v}); } };
    // met1/met3 run in x, met2/met4 in y; wrong > 1 keeps long wires on their layer's direction and off met1
    int wx = (l % 2 ? wrong : 1) * (wrong > 1 && l == 0 ? 2 : 1), wy = (l % 2 ? 1 : wrong) * (wrong > 1 && l == 0 ? 2 : 1);
    if (i && !wire[u - ny]) go(u - ny, wx * (xs[i] - xs[i - 1]));
    if (i + 1 < nx && !wire[u + ny]) go(u + ny, wx * (xs[i + 1] - xs[i]));
    if (j && !wire[u - 1]) go(u - 1, wy * (ys[j] - ys[j - 1]));
    if (j + 1 < ny && !wire[u + 1]) go(u + 1, wy * (ys[j + 1] - ys[j]));
    if (l < 3 && !via[l * N + c]) go(u + N, 700);
    if (l && !via[(l - 1) * N + c]) go(u - N, 700);
  }
  if (end < 0) return 0;
  *target = goal[end];
  if (nw) { int u = end; while (prev[u] >= 0) u = prev[u]; *source = from[u]; }
  vector<int> back;
  for (int u = end; u >= 0; u = prev[u]) back.push_back(u);
  if ((int)back.size() > maxpath) return 0;
  int n = 0;
  for (auto it = back.rbegin(); it != back.rend(); ++it, n++) { path[3 * n] = *it / N; path[3 * n + 1] = *it % N / ny; path[3 * n + 2] = *it % N % ny; }
  return n;
}
