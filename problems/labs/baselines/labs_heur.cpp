// QvsC LABS baselines: memetic tabu search (MTS) and steepest-descent local search with restarts (LS).
//
//   g++ -O3 -march=native -std=c++17 -o labs_heur labs_heur.cpp
//   ./labs_heur --n 64 --algo mts --seed 1 --time 60 --target 208 [--skew] [--out best.sol]
//
// Energy E(s) = sum_{k=1}^{N-1} C_k^2 with C_k = sum_i s_i s_{i+k}. A move flips one free variable:
// one spin in the full problem, or a mirrored pair of spins in the skew-symmetric subspace (odd N,
// s[c+l] = (-1)^l s[c-l]). Each candidate move is evaluated exactly in O(N) by updating the C_k.
//
// MTS follows the scheme of Gallardo, Cotta & Fernandez (Applied Soft Computing 9, 2009): a population
// of sequences; each generation builds a child by crossover of two tournament-selected parents (or a
// copy of one), mutates it, improves it with a tabu search and inserts it in place of the worst member
// if it is better and not a duplicate. The parameter values below are ours and are documented in
// problems/labs/README.md; they are not claimed to be identical to the original implementation.
//
// Output (stdout): one line per improvement of the best energy, "time_s evals energy", then a final line
// "# done time_s evals best_energy reached(0/1)". --out writes the best sequence as '+'/'-' characters.
// "evals" counts candidate-move energy evaluations (the machine-independent cost measure).
#include <algorithm>
#include <chrono>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <string>
#include <vector>

using namespace std;
typedef long long ll;

static int N, NV;          // sequence length, number of free variables
static bool SKEW = false;
static ll EVALS = 0;
static mt19937_64 rng;
static chrono::steady_clock::time_point T0;
static double secs() { return chrono::duration<double>(chrono::steady_clock::now() - T0).count(); }

// positions (and sign factors) controlled by free variable v
struct Pos { int a, b; };  // b = -1 if a single spin
static vector<Pos> VPOS;

static void expand(const vector<int>& x, vector<int>& s) {
    // x: free variables (+1/-1). Full problem: s = x. Skew: x[0..c] give s[c-l] for l = c..0 (x[c] = centre)
    if (!SKEW) { s = x; return; }
    int c = N / 2;
    s.assign(N, 1);
    for (int l = 0; l <= c; ++l) {
        int v = c - l;              // free variable index
        s[c - l] = x[v];
        if (l > 0) s[c + l] = ((l & 1) ? -1 : 1) * x[v];
    }
}

struct State {
    vector<int> s;     // full sequence
    vector<ll> C;      // C[k], k = 1..N-1
    ll E;
    void init(const vector<int>& x) {
        expand(x, s);
        C.assign(N, 0);
        E = 0;
        for (int k = 1; k < N; ++k) {
            ll c = 0;
            for (int i = 0; i + k < N; ++i) c += s[i] * s[i + k];
            C[k] = c;
            E += c * c;
        }
    }
    // flip spin i, updating C (O(N)); does not update E
    inline void flip_spin(int i) {
        int si = s[i];
        for (int k = 1; k < N; ++k) {
            ll d = 0;
            if (i + k < N) d += s[i + k];
            if (i - k >= 0) d += s[i - k];
            C[k] -= 2 * si * d;
        }
        s[i] = -si;
    }
    inline ll energy_now() const { ll e = 0; for (int k = 1; k < N; ++k) e += C[k] * C[k]; return e; }
    inline void flip_var(int v) { flip_spin(VPOS[v].a); if (VPOS[v].b >= 0) flip_spin(VPOS[v].b); }
    // energy after flipping variable v, state restored afterwards
    inline ll probe(int v) {
        ++EVALS;
        const Pos& p = VPOS[v];
        if (p.b < 0) {   // single spin: closed form
            int i = p.a, si = s[i];
            ll e = 0;
            for (int k = 1; k < N; ++k) {
                ll d = 0;
                if (i + k < N) d += s[i + k];
                if (i - k >= 0) d += s[i - k];
                ll c = C[k] - 2 * si * d;
                e += c * c;
            }
            return e;
        }
        flip_var(v);
        ll e = energy_now();
        flip_var(v);
        return e;
    }
    void commit(int v, ll e) { flip_var(v); E = e; }
};

static ll TARGET = -1;
static double TLIM = 10;
static ll BEST = LLONG_MAX;
static vector<int> BESTS;
static bool DONE = false;

static void record(const State& st) {
    if (st.E < BEST) {
        BEST = st.E;
        BESTS = st.s;
        printf("%.6f %lld %lld\n", secs(), EVALS, BEST);
        fflush(stdout);
        if (TARGET >= 0 && BEST <= TARGET) DONE = true;
    }
}
static bool out_of_time() { return DONE || secs() >= TLIM; }

static vector<int> random_x() {
    vector<int> x(NV);
    for (auto& v : x) v = (rng() & 1) ? 1 : -1;
    return x;
}
static vector<int> state_to_x(const State& st) {
    vector<int> x(NV);
    if (!SKEW) return st.s;
    int c = N / 2;
    for (int l = 0; l <= c; ++l) x[c - l] = st.s[c - l];
    return x;
}

// tabu search from st; returns the best state found (in place)
static void tabu_search(State& st) {
    int maxit = NV / 2 + (int)(rng() % (unsigned)(NV + 1));        // uniform in [NV/2, 3NV/2]
    int tmin = max(1, maxit / 10), tmax = max(tmin, maxit / 8);
    vector<int> tabu(NV, -1);
    State best = st;
    for (int it = 0; it < maxit && !out_of_time(); ++it) {
        ll be = LLONG_MAX; int bv = -1;
        for (int v = 0; v < NV; ++v) {
            ll e = st.probe(v);
            bool ok = tabu[v] < it || e < best.E;      // aspiration
            if (ok && e < be) { be = e; bv = v; }
        }
        if (bv < 0) break;
        st.commit(bv, be);
        tabu[bv] = it + tmin + (int)(rng() % (unsigned)(tmax - tmin + 1));
        if (st.E < best.E) { best = st; record(best); }
    }
    st = best;
}

static void run_mts() {
    const int POP = 100;
    const double PX = 0.9;
    vector<State> pop(POP);
    for (auto& p : pop) {
        p.init(random_x());
        record(p);
        if (out_of_time()) return;
    }
    uniform_real_distribution<double> U(0, 1);
    auto tour = [&]() -> const State& {
        const State& a = pop[rng() % POP]; const State& b = pop[rng() % POP];
        return a.E <= b.E ? a : b;
    };
    while (!out_of_time()) {
        vector<int> x;
        if (U(rng) < PX) {
            vector<int> xa = state_to_x(tour()), xb = state_to_x(tour());
            int cut = 1 + (int)(rng() % (unsigned)max(1, NV - 1));      // one-point crossover
            x = xa;
            for (int i = cut; i < NV; ++i) x[i] = xb[i];
        } else x = state_to_x(tour());
        for (auto& v : x) if (U(rng) < 1.0 / NV) v = -v;                 // bit-flip mutation
        State ch; ch.init(x);
        record(ch);
        tabu_search(ch);
        int w = 0;
        for (int i = 1; i < POP; ++i) if (pop[i].E > pop[w].E) w = i;
        if (ch.E < pop[w].E) {
            bool dup = false;
            for (auto& p : pop) if (p.E == ch.E && p.s == ch.s) { dup = true; break; }
            if (!dup) pop[w] = ch;
        }
    }
}

static void run_ls() {
    while (!out_of_time()) {
        State st; st.init(random_x());
        record(st);
        while (!out_of_time()) {          // steepest descent to a local minimum
            ll be = st.E; int bv = -1;
            for (int v = 0; v < NV; ++v) { ll e = st.probe(v); if (e < be) { be = e; bv = v; } }
            if (bv < 0) break;
            st.commit(bv, be);
            record(st);
        }
    }
}

int main(int argc, char** argv) {
    string algo = "mts", out;
    unsigned long long seed = 1;
    N = 0;
    for (int i = 1; i < argc; ++i) {
        string a = argv[i];
        auto nx = [&]() { if (i + 1 >= argc) { fprintf(stderr, "missing value for %s\n", a.c_str()); exit(2); } return string(argv[++i]); };
        if (a == "--n") N = stoi(nx());
        else if (a == "--algo") algo = nx();
        else if (a == "--seed") seed = stoull(nx());
        else if (a == "--time") TLIM = stod(nx());
        else if (a == "--target") TARGET = stoll(nx());
        else if (a == "--skew") SKEW = true;
        else if (a == "--out") out = nx();
        else { fprintf(stderr, "unknown option %s\n", a.c_str()); return 2; }
    }
    if (N < 3 || (SKEW && N % 2 == 0)) { fprintf(stderr, "need --n >= 3 (odd with --skew)\n"); return 2; }
    rng.seed(seed * 0x9E3779B97F4A7C15ULL + 12345);
    if (SKEW) {
        int c = N / 2; NV = c + 1;
        VPOS.resize(NV);
        for (int v = 0; v <= c; ++v) { int l = c - v; VPOS[v] = {c - l, l > 0 ? c + l : -1}; }
    } else {
        NV = N; VPOS.resize(N);
        for (int i = 0; i < N; ++i) VPOS[i] = {i, -1};
    }
    T0 = chrono::steady_clock::now();
    if (algo == "mts") run_mts();
    else if (algo == "ls") run_ls();
    else { fprintf(stderr, "unknown --algo %s (mts | ls)\n", algo.c_str()); return 2; }
    printf("# done %.6f %lld %lld %d\n", secs(), EVALS, BEST, (TARGET >= 0 && BEST <= TARGET) ? 1 : 0);
    if (!out.empty()) {
        FILE* f = fopen(out.c_str(), "w");
        for (int v : BESTS) fputc(v > 0 ? '+' : '-', f);
        fputc('\n', f);
        fclose(f);
    }
    return 0;
}
