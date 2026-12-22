// Stuck-at test generation on a gate network of net.py: random patterns with fault simulation, then SAT (MiniSat) for every fault left.
// atpg <net> <out prefix> [seed=1] [random=<64-pattern blocks>] [budget=<conflicts>] [threads=<n>] [brute=1] [sample=<n>]
// Values are three-valued (unknown inputs), in simulation as two words per node and in SAT as two literals per node. A fault counts as
// detected only by simulating a stored pattern, as untestable only by an unsatisfiable formula over all observed outputs it can reach, and
// as aborted when the conflict budget runs out (budget=0: random patterns only). The stored patterns are simulated again from zero at the end.
// brute=1 (small nets, for the self test): classify by trying every input value instead.
// sample=n: also writes <prefix>.sample, for n random sites: site number, stuck value and the detection word of the first 64 stored patterns.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <memory>
#include <mutex>
#include <random>
#include <string>
#include <thread>
#include <vector>
#include "minisat/core/Solver.h"
using namespace std;
typedef uint64_t u64;
enum { FREE, UNKNOWN, ZERO, ONE, AND, OR, NOT, BUF };
struct Node { int t, a, b; };
struct W { u64 one, zero; bool operator==(const W& o) const { return one == o.one && zero == o.zero; } };
static int N, S, P, T = 4;
static vector<Node> net;
static vector<int> site, obs, inputs, fo_at, fo;
static vector<char> is_obs;

static inline W eval(int t, W a, W b) {
    switch (t) {
    case AND: return {a.one & b.one, a.zero | b.zero};
    case OR: return {a.one | b.one, a.zero & b.zero};
    case NOT: return {a.zero, a.one};
    default: return a;
    }
}
static inline int arity(int t) { return t < AND ? 0 : t < NOT ? 2 : 1; }

template <class F> static void parallel(size_t n, size_t grain, F f) {
    atomic<size_t> next{0};
    vector<thread> pool;
    for (int w = 0; w < T; w++) pool.emplace_back([&, w] { for (size_t i; (i = next.fetch_add(grain)) < n;) f(w, i, min(n, i+grain)); });
    for (auto& t : pool) t.join();
}

struct Good {  // the fault-free values of 64 patterns
    vector<W> v;
    void run(const vector<u64>& in) {
        v.resize(N);
        size_t k = 0;
        for (int i = 0; i < N; i++) {
            const Node& n = net[i];
            v[i] = n.t == FREE ? W{in[k], ~in[k]} : n.t == UNKNOWN ? W{0, 0} : n.t == ZERO ? W{0, ~0ull} : n.t == ONE ? W{~0ull, 0} : eval(n.t, v[n.a], v[n.b]);
            k += n.t == FREE;
        }
    }
};

struct Faulty {  // event-driven simulation of one fault over 64 patterns; nodes are visited in index order (fanins come first)
    vector<W> v;
    vector<int> stamp;
    vector<u64> l0, l1, l2;
    int now = 0;
    Faulty() : v(N), stamp(N, 0), l0(N/64+1), l1(N/4096+1), l2(N/262144+1) {}
    void push(int i) { l0[i >> 6] |= 1ull << (i & 63); l1[i >> 12] |= 1ull << (i >> 6 & 63); l2[i >> 18] |= 1ull << (i >> 12 & 63); }
    int pop() {
        for (size_t k = 0; k < l2.size(); k++) if (l2[k]) {
            int j = k << 6 | __builtin_ctzll(l2[k]), m = j << 6 | __builtin_ctzll(l1[j]), i = m << 6 | __builtin_ctzll(l0[m]);
            if (!(l0[m] &= l0[m]-1) && !(l1[j] &= l1[j]-1)) l2[k] &= l2[k]-1;
            return i;
        }
        return -1;
    }
    u64 run(const Good& g, int s, int value, bool first) {  // patterns that detect it; first: any one block of outputs is enough
        if (!(value ? g.v[s].zero : g.v[s].one)) return 0;
        now++;
        v[s] = value ? W{~0ull, 0} : W{0, ~0ull};
        stamp[s] = now;
        u64 det = is_obs[s] ? (value ? g.v[s].zero : g.v[s].one) : 0;
        for (int e = fo_at[s]; e < fo_at[s+1]; e++) push(fo[e]);
        for (int i; (i = pop()) >= 0;) {
            if (first && det) continue;  // only empties the queue
            const Node& n = net[i];
            W a = stamp[n.a] == now ? v[n.a] : g.v[n.a], b = stamp[n.b] == now ? v[n.b] : g.v[n.b], r = eval(n.t, a, b);
            if (r == g.v[i]) continue;
            v[i] = r;
            stamp[i] = now;
            if (is_obs[i]) det |= (g.v[i].one & r.zero) | (g.v[i].zero & r.one);
            for (int e = fo_at[i]; e < fo_at[i+1]; e++) push(fo[e]);
        }
        return det;
    }
};

struct Sat {  // one fault, formula over the logic it can reach
    typedef Minisat::Lit L;
    struct R { L p, n; bool operator==(const R& o) const { return p == o.p && n == o.n; } };  // p: the node is 1, n: it is 0
    unique_ptr<Minisat::Solver> s;
    vector<R> g, f;
    vector<L> d;  // the node differs (known in both machines) on the way to an output
    vector<int> gs, fs, cone, heap, st;
    int now = 0;
    L yes;
    Sat() : g(N), f(N), d(N), gs(N, 0), fs(N, 0) {}
    L var() { return Minisat::mkLit(s->newVar()); }
    L both(L a, L b) {
        if (a == yes || a == b) return b;
        if (b == yes) return a;
        if (a == ~yes || b == ~yes || a == ~b) return ~yes;
        L c = var();
        s->addClause(~c, a), s->addClause(~c, b), s->addClause(c, ~a, ~b);
        return c;
    }
    R gate(int t, R a, R b) {
        if (t == NOT) return {a.n, a.p};
        if (t == BUF) return a;
        bool two = a.n == ~a.p && b.n == ~b.p;
        if (t == AND) { L p = both(a.p, b.p); return {p, two ? ~p : ~both(~a.n, ~b.n)}; }
        L n = both(a.n, b.n);
        return {two ? ~n : ~both(~a.p, ~b.p), n};
    }
    R good(int root, mt19937_64& rng) {
        st.assign(1, root);
        while (!st.empty()) {
            int i = st.back();
            const Node& n = net[i];
            if (gs[i] == now) { st.pop_back(); continue; }
            int k = arity(n.t);
            bool wait = false;
            if (k > 0 && gs[n.a] != now) st.push_back(n.a), wait = true;
            if (k > 1 && gs[n.b] != now) st.push_back(n.b), wait = true;
            if (wait) continue;
            if (n.t == FREE) { L p = var(); g[i] = {p, ~p}; s->setPolarity(Minisat::var(p), Minisat::lbool((bool)(rng() & 1))); }
            else if (n.t == UNKNOWN) g[i] = {~yes, ~yes};
            else if (n.t == ZERO) g[i] = {~yes, yes};
            else if (n.t == ONE) g[i] = {yes, ~yes};
            else g[i] = gate(n.t, g[n.a], g[n.b]);
            gs[i] = now;
            st.pop_back();
        }
        return g[root];
    }
    // 1: pattern in `in`, 0: no pattern exists, 2: none through the first `most` outputs, -1: budget
    int solve(int site, int value, size_t most, long budget, vector<char>& in, mt19937_64& rng) {
        now++;
        s.reset(new Minisat::Solver);
        yes = var();
        s->addClause(yes);
        cone.clear();
        size_t outs = 0;
        bool all = true;
        heap.assign(1, site);
        for (int last = -1; !heap.empty();) {  // reachable nodes in index order, up to the last output used
            pop_heap(heap.begin(), heap.end(), greater<int>());
            int i = heap.back();
            heap.pop_back();
            if (i == last) continue;
            if (outs == most) { all = false; break; }
            last = i;
            cone.push_back(i);
            outs += is_obs[i];
            for (int e = fo_at[i]; e < fo_at[i+1]; e++) heap.push_back(fo[e]), push_heap(heap.begin(), heap.end(), greater<int>());
        }
        if (!outs) return 0;
        for (size_t k = cone.size(); k--;) {  // fs marks the nodes that lead to one of these outputs
            int i = cone[k];
            bool use = is_obs[i];
            for (int e = fo_at[i]; e < fo_at[i+1] && !use; e++) use = fs[fo[e]] == now;
            if (use) fs[i] = now;
        }
        R x = good(site, rng);
        s->addClause(value ? x.n : x.p);
        for (int i : cone) if (fs[i] == now) {
            const Node& n = net[i];
            if (i == site) f[i] = value ? R{yes, ~yes} : R{~yes, yes};
            else {
                auto in_f = [&](int a) { return a >= site && fs[a] == now ? f[a] : good(a, rng); };
                R a = in_f(n.a);
                f[i] = gate(n.t, a, arity(n.t) < 2 ? a : in_f(n.b));
            }
            R y = good(i, rng), z = f[i];
            if (y == z) { d[i] = ~yes; continue; }
            d[i] = i == site ? yes : var();
            s->addClause(~d[i], y.p, y.n), s->addClause(~d[i], z.p, z.n), s->addClause(~d[i], y.p, z.p), s->addClause(~d[i], y.n, z.n);
        }
        // a difference that is not at an output must go on through a load: a known difference needs one at an input of its gate
        Minisat::vec<L> any;
        for (int i : cone) if (fs[i] == now && !is_obs[i] && d[i] != ~yes) {
            any.clear();
            any.push(~d[i]);
            for (int e = fo_at[i]; e < fo_at[i+1]; e++) if (fs[fo[e]] == now) any.push(d[fo[e]]);
            s->addClause_(any);
        }
        if (d[site] == ~yes || !s->okay()) return all ? 0 : 2;
        s->setConfBudget(budget);
        s->random_seed = 1+(double)(rng() % 1000003);
        Minisat::vec<L> none;
        Minisat::lbool r = s->solveLimited(none);
        if (r == Minisat::l_False) return all ? 0 : 2;
        if (r != Minisat::l_True) return -1;
        in.resize(inputs.size());
        for (size_t k = 0; k < inputs.size(); k++) {
            int i = inputs[k];
            in[k] = gs[i] == now ? s->modelValue(g[i].p) == Minisat::l_True : rng() & 1;
        }
        return 1;
    }
};

int main(int argc, char** argv) {
    auto t0 = chrono::steady_clock::now();
    auto sec = [&] { return chrono::duration<double>(chrono::steady_clock::now()-t0).count(); };
    string file = argv[1], prefix = argv[2];
    long seed = 1, blocks = 256, budget = 20000, brute = 0, sample = 0;
    for (int i = 3; i < argc; i++) {
        string a = argv[i], k = a.substr(0, a.find('=')), v = a.substr(a.find('=')+1);
        if (k == "seed") seed = stol(v); else if (k == "random") blocks = stol(v); else if (k == "budget") budget = stol(v);
        else if (k == "threads") T = stoi(v); else if (k == "brute") brute = stol(v); else if (k == "sample") sample = stol(v); else { cerr << "unknown " << a << "\n"; return 2; }
    }
    ifstream f(file);
    f >> N >> S >> P;
    net.resize(N), site.resize(S), obs.resize(P), is_obs.assign(N, 0), fo_at.assign(N+2, 0);
    for (int i = 0; i < N; i++) {
        f >> net[i].t >> net[i].a >> net[i].b;
        if (net[i].t == FREE) inputs.push_back(i);
        int k = arity(net[i].t);
        if (k && (net[i].a >= i || (k > 1 && net[i].b >= i))) { cerr << "order\n"; return 2; }
        if (k == 1) net[i].b = net[i].a;
    }
    for (int& s : site) f >> s;
    for (int& o : obs) { f >> o; is_obs[o] = 1; }
    if (!f) { cerr << "short file\n"; return 2; }
    for (int pass = 0; pass < 2; pass++) {
        if (pass) { for (int i = 0; i <= N; i++) fo_at[i+1] += fo_at[i]; fo.resize(fo_at[N+1]); }
        for (int i = 0; i < N; i++) for (int k = 0; k < arity(net[i].t); k++) {
            int a = k ? net[i].b : net[i].a;
            if (k && net[i].a == net[i].b) continue;
            if (!pass) fo_at[a+2]++; else fo[fo_at[a+1]++] = i;
        }
    }
    // equivalent faults share one representative: a node with a single load that is not observed itself
    vector<int> rep(2*N), user(2*N, -1);
    for (int i = N-1; i >= 0; i--) for (int v = 0; v < 2; v++) {
        int me = 2*i+v;
        rep[me] = me;
        if (is_obs[i] || fo_at[i+1]-fo_at[i] != 1) continue;
        int h = fo[fo_at[i]], t = net[h].t;
        if (t == BUF || (t == AND && !v) || (t == OR && v)) rep[me] = rep[2*h+v];
        if (t == NOT) rep[me] = rep[2*h+!v];
    }
    vector<int> fault;  // representatives in use
    for (int s : site) for (int v = 0; v < 2; v++) if (user[rep[2*s+v]] < 0) user[rep[2*s+v]] = fault.size(), fault.push_back(rep[2*s+v]);
    size_t F = fault.size();
    vector<char> state(F, 'u');  // d detected, r untestable, a aborted
    auto total = [&](char c) { size_t n = 0; for (int s : site) for (int v = 0; v < 2; v++) n += state[user[rep[2*s+v]]] == c; return n; };
    mt19937_64 rng(seed);
    vector<unique_ptr<Faulty>> sim;
    for (int w = 0; w < T; w++) sim.emplace_back(new Faulty);
    Good g;
    vector<vector<u64>> stored;   // per kept block: input words
    vector<u64> kept_mask;        // its useful patterns
    vector<size_t> todo(F);
    for (size_t i = 0; i < F; i++) todo[i] = i;
    auto drop = [&](const vector<u64>& in) {  // simulate one block on every open fault; returns the patterns that found something new
        g.run(in);
        atomic<u64> useful{0};
        parallel(todo.size(), 64, [&](int w, size_t a, size_t b) {
            u64 mine = 0;
            for (size_t k = a; k < b; k++) {
                int x = fault[todo[k]];
                if (u64 d = sim[w]->run(g, x >> 1, x & 1, true)) state[todo[k]] = 'd', mine |= d & -d;
            }
            useful |= mine;
        });
        todo.erase(remove_if(todo.begin(), todo.end(), [&](size_t i) { return state[i] != 'u'; }), todo.end());
        return useful.load();
    };
    printf("nodes %d sites %d faults %d classes %zu inputs %zu observed %d\n", N, S, 2*S, F, inputs.size(), P);
    if (brute) {
        if (inputs.size() > 20) { cerr << "too many inputs\n"; return 2; }
        for (u64 base = 0; base < 1ull << inputs.size(); base += 64) {
            vector<u64> in(inputs.size());
            for (size_t k = 0; k < in.size(); k++) for (int b = 0; b < 64; b++) in[k] |= (u64)((base+b) >> k & 1) << b;
            drop(in);
        }
        for (char& c : state) if (c == 'u') c = 'r';
    } else {
        for (long b = 0; b < blocks && !todo.empty(); b++) {  // every fourth block is biased towards 1, another towards 0
            vector<u64> in(inputs.size());
            for (u64& x : in) x = b % 4 == 2 ? rng() | rng() : b % 4 == 3 ? rng() & rng() : rng();
            if (u64 m = drop(in)) stored.push_back(in), kept_mask.push_back(m);
            if (b < 6 || b+1 == blocks || !((b+1) & b)) printf("%.1fs random %ld patterns: detected %zu of %d faults (%.2f %%)\n", sec(), 64*(b+1), total('d'), 2*S, 100.*total('d')/(2*S));
            fflush(stdout);
        }
        if (!budget) { for (size_t i : todo) state[i] = 'a'; todo.clear(); }
        vector<unique_ptr<Sat>> sat(T);
        for (auto& s : sat) s.reset(new Sat);
        for (long bud = budget, round = 0; round < 2 && budget; bud *= 50, round++) {  // aborted faults get one more try with 50 times the budget
            if (round) { todo.clear(); for (size_t i = 0; i < F; i++) if (state[i] == 'a') state[i] = 'u', todo.push_back(i); }
            for (int step = 0; !todo.empty(); step++) {
                shuffle(todo.begin(), todo.end(), rng);
                vector<size_t> pick(todo.begin(), todo.begin()+min<size_t>(todo.size(), 64*T));
                vector<vector<char>> found(pick.size());
                u64 base = rng();
                parallel(pick.size(), 1, [&](int w, size_t a, size_t) {
                    int x = fault[pick[a]];
                    mt19937_64 r(base+a);
                    vector<char> in;
                    int ans = 2;
                    for (size_t most : {(size_t)4, (size_t)-1}) if ((ans = sat[w]->solve(x >> 1, x & 1, most, bud, in, r)) != 2) break;
                    if (ans == 1) found[a] = in; else state[pick[a]] = ans ? 'a' : 'r';
                });
                vector<u64> in(inputs.size());
                int n = 0;
                auto flush = [&] { if (n) { if (u64 m = drop(in)) stored.push_back(in), kept_mask.push_back(m); fill(in.begin(), in.end(), 0); n = 0; } };
                size_t before = todo.size();
                for (auto& p : found) if (!p.empty()) {
                    for (size_t k = 0; k < p.size(); k++) in[k] |= (u64)p[k] << n;
                    if (++n == 64) flush();
                }
                flush();
                for (size_t a = 0; a < pick.size(); a++) if (!found[a].empty() && state[pick[a]] != 'd') { printf("SAT pattern does not detect fault %zu\n", pick[a]); return 3; }
                todo.erase(remove_if(todo.begin(), todo.end(), [&](size_t i) { return state[i] != 'u'; }), todo.end());
                if (step % 16 == 0 || todo.empty()) printf("%.1fs SAT budget %ld: open %zu (%zu before the step), untestable %zu, aborted %zu\n", sec(), bud, todo.size(), before, total('r'), total('a'));
                fflush(stdout);
            }
        }
    }
    // keep a small set: walk the useful patterns backwards, each stays only if it finds a fault that no later one found
    vector<vector<u64>> packed;
    if (!brute) {
        vector<pair<size_t, int>> order;
        for (size_t b = 0; b < stored.size(); b++) for (int k = 0; k < 64; k++) if (kept_mask[b] >> k & 1) order.push_back({b, k});
        reverse(order.begin(), order.end());
        vector<char> want = state;
        vector<size_t> open;
        for (size_t i = 0; i < F; i++) if (state[i] == 'd') open.push_back(i);
        vector<u64> out(inputs.size());
        int fill_n = 0;
        size_t kept = 0;
        for (size_t at = 0; at < order.size() && !open.empty(); at += 64) {
            size_t n = min<size_t>(64, order.size()-at);
            vector<u64> in(inputs.size());
            for (size_t k = 0; k < n; k++) for (size_t i = 0; i < in.size(); i++) in[i] |= (stored[order[at+k].first][i] >> order[at+k].second & 1) << k;
            g.run(in);
            atomic<u64> used{0};
            parallel(open.size(), 64, [&](int w, size_t a, size_t b) {
                u64 mine = 0;
                for (size_t j = a; j < b; j++) {
                    int x = fault[open[j]];
                    u64 d = sim[w]->run(g, x >> 1, x & 1, false);
                    if (n < 64) d &= (1ull << n)-1;
                    if (d) want[open[j]] = 'x', mine |= d & -d;
                }
                used |= mine;
            });
            open.erase(remove_if(open.begin(), open.end(), [&](size_t i) { return want[i] == 'x'; }), open.end());
            for (u64 m = used; m; m &= m-1) {
                int k = __builtin_ctzll(m);
                for (size_t i = 0; i < in.size(); i++) out[i] |= (in[i] >> k & 1) << fill_n;
                kept++;
                if (++fill_n == 64) packed.push_back(out), fill(out.begin(), out.end(), 0), fill_n = 0;
            }
        }
        if (fill_n) packed.push_back(out);
        // simulate the stored set again from zero; every fault marked detected must be found, no other one may be
        vector<char> again(F, 0);
        for (auto& in : packed) {
            g.run(in);
            parallel(F, 256, [&](int w, size_t a, size_t b) { for (size_t i = a; i < b; i++) if (!again[i]) again[i] = sim[w]->run(g, fault[i] >> 1, fault[i] & 1, true) != 0; });
        }
        size_t lost = 0, extra = 0;
        for (size_t i = 0; i < F; i++) lost += state[i] == 'd' && !again[i], extra += state[i] == 'r' && again[i];
        printf("%.1fs stored %zu patterns; simulated again: %zu lost, %zu untestable faults detected\n", sec(), kept, lost, extra);
        ofstream o(prefix+".patterns", ios::binary);
        u64 head[2] = {inputs.size(), kept};
        o.write((char*)head, 16);
        for (auto& in : packed) o.write((char*)in.data(), 8*in.size());
        if (lost || extra) return 4;
        if (sample && kept >= 64) {
            ofstream m(prefix+".sample");
            g.run(packed[0]);
            for (long n = 0; n < sample; n++) {
                size_t k = rng() % S;
                for (int v = 0; v < 2; v++) m << k << " " << v << " " << sim[0]->run(g, site[k], v, false) << "\n";
            }
        }
    }
    ofstream o(prefix+".faults");
    for (int s : site) o << state[user[rep[2*s]]] << state[user[rep[2*s+1]]] << "\n";
    size_t d = total('d'), r = total('r'), a = total('a'), cut = 0;
    vector<char> seen(N);  // sites that reach no observed output at all, such as the buffers of the scan enable
    for (int i = N-1; i >= 0; i--) { seen[i] = is_obs[i]; for (int e = fo_at[i]; e < fo_at[i+1]; e++) seen[i] |= seen[fo[e]]; }
    for (int s : site) cut += 2*!seen[s];
    printf("%.1fs RESULT faults %d detected %zu untestable %zu (%zu without a path to an observed net) aborted %zu fault_coverage %.4f %% test_coverage %.4f %%\n",
           sec(), 2*S, d, r, cut, a, 100.*d/(2*S), 100.*d/(2*S-r));
}
