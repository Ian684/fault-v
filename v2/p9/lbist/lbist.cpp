// Built-in self test and scan compression on a network of chains.py. The fault simulator and the SAT part are those of asic/h2d/atpg/atpg.cpp.
// lbist points   <net prefix> <cfg> <out> [patterns=] [control=] [observe=] [rounds=]   choose test points (needs <prefix>.cand)
// lbist selftest <net prefix> <cfg> <out> [patterns=] [seed=]          the on-chip generator and signature register, bit by bit, with fault simulation
// lbist sign     <net prefix> <cfg> <out> [patterns=] [seed=] faults=<file>   the exact signature of the good circuit and of each fault "site value"
// lbist compress <net prefix> <cfg> <out> [plain=1] [start=<.faults>] [budget=]   test cubes merged into patterns that the decompressor can produce
//                plain=1: the same generator without decompressor and compactor (uncompressed scan, the reference)
// A fault counts as detected only if a scan cell (selftest) or a compactor output (compress) differs with known values.
#define main atpg_main
#include "../../asic/h2d/atpg/atpg.cpp"
#undef main
#include <array>
#include <cmath>
#include <functional>

static int CH, CIN, COUT, WARM, LEN;  // chains, channels in and out, warm-up cycles, longest chain
static u64 POLY;
static vector<array<int, 3>> taps;
static vector<array<int, 4>> inj;
static vector<int> len, orig;
static vector<pair<int, int>> in_at, out_at;  // chain and position of input k and of observed net k
static vector<vector<int>> in_of;             // [chain][position] -> input
static chrono::steady_clock::time_point t0 = chrono::steady_clock::now();
static double sec() { return chrono::duration<double>(chrono::steady_clock::now()-t0).count(); }

static void index_net() {
    N = net.size(), S = site.size(), P = obs.size();
    inputs.clear(), is_obs.assign(N, 0), fo_at.assign(N+2, 0);
    for (int i = 0; i < N; i++) {
        if (net[i].t == FREE) inputs.push_back(i);
        if (arity(net[i].t) == 1) net[i].b = net[i].a;
        if (arity(net[i].t) && (net[i].a >= i || net[i].b >= i)) { cerr << "order\n"; exit(2); }
    }
    for (int o : obs) is_obs[o] = 1;
    for (int pass = 0; pass < 2; pass++) {
        if (pass) { for (int i = 0; i <= N; i++) fo_at[i+1] += fo_at[i]; fo.assign(fo_at[N+1], 0); }
        for (int i = 0; i < N; i++) for (int k = 0; k < arity(net[i].t); k++) {
            int a = k ? net[i].b : net[i].a;
            if (k && net[i].a == net[i].b) continue;
            if (!pass) fo_at[a+2]++; else fo[fo_at[a+1]++] = i;
        }
    }
}

static void load(const string& prefix, const string& cfg) {
    ifstream f(prefix+".net");
    f >> N >> S >> P;
    net.resize(N), site.resize(S), obs.resize(P);
    for (auto& n : net) f >> n.t >> n.a >> n.b;
    for (int& s : site) f >> s;
    for (int& o : obs) f >> o;
    if (!f) { cerr << "short file\n"; exit(2); }
    index_net();
    ifstream c(cfg);
    c >> CH >> CIN >> COUT >> WARM >> hex >> POLY >> dec;
    taps.resize(CH), inj.resize(CIN);
    for (auto& t : taps) c >> t[0] >> t[1] >> t[2];
    for (auto& t : inj) c >> t[0] >> t[1] >> t[2] >> t[3];
    ifstream m(prefix+".map");
    int chains;
    m >> chains;
    len.resize(chains);
    for (int& l : len) m >> l, LEN = max(LEN, l);
    in_at.resize(inputs.size()), out_at.resize(P), in_of.resize(chains);
    for (int k = 0; k < chains; k++) in_of[k].assign(len[k], -1);
    for (size_t k = 0; k < in_at.size(); k++) { m >> in_at[k].first >> in_at[k].second; in_of[in_at[k].first][in_at[k].second] = k; }
    for (auto& o : out_at) m >> o.first >> o.second;
    if (!c || !m) { cerr << "cfg or map\n"; exit(2); }
    ifstream g(prefix+".orig");
    for (int x; g >> x;) orig.push_back(x);
}

struct Faults {  // classes of equivalent faults, as in atpg.cpp
    vector<int> rep, user, fault, weight;
    vector<char> state;  // u open, d detected, r untestable, a aborted, e no channel data gives the cube, m always hidden by the compactor
    void build() {
        rep.assign(2*N, 0), user.assign(2*N, -1), fault.clear(), weight.clear();
        for (int i = N-1; i >= 0; i--) for (int v = 0; v < 2; v++) {
            int me = 2*i+v;
            rep[me] = me;
            if (is_obs[i] || fo_at[i+1]-fo_at[i] != 1) continue;
            int h = fo[fo_at[i]], t = net[h].t;
            if (t == BUF || (t == AND && !v) || (t == OR && v)) rep[me] = rep[2*h+v];
            if (t == NOT) rep[me] = rep[2*h+!v];
        }
        for (int s : site) for (int v = 0; v < 2; v++) {
            int& u = user[rep[2*s+v]];
            if (u < 0) u = fault.size(), fault.push_back(rep[2*s+v]), weight.push_back(0);
            weight[u]++;
        }
        state.assign(fault.size(), 'u');
    }
    char of(int k, int v) const { return state[user[rep[2*site[k]+v]]]; }
    size_t total(char c, bool old = false) const { size_t n = 0; for (int k = 0; k < S; k++) if (!old || orig[k]) n += (of(k, 0) == c)+(of(k, 1) == c); return n; }
    void write(const string& name) const { ofstream o(name); for (int k = 0; k < S; k++) o << of(k, 0) << of(k, 1) << "\n"; }
    void report(const char* what) const {
        size_t all = 2*S, d = total('d'), r = total('r');
        printf("%.1fs %s faults %zu detected %zu untestable %zu aborted %zu unencodable %zu hidden %zu open %zu coverage %.4f %%", sec(), what, all, d, r, total('a'), total('e'), total('m'), total('u'), 100.*d/all);
        if (!orig.empty()) { size_t old = 2*accumulate_orig(); printf(" | faults of H2D %zu detected %zu coverage %.4f %%", old, total('d', true), 100.*total('d', true)/old); }
        printf("\n");
        fflush(stdout);
    }
    static size_t accumulate_orig() { size_t n = 0; for (int x : orig) n += x; return n; }
};

static inline u64 step(u64 s) { return s << 1 ^ (s >> 63 ? POLY : 0); }
static inline u64 spread(u64 s) {
    u64 r = 0;
    for (int k = 0; k < CH; k++) r |= ((s >> taps[k][0] ^ s >> taps[k][1] ^ s >> taps[k][2]) & 1) << k;
    return r;
}

// What the chains put out in unload cycle t: the captured cells, and after the end of a short chain the bits of the load in progress
static u64 leaving(const vector<u64>& cells, const vector<u64>& stream, int t) {
    u64 o = cells[t];
    for (int k = 0; k < CH; k++) if (t >= len[k]) o |= (stream[t-len[k]] >> k & 1) << k;
    return o;
}
static vector<u64> captured(const Good& g, int lane, size_t& unknown) {  // per unload cycle, one bit per chain
    vector<u64> c(LEN);
    for (int p = 0; p < P; p++) {
        const W& w = g.v[obs[p]];
        auto [k, j] = out_at[p];
        c[len[k]-1-j] |= (w.one >> lane & 1) << k;
        unknown += !((w.one | w.zero) >> lane & 1);
    }
    return c;
}

struct Generator {  // 64 patterns per block from the on-chip generator; stream[64] is the first load of the next block
    u64 lfsr;
    vector<vector<u64>> stream;
    Generator(u64 seed) : lfsr(seed), stream(65, vector<u64>(LEN)) { shift(stream[64]); }
    void shift(vector<u64>& w) { for (u64& x : w) x = spread(lfsr), lfsr = step(lfsr); }
    void block(vector<u64>& in) {
        swap(stream[0], stream[64]);
        for (int n = 1; n <= 64; n++) shift(stream[n]);
        in.assign(inputs.size(), 0);
        for (int n = 0; n < 64; n++) for (int t = 0; t < LEN; t++) for (int k = 0; k < CH; k++) {
            int j = LEN-1-t;
            if (j < len[k]) in[in_of[k][j]] |= (stream[n][t] >> k & 1) << n;
        }
    }
};

static size_t drop(const Good& g, const Faults& f, vector<size_t>& todo, vector<char>& state, vector<unique_ptr<Faulty>>& sim, vector<int>* first = nullptr, int block = 0) {
    parallel(todo.size(), 64, [&](int w, size_t a, size_t b) {
        for (size_t k = a; k < b; k++) {
            int x = f.fault[todo[k]];
            if (sim[w]->run(g, x >> 1, x & 1, true)) { state[todo[k]] = 'd'; if (first) (*first)[todo[k]] = block; }
        }
    });
    size_t n = todo.size();
    todo.erase(remove_if(todo.begin(), todo.end(), [&](size_t i) { return state[i] != 'u'; }), todo.end());
    return n-todo.size();
}

static int selftest(long patterns, u64 seed, const string& out, const string& list) {
    Faults f;
    f.build();
    vector<unique_ptr<Faulty>> sim;
    for (int w = 0; w < T; w++) sim.emplace_back(new Faulty);
    vector<size_t> todo(f.fault.size());
    for (size_t i = 0; i < todo.size(); i++) todo[i] = i;
    vector<int> first(f.fault.size(), -1);
    vector<pair<int, int>> want;
    if (!list.empty()) { ifstream l(list); for (int a, b; l >> a >> b;) want.push_back({a, b}); }
    vector<u64> diff(want.size());
    vector<char> vague(want.size());
    Generator gen(seed);
    Good g;
    vector<u64> in;
    u64 misr = 0;
    size_t unknown = 0;
    for (long b = 0; b < (patterns+63)/64; b++) {
        gen.block(in);
        g.run(in);
        for (int n = 0; n < 64 && 64*b+n < patterns; n++) {
            vector<u64> c = captured(g, n, unknown);
            for (int t = 0; t < LEN; t++) misr = step(misr)^leaving(c, gen.stream[n+1], t);
            long done = 64*b+n+1;
            if (done >= 8 && !(done & (done-1))) {
                printf("SIGNATURE %ld %016lx\n", done, misr);
            }
        }
        if (!want.empty()) {
            parallel(want.size(), 1, [&](int w, size_t a, size_t) {
                auto [s, v] = want[a];
                sim[w]->run(g, site[s], v, false);
                if (!(v ? g.v[site[s]].zero : g.v[site[s]].one)) sim[w]->now++;  // not excited: run() returned before it marked anything
                vector<vector<u64>> d(64, vector<u64>(LEN));
                u64 any = 0;
                for (int p = 0; p < P; p++) if (sim[w]->stamp[obs[p]] == sim[w]->now) {
                    const W& x = g.v[obs[p]], & y = sim[w]->v[obs[p]];
                    u64 e = (x.one & y.zero) | (x.zero & y.one);
                    vague[a] |= (y.one | y.zero) != ~0ull;
                    any |= e;
                    auto [k, j] = out_at[p];
                    for (; e; e &= e-1) d[__builtin_ctzll(e)][len[k]-1-j] |= 1ull << k;
                }
                for (int n = 0; n < 64 && 64*b+n < patterns; n++) for (int t = 0; t < LEN; t++) diff[a] = step(diff[a])^d[n][t];
            });
        } else drop(g, f, todo, f.state, sim, &first, b);
        if (want.empty() && !((b+1) & b)) { printf("%ld patterns: ", 64*(b+1)); f.report("SELFTEST"); }
    }
    if (unknown) { printf("UNKNOWN values reached %zu scan cells\n", unknown); return 3; }
    printf("GOOD %ld %016lx\n", patterns, misr);
    for (size_t a = 0; a < want.size(); a++) printf("FAULT %d %d %016lx %s\n", want[a].first, want[a].second, misr^diff[a], vague[a] ? "vague" : diff[a] ? "found" : "same");
    if (want.empty()) {
        f.write(out+".faults");
        ofstream o(out+".first");  // block of 64 patterns that finds each fault
        for (int k = 0; k < S; k++) o << first[f.user[f.rep[2*site[k]]]] << " " << first[f.user[f.rep[2*site[k]+1]]] << "\n";
        f.report("SELFTEST END");
    }
    return 0;
}

// ---- test points: signal probabilities and observabilities (COP), cost = expected log2 of the missing detection probability ----
static vector<char> ctl, see;  // points of this round: ctl 1 OR, 2 AND; see 1 observed
struct Cop {
    vector<float> p1, p0, o, r1, r0;
    Cop() : p1(N), p0(N), o(N), r1(N), r0(N) {}
    static inline float cost(float pd, float pats) { return min(40.f, log2f(1+1/(pats*pd+1e-30f))); }
    float side(int e, int i) const { const Node& n = net[e]; if (n.t == NOT || n.t == BUF || n.a == n.b) return 1; int x = n.a == i ? n.b : n.a; return n.t == AND ? p1[x] : p0[x]; }
    double run(const Faults& f, const vector<size_t>& open, float pats, int c = -1, int type = 0) {
        for (int i = 0; i < N; i++) {
            const Node& n = net[i];
            float a, b;
            switch (n.t) {
            case FREE: a = b = .5f; break;
            case UNKNOWN: a = b = 0; break;
            case ZERO: a = 0, b = 1; break;
            case ONE: a = 1, b = 0; break;
            case AND: if (n.a != n.b) { a = p1[n.a]*p1[n.b], b = p0[n.a]+p0[n.b]-p0[n.a]*p0[n.b]; break; } a = p1[n.a], b = p0[n.a]; break;
            case OR: if (n.a != n.b) { b = p0[n.a]*p0[n.b], a = p1[n.a]+p1[n.b]-p1[n.a]*p1[n.b]; break; } a = p1[n.a], b = p0[n.a]; break;
            case NOT: a = p0[n.a], b = p1[n.a]; break;
            default: a = p1[n.a], b = p0[n.a];
            }
            int k = ctl[i] ? ctl[i] : i == c && type < 3 ? type : 0;
            if (k) { r1[i] = a, r0[i] = b; if (k == 1) a = .5f+.5f*a, b *= .5f; else b = .5f+.5f*b, a *= .5f; }
            p1[i] = a, p0[i] = b;
        }
        for (int i = N-1; i >= 0; i--) {
            float x = is_obs[i];
            for (int e = fo_at[i]; e < fo_at[i+1]; e++) { float y = o[fo[e]]*side(fo[e], i); x += y-x*y; }
            if (ctl[i] || (i == c && type < 3)) x *= .5f;
            if (see[i] || (i == c && type == 3)) x = 1;
            o[i] = x;
        }
        double sum = 0;
        for (size_t k : open) {
            int s = f.fault[k] >> 1;
            bool pre = ctl[s] || (s == c && type < 3);
            float good = f.fault[k] & 1 ? (pre ? r0[s] : p0[s]) : (pre ? r1[s] : p1[s]);
            sum += f.weight[k]*cost(good*o[s], pats);
        }
        return sum;
    }
    // first-order gain of every point, in logarithms of the probabilities (after run())
    void gains(const Faults& f, const vector<size_t>& open, float pats, vector<array<float, 4>>& gain) {
        vector<float> ao(N), a1(N), a0(N);
        for (size_t k : open) {
            int s = f.fault[k] >> 1;
            float good = f.fault[k] & 1 ? (ctl[s] ? r0[s] : p0[s]) : (ctl[s] ? r1[s] : p1[s]), g = f.weight[k]/(1+pats*good*o[s]);
            ao[s] += g;
            (f.fault[k] & 1 ? a0 : a1)[s] += g;
        }
        for (int i = 0; i < N; i++) if (ao[i] > 0 && !see[i]) {
            float sum = is_obs[i] ? 1 : 0;
            for (int e = fo_at[i]; e < fo_at[i+1]; e++) sum += o[fo[e]]*side(fo[e], i);
            if (sum <= 0) continue;
            for (int e = fo_at[i]; e < fo_at[i+1]; e++) {
                int h = fo[e];
                const Node& n = net[h];
                float share = ao[i]*o[h]*side(h, i)/sum;
                ao[h] += share;
                if ((n.t == AND || n.t == OR) && n.a != n.b) (n.t == AND ? a1 : a0)[n.a == i ? n.b : n.a] += share;
            }
        }
        for (int i = N-1; i >= 0; i--) {
            const Node& n = net[i];
            float x1 = a1[i], x0 = a0[i];
            gain[i] = {0, 0, 0, 0};
            float u1 = ctl[i] ? r1[i] : p1[i], u0 = ctl[i] ? r0[i] : p0[i];
            if (!ctl[i] && u1+u0 > 0) {
                float up1 = log2f((.5f+.5f*u1)/max(u1, 1e-12f)), up0 = log2f((.5f+.5f*u0)/max(u0, 1e-12f));
                gain[i][1] = x1*up1-x0-ao[i], gain[i][2] = x0*up0-x1-ao[i];
            }
            gain[i][3] = see[i] ? 0 : ao[i]*log2f(1/max(o[i], 1e-12f));
            if (n.t == NOT) a1[n.a] += x0, a0[n.a] += x1;
            else if (n.t == BUF || ((n.t == AND || n.t == OR) && n.a == n.b)) a1[n.a] += x1, a0[n.a] += x0;
            else if (n.t == AND) { a1[n.a] += x1, a1[n.b] += x1; float s = p0[n.a]+p0[n.b]; if (s > 0) a0[n.a] += x0*p0[n.a]/s, a0[n.b] += x0*p0[n.b]/s; }
            else if (n.t == OR) { a0[n.a] += x0, a0[n.b] += x0; float s = p1[n.a]+p1[n.b]; if (s > 0) a1[n.a] += x1*p1[n.a]/s, a1[n.b] += x1*p1[n.b]/s; }
        }
    }
};

static int points(const string& prefix, const string& out, long patterns, int want_ctl, int want_see, int rounds) {
    vector<int> cand, back(N);
    vector<char> has(N);  // points that a node has already: 1 control, 2 observed
    ifstream c(prefix+".cand");
    for (int x; c >> x;) cand.push_back(x);
    for (int i = 0; i < N; i++) back[i] = i;
    ofstream o(out+".points");
    mt19937_64 rng(1);
    int have_ctl = 0, have_see = 0;
    for (int r = 0; r <= rounds; r++) {
        Faults f;
        f.build();
        vector<unique_ptr<Faulty>> sim;
        for (int w = 0; w < T; w++) sim.emplace_back(new Faulty);
        vector<size_t> todo(f.fault.size());
        for (size_t i = 0; i < todo.size(); i++) todo[i] = i;
        Good g;
        vector<u64> in(inputs.size());
        for (long b = 0; b < patterns/64; b++) { for (u64& x : in) x = rng(); g.run(in); drop(g, f, todo, f.state, sim); }
        printf("%.1fs round %d: control %d observe %d, %ld patterns detect %zu of %d (%.2f %%)\n", sec(), r, have_ctl, have_see, patterns, f.total('d'), 2*S, 100.*f.total('d')/(2*S));
        fflush(stdout);
        if (r == rounds) break;
        ctl.assign(N, 0), see.assign(N, 0);
        vector<unique_ptr<Cop>> cop;
        for (int w = 0; w < T; w++) cop.emplace_back(new Cop);
        vector<array<float, 4>> gain(N);
        int goal_ctl = want_ctl*(r+1)/rounds, goal_see = want_see*(r+1)/rounds;
        while (have_ctl < goal_ctl || have_see < goal_see) {
            double base = cop[0]->run(f, todo, patterns);
            cop[0]->gains(f, todo, patterns, gain);
            vector<pair<float, pair<int, int>>> list;
            for (int x : cand) for (int k = 1; k < 4; k++) if (gain[x][k] > 0 && !(has[back[x]] & (k < 3 ? 1 : 2)) && (k < 3 ? have_ctl < goal_ctl : have_see < goal_see)) list.push_back({gain[x][k], {x, k}});
            size_t top = min<size_t>(list.size(), 16*T);
            partial_sort(list.begin(), list.begin()+top, list.end(), greater<>());
            parallel(top, 1, [&](int w, size_t a, size_t) { list[a].first = base-cop[w]->run(f, todo, patterns, list[a].second.first, list[a].second.second); });
            sort(list.begin(), list.begin()+top, greater<>());
            if (!top || list[0].first <= 0) { printf("no further gain\n"); goal_ctl = have_ctl, goal_see = have_see; break; }
            int taken = 0;
            for (size_t a = 0; a < top && taken < 4 && list[a].first > .6f*list[0].first; a++) {
                auto [x, k] = list[a].second;
                if (ctl[x] || see[x] || !(k < 3 ? have_ctl < goal_ctl : have_see < goal_see)) continue;
                (k < 3 ? ctl : see)[x] = k < 3 ? k : 1;
                (k < 3 ? have_ctl : have_see)++;
                has[back[x]] |= k < 3 ? 1 : 2;
                o << (k == 1 ? "or " : k == 2 ? "and " : "observe ") << back[x] << "\n";
                taken++;
            }
        }
        // put the points of this round into the network: control = a gate with a free input behind the node, observe = one more observed node
        vector<Node> m;
        vector<int> stem(N), out_of(N), from;
        for (int i = 0; i < N; i++) {
            Node n = net[i];
            if (arity(n.t)) n.a = out_of[n.a], n.b = arity(n.t) > 1 ? out_of[n.b] : n.a;
            stem[i] = out_of[i] = m.size();
            m.push_back(n), from.push_back(back[i]);
            if (ctl[i]) { int x = m.size(); m.push_back({FREE, 0, 0}); out_of[i] = m.size(); m.push_back({ctl[i] == 1 ? OR : AND, stem[i], x}); from.push_back(-1), from.push_back(-1); }
        }
        for (int& s : site) s = stem[s];
        for (int& x : obs) x = stem[x];
        for (int& x : cand) x = stem[x];
        for (int i = 0; i < N; i++) if (see[i]) { obs.push_back(m.size()); m.push_back({BUF, stem[i], stem[i]}); from.push_back(-1); }
        net = m, back = from;
        index_net();
    }
    return 0;
}

// ---- compressed patterns ----
struct Hidden : Faulty {  // detection behind the space compactor: outputs of one group in one unload cycle are XORed
    vector<u64> odd, dim;
    vector<int> used, slot;
    vector<char> on;
    Hidden(bool plain) : slot(N, -1) {
        for (int p = 0; p < P; p++) { auto [k, j] = out_at[p]; slot[obs[p]] = plain ? p : (len[k]-1-j)*COUT+k%COUT; }
        size_t n = plain ? P : (size_t)LEN*COUT;
        odd.resize(n), dim.resize(n), on.resize(n);
    }
    u64 look(const Good& g, int s, int value) {
        if (!(value ? g.v[s].zero : g.v[s].one)) return 0;
        now++;
        used.clear();
        auto note = [&](int i, W r) {
            int q = slot[i];
            if (!on[q]) on[q] = 1, used.push_back(q), odd[q] = dim[q] = 0;
            odd[q] ^= (g.v[i].one & r.zero) | (g.v[i].zero & r.one);
            dim[q] |= ~(r.one | r.zero);
        };
        v[s] = value ? W{~0ull, 0} : W{0, ~0ull};
        stamp[s] = now;
        if (is_obs[s]) note(s, v[s]);
        for (int e = fo_at[s]; e < fo_at[s+1]; e++) push(fo[e]);
        for (int i; (i = pop()) >= 0;) {
            const Node& n = net[i];
            W a = stamp[n.a] == now ? v[n.a] : g.v[n.a], b = stamp[n.b] == now ? v[n.b] : g.v[n.b], r = eval(n.t, a, b);
            if (r == g.v[i]) continue;
            v[i] = r;
            stamp[i] = now;
            if (is_obs[i]) note(i, r);
            for (int e = fo_at[i]; e < fo_at[i+1]; e++) push(fo[e]);
        }
        u64 det = 0;
        for (int q : used) det |= odd[q] & ~dim[q], on[q] = 0;
        return det;
    }
};

typedef vector<pair<int, char>> Cube;  // input and value
struct Justify {  // the inputs that a detection needs: walks back from one output through the values of one pattern, good and faulty apart
    vector<int> mark, heap;
    vector<char> need;
    int now = 0;
    Justify() : mark(N), need(N) {}
    Cube run(const Good& g, const Faulty& f, int s, int value, int root, int lane, const Cop& cop) {
        now++;
        heap.clear();
        Cube cube;
        auto val = [&](int i, bool bad) {
            if (bad && i == s) return value;
            const W& w = bad && f.stamp[i] == f.now ? f.v[i] : g.v[i];
            return w.one >> lane & 1 ? 1 : w.zero >> lane & 1 ? 0 : 2;
        };
        auto want = [&](int i, int bits) {
            if (mark[i] != now) mark[i] = now, need[i] = 0, heap.push_back(i), push_heap(heap.begin(), heap.end());
            need[i] |= bits;
        };
        want(root, 3);
        while (!heap.empty()) {
            pop_heap(heap.begin(), heap.end());
            int i = heap.back(), chosen = -1;
            heap.pop_back();
            const Node& n = net[i];
            if (n.t == FREE) { if (need[i] & 1 || i != s) cube.push_back({i, (char)val(i, false)}); continue; }
            if (arity(n.t) == 0) continue;
            for (int bad = 0; bad < 2; bad++) {
                if (!(need[i] >> bad & 1) || (bad && i == s)) continue;
                if (arity(n.t) == 1 || n.a == n.b) { want(n.a, 1 << bad); continue; }
                int ctrl = n.t == OR;  // the value that decides the gate alone
                if (val(i, bad) != ctrl) { want(n.a, 1 << bad), want(n.b, 1 << bad); continue; }
                bool a = val(n.a, bad) == ctrl, b = val(n.b, bad) == ctrl;
                int x = a ? n.a : n.b;
                if (a && b) {
                    auto have = [&](int k) { return mark[k] == now && (need[k] >> bad & 1); };
                    if (chosen >= 0) x = chosen;
                    else if (have(n.a) != have(n.b)) x = have(n.a) ? n.a : n.b;
                    else if (!bad && (need[i] & 2) && (val(n.a, true) == ctrl) != (val(n.b, true) == ctrl)) x = val(n.a, true) == ctrl ? n.a : n.b;
                    else x = (ctrl ? cop.p1[n.a] >= cop.p1[n.b] : cop.p0[n.a] >= cop.p0[n.b]) ? n.a : n.b;
                }
                if (!bad) chosen = x;
                want(x, 1 << bad);
            }
        }
        return cube;
    }
};

struct Linear {  // equations over the channel bits of one pattern
    int words, n = 0;
    vector<u64> row, e;
    vector<int> pivot;
    vector<char> rhs;
    Linear(int vars) : words((vars+63)/64), e(words) {}
    bool add(const u64* x, bool v) {
        copy(x, x+words, e.begin());
        for (int i = 0; i < n; i++) if (e[pivot[i] >> 6] >> (pivot[i] & 63) & 1) { for (int k = 0; k < words; k++) e[k] ^= row[i*words+k]; v ^= rhs[i]; }
        for (int k = 0; k < words; k++) if (e[k]) {
            if ((int)row.size() < (n+1)*words) row.resize((n+64)*words), pivot.resize(n+64), rhs.resize(n+64);
            copy(e.begin(), e.end(), row.begin()+n*words);
            pivot[n] = k << 6 | __builtin_ctzll(e[k]), rhs[n] = v, n++;
            return true;
        }
        return !v;
    }
    void solve(vector<u64>& x) {  // x holds random bits; the pivots are set so that all equations hold
        for (int i = n-1; i >= 0; i--) {
            u64& w = x[pivot[i] >> 6];
            u64 bit = 1ull << (pivot[i] & 63), s = 0;
            w &= ~bit;
            for (int k = 0; k < words; k++) s ^= row[i*words+k] & x[k];
            if ((__builtin_popcountll(s) & 1) ^ rhs[i]) w |= bit;
        }
    }
};

static int compress(const string& out, bool plain, const string& start, long budget, long seed) {
    Faults f;
    f.build();
    size_t F = f.fault.size(), cells = inputs.size();
    if (!start.empty()) {  // faults that the self test has found already
        ifstream l(start);
        string x;
        for (int k = 0; k < S && l >> x; k++) for (int v = 0; v < 2; v++) if (x[v] == 'd') f.state[f.user[f.rep[2*site[k]+v]]] = 'd';
        f.report("START");
    }
    int cycles = WARM+LEN, vars = CIN*cycles, words = plain ? (cells+63)/64 : (vars+63)/64;
    vector<u64> expr(plain ? 0 : cells*words);
    if (!plain) {  // every scan cell as a linear function of the channel bits; bit c of cycle t is variable t*CIN+c
        vector<vector<u64>> s(64, vector<u64>(words));
        for (int t = 0; t < cycles; t++) {
            for (int k = 0; k < CH; k++) if (int j = cycles-1-t; j < len[k]) for (int a : taps[k]) for (int w = 0; w < words; w++) expr[in_of[k][j]*(size_t)words+w] ^= s[a][w];
            vector<vector<u64>> n(64, vector<u64>(words));
            for (int i = 0; i < 64; i++) for (int w = 0; w < words; w++) n[i][w] = (i ? s[i-1][w] : 0)^(POLY >> i & 1 ? s[63][w] : 0);
            for (int c = 0; c < CIN; c++) for (int b : inj[c]) n[b][(t*CIN+c) >> 6] ^= 1ull << ((t*CIN+c) & 63);
            s = n;
        }
    }
    auto expand = [&](const vector<vector<u64>>& data, vector<u64>& in) {  // channel data of up to 64 patterns to scan cells
        in.assign(cells, 0);
        parallel(cells, 256, [&](int, size_t a, size_t b) {
            for (size_t k = a; k < b; k++) for (size_t n = 0; n < data.size(); n++) {
                u64 x = 0;
                if (plain) x = data[n][k >> 6] >> (k & 63);
                else { for (int w = 0; w < words; w++) x ^= expr[k*words+w] & data[n][w]; x = __builtin_popcountll(x); }
                in[k] |= (x & 1) << n;
            }
        });
    };
    vector<int> number(N, -1);
    for (size_t k = 0; k < cells; k++) number[inputs[k]] = k;
    vector<unique_ptr<Hidden>> sim;
    vector<unique_ptr<Sat>> sat;
    vector<unique_ptr<Justify>> back;
    vector<unique_ptr<Faulty>> open_sim;
    vector<Good> good(T);
    for (int w = 0; w < T; w++) sim.emplace_back(new Hidden(plain)), sat.emplace_back(new Sat), back.emplace_back(new Justify), open_sim.emplace_back(new Faulty);
    ctl.assign(N, 0), see.assign(N, 0);
    Cop cop;
    cop.run(f, {}, 1);
    struct Item { size_t fault; Cube cube; };
    vector<Item> pool;
    vector<size_t> todo;
    vector<char> in_pool(F), tries(F), hard(F);
    for (size_t i = 0; i < F; i++) if (f.state[i] == 'u') todo.push_back(i);
    mt19937_64 rng(seed);
    vector<vector<u64>> kept;
    size_t made = 0, cubes = 0, bits = 0, largest = 0;
    Good g;
    auto simulate = [&](const vector<vector<u64>>& data, vector<size_t>& list, function<void(size_t, u64)> hit) {
        vector<u64> in;
        expand(data, in);
        g.run(in);
        u64 lanes = data.size() < 64 ? (1ull << data.size())-1 : ~0ull;
        parallel(list.size(), 64, [&](int w, size_t a, size_t b) {
            for (size_t k = a; k < b; k++) { int x = f.fault[list[k]]; if (u64 d = sim[w]->look(g, x >> 1, x & 1) & lanes) hit(list[k], d); }
        });
    };
    for (int round = 0; !todo.empty(); round++) {
        // new cubes for faults that have none
        size_t room = 400*T > (int)pool.size() ? 400*T-pool.size() : 0;
        vector<size_t> pick;
        shuffle(todo.begin(), todo.end(), rng);
        for (size_t i : todo) if (!in_pool[i] && pick.size() < room) pick.push_back(i);
        vector<Cube> cube(pick.size());
        u64 base = rng();
        parallel(pick.size(), 64, [&](int w, size_t a, size_t b) {
            vector<u64> in(cells);
            mt19937_64 r(base+a);
            for (u64& x : in) x = r();
            vector<char> one;
            u64 ok = 0;
            for (size_t k = a; k < b; k++) {
                int x = f.fault[pick[k]], ans = 2;
                for (size_t most : {(size_t)4, (size_t)-1}) if ((ans = sat[w]->solve(x >> 1, x & 1, most, budget*(hard[pick[k]] ? 50 : 1), one, r)) != 2) break;
                if (ans == 1) { ok |= 1ull << (k-a); for (size_t c = 0; c < cells; c++) in[c] = (in[c] & ~(1ull << (k-a))) | (u64)one[c] << (k-a); }
                else if (ans == 0) f.state[pick[k]] = 'r';
                else if (hard[pick[k]]++) f.state[pick[k]] = 'a';
            }
            if (!ok) return;
            good[w].run(in);
            for (size_t k = a; k < b; k++) if (ok >> (k-a) & 1) {
                int x = f.fault[pick[k]], lane = k-a, looked = 0;
                Faulty& y = *open_sim[w];
                y.run(good[w], x >> 1, x & 1, false);
                Cube best;
                for (int p : obs) if (y.stamp[p] == y.now && looked < 8) {
                    const W& u = good[w].v[p], & v = y.v[p];
                    if (!(((u.one & v.zero) | (u.zero & v.one)) >> lane & 1)) continue;
                    looked++;
                    Cube c = back[w]->run(good[w], y, x >> 1, x & 1, p, lane, cop);
                    if (best.empty() || c.size() < best.size()) best = c;
                }
                for (auto& c : best) c.first = number[c.first];
                cube[k] = best;
            }
        });
        for (size_t k = 0; k < pick.size(); k++) if (!cube[k].empty()) {
            in_pool[pick[k]] = 1, cubes++, bits += cube[k].size(), largest = max(largest, cube[k].size());
            pool.push_back({pick[k], cube[k]});
        }
        stable_sort(pool.begin(), pool.end(), [](const Item& a, const Item& b) { return a.cube.size() > b.cube.size(); });
        // merge: every thread fills patterns from its share of the pool, largest cubes first
        int each = max(1, 64/T);
        vector<vector<vector<u64>>> part(T);
        vector<char> gone(pool.size());
        vector<vector<size_t>> placed(T);
        parallel(T, 1, [&](int, size_t t, size_t) {
            mt19937_64 r(base^(t+77));
            for (int q = 0; q < each; q++) {
                Linear sys(vars);
                vector<char> fix(plain ? cells : 0, 2);
                int in = 0;
                for (size_t k = t; k < pool.size(); k += T) {
                    if (gone[k]) continue;
                    bool fits = true;
                    if (plain) {
                        for (auto& c : pool[k].cube) fits &= fix[c.first] == 2 || fix[c.first] == c.second;
                        if (fits) for (auto& c : pool[k].cube) fix[c.first] = c.second;
                    } else {
                        int mark = sys.n;
                        for (auto& c : pool[k].cube) if (!sys.add(&expr[c.first*(size_t)words], c.second)) { fits = false; break; }
                        if (!fits) { sys.n = mark; if (!mark) gone[k] = 2; }
                    }
                    if (fits) gone[k] = 1, in++;
                }
                if (!in) break;
                vector<u64> x(words);
                for (u64& w : x) w = r();
                if (plain) { for (size_t c = 0; c < cells; c++) if (fix[c] != 2) x[c >> 6] = (x[c >> 6] & ~(1ull << (c & 63))) | (u64)fix[c] << (c & 63); }
                else { if (vars & 63) x.back() &= (1ull << (vars & 63))-1; sys.solve(x); }
                part[t].push_back(x);
            }
        });
        vector<vector<u64>> data;
        for (auto& p : part) for (auto& x : p) data.push_back(x);
        for (size_t a = 0; a < data.size(); a += 64) {
            vector<vector<u64>> some(data.begin()+a, data.begin()+min(data.size(), a+64));
            atomic<u64> useful{0};
            simulate(some, todo, [&](size_t i, u64 d) { f.state[i] = 'd'; useful |= d & -d; });
            todo.erase(remove_if(todo.begin(), todo.end(), [&](size_t i) { return f.state[i] != 'u'; }), todo.end());
            for (size_t k = 0; k < some.size(); k++) if (useful >> k & 1) kept.push_back(some[k]);
        }
        made += data.size();
        vector<Item> rest;
        for (size_t k = 0; k < pool.size(); k++) {
            size_t i = pool[k].fault;
            if (f.state[i] != 'u') continue;
            if (!gone[k]) { rest.push_back(move(pool[k])); continue; }
            in_pool[i] = 0;  // placed but hidden, or impossible for the decompressor: another cube and another fill next time
            if (++tries[i] >= 12) f.state[i] = gone[k] == 2 ? 'e' : 'm';
        }
        pool = move(rest);
        todo.erase(remove_if(todo.begin(), todo.end(), [&](size_t i) { return f.state[i] != 'u'; }), todo.end());
        if (round % 8 == 0 || todo.empty()) { printf("%.1fs round %d: patterns %zu, open classes %zu, pool %zu, cubes %zu of %.1f bits on average, largest %zu\n", sec(), round, made, todo.size(), pool.size(), cubes, cubes ? (double)bits/cubes : 0., largest); fflush(stdout); }
    }
    // backwards through the patterns: one stays only if it finds a fault that no later one finds
    vector<char> want(F);
    vector<size_t> open;
    for (size_t i = 0; i < F; i++) if (f.state[i] == 'd') open.push_back(i);
    if (!start.empty()) {  // only what the self test missed
        Faults s;
        s.build();
        ifstream l(start);
        string x;
        for (int k = 0; k < S && l >> x; k++) for (int v = 0; v < 2; v++) if (x[v] == 'd') want[f.user[f.rep[2*site[k]+v]]] = 1;
        open.erase(remove_if(open.begin(), open.end(), [&](size_t i) { return want[i]; }), open.end());
    }
    vector<size_t> aim = open;
    reverse(kept.begin(), kept.end());
    vector<vector<u64>> last;
    for (size_t a = 0; a < kept.size() && !open.empty(); a += 64) {
        vector<vector<u64>> some(kept.begin()+a, kept.begin()+min(kept.size(), a+64));
        atomic<u64> useful{0};
        simulate(some, open, [&](size_t i, u64 d) { want[i] = 1; useful |= d & -d; });
        open.erase(remove_if(open.begin(), open.end(), [&](size_t i) { return want[i]; }), open.end());
        for (size_t k = 0; k < some.size(); k++) if (useful >> k & 1) last.push_back(some[k]);
    }
    // from zero with the patterns that are left; every detected fault must be found again
    vector<char> again(F);
    size_t lost = 0, extra = 0, unknown = 0;
    vector<size_t> all(F);
    for (size_t i = 0; i < F; i++) all[i] = i;
    vector<vector<u64>> reply;
    for (size_t a = 0; a < last.size(); a += 64) {
        vector<vector<u64>> some(last.begin()+a, last.begin()+min(last.size(), a+64));
        simulate(some, all, [&](size_t i, u64) { again[i] = 1; });
        if (!plain) for (size_t n = 0; n < some.size(); n++) reply.push_back(captured(g, n, unknown));
    }
    for (size_t i : aim) lost += !again[i];
    for (size_t i = 0; i < F; i++) {
        extra += f.state[i] == 'r' && again[i];
        if (f.state[i] != 'd' && f.state[i] != 'r' && again[i]) f.state[i] = 'd';
    }
    printf("%.1fs patterns kept %zu of %zu; simulated again: %zu lost, %zu untestable faults detected, %zu unknown values\n", sec(), last.size(), made, lost, extra, unknown);
    if (lost || extra || unknown) return 4;
    f.report(plain ? "PLAIN" : "COMPRESSED");
    f.write(out+".faults");
    size_t in_bits = plain ? last.size()*cells : last.size()*vars, out_bits = plain ? last.size()*cells : last.size()*COUT*LEN;
    printf("VOLUME patterns %zu stimulus %zu response %zu total %zu bits, %zu shift cycles\n", last.size(), in_bits, out_bits, in_bits+out_bits, last.size()*(plain ? LEN : cycles));
    if (!plain) {  // replay file: per pattern the channel inputs of every cycle and what the compactor shows while the next pattern goes in
        ofstream o(out+".vec");
        o << last.size() << " " << cycles << " " << LEN << "\n" << hex;
        for (size_t n = 0; n < last.size(); n++) {
            vector<u64> s(cycles);
            if (n+1 < last.size()) { u64 q = 0; for (int t = 0; t < cycles; t++) { s[t] = spread(q); q = step(q); for (int c = 0; c < CIN; c++) if (last[n+1][(t*CIN+c) >> 6] >> ((t*CIN+c) & 63) & 1) for (int b : inj[c]) q ^= 1ull << b; } }
            for (int t = 0; t < cycles; t++) { int x = 0; for (int c = 0; c < CIN; c++) x |= (last[n][(t*CIN+c) >> 6] >> ((t*CIN+c) & 63) & 1) << c; o << x; }
            o << " ";
            for (int t = 0; t < LEN; t++) { u64 x = leaving(reply[n], s, t); int y = 0; for (int k = 0; k < CH; k++) y ^= (x >> k & 1) << k%COUT; o << y; }
            o << "\n";
        }
    }
    return 0;
}

int main(int argc, char** argv) {
    if (argc < 5) { cerr << "see the first lines of lbist.cpp\n"; return 2; }
    string mode = argv[1], prefix = argv[2], out = argv[4];
    long patterns = 65536, control = 128, observe = 256, rounds = 8, plain = 0, budget = 2000, seed = 1;
    u64 start_state = 0x9e3779b97f4a7c15;
    string start, faults;
    T = 15;
    for (int i = 5; i < argc; i++) {
        string a = argv[i], k = a.substr(0, a.find('=')), v = a.substr(a.find('=')+1);
        if (k == "patterns") patterns = stol(v); else if (k == "control") control = stol(v); else if (k == "observe") observe = stol(v);
        else if (k == "rounds") rounds = stol(v); else if (k == "plain") plain = stol(v); else if (k == "budget") budget = stol(v); else if (k == "seed") seed = stol(v);
        else if (k == "state") start_state = stoull(v, nullptr, 16); else if (k == "start") start = v; else if (k == "faults") faults = v; else if (k == "threads") T = stoi(v);
        else { cerr << "unknown " << a << "\n"; return 2; }
    }
    load(prefix, argv[3]);
    printf("nodes %d sites %d inputs %zu observed %d chains %zu longest %d\n", N, S, inputs.size(), P, len.size(), LEN);
    if (mode == "points") return points(prefix, out, patterns, control, observe, rounds);
    if ((int)len.size() != CH) { cerr << "chains\n"; return 2; }
    if (mode == "selftest") return selftest(patterns, start_state, out, "");
    if (mode == "sign") return selftest(patterns, start_state, out, faults);
    if (mode == "compress") return compress(out, plain, start, budget, seed);
    return 2;
}
