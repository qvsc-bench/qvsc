// Simulated annealing on the QUBO (penalty) model of Market Split, the model most quantum methods use:
//     E(x) = sum_i (b_i - a_i . x)^2,   E = 0  <=>  A x = b.
// Single-bit-flip Metropolis moves, geometric temperature schedule, independent restarts until the
// time limit or until E = 0. Each move costs O(m) thanks to the stored residual r = b - A x.
//
//   g++ -O3 -std=c++17 -o sa_qubo sa_qubo.cpp
//   ./sa_qubo INSTANCE.dat TIME_LIMIT_S SEED SWEEPS_PER_RESTART OUT.sol
//
// Prints one line: "best_E <E> time_to_target_s <t or -1> total_time_s <t> restarts <k>". OUT.sol gets
// the best x found (a 0/1 string). The instance is read in QOBLIB .dat format (plain text; '#' comments).
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <random>
#include <sstream>
#include <string>
#include <vector>

using i64 = long long;

int main(int argc, char** argv) {
    if (argc != 6) {
        std::fprintf(stderr, "usage: %s INSTANCE.dat TIME_LIMIT_S SEED SWEEPS OUT.sol\n", argv[0]);
        return 2;
    }
    std::ifstream in(argv[1]);
    std::string line, all;
    while (std::getline(in, line)) {
        size_t p = line.find_first_not_of(" \t\r");
        if (p == std::string::npos || line[p] == '#') continue;
        all += line + " ";
    }
    std::istringstream ss(all);
    int m, n;
    ss >> m >> n;
    std::vector<std::vector<i64>> A(m, std::vector<i64>(n));
    std::vector<i64> b(m);
    for (int i = 0; i < m; ++i) {
        for (int j = 0; j < n; ++j) ss >> A[i][j];
        ss >> b[i];
    }
    if (!ss) { std::fprintf(stderr, "bad instance\n"); return 2; }
    // column-major copy for O(m) flips
    std::vector<i64> col((size_t)m * n);
    for (int j = 0; j < n; ++j)
        for (int i = 0; i < m; ++i) col[(size_t)j * m + i] = A[i][j];

    const double limit = std::atof(argv[2]);
    const uint64_t seed = std::strtoull(argv[3], nullptr, 10);
    const long sweeps = std::atol(argv[4]);
    std::mt19937_64 rng(seed);
    std::uniform_real_distribution<double> U(0.0, 1.0);
    auto t0 = std::chrono::steady_clock::now();
    auto elapsed = [&] { return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(); };

    // temperature range from the typical size of a move: |dE| ~ a^2 ~ D^2
    double amean = 0;
    for (auto v : col) amean += (double)v;
    amean /= (double)col.size();
    const double T_hot = 2.0 * m * amean * amean, T_cold = 0.05;

    std::vector<int> x(n), best_x(n);
    std::vector<i64> r(m);
    i64 best_E = -1;
    double tt = -1;
    long restarts = 0;
    while (elapsed() < limit && best_E != 0) {
        ++restarts;
        for (int j = 0; j < n; ++j) x[j] = (int)(rng() & 1);
        i64 E = 0;
        for (int i = 0; i < m; ++i) {
            i64 s = b[i];
            for (int j = 0; j < n; ++j) if (x[j]) s -= A[i][j];
            r[i] = s;
            E += s * s;
        }
        const double ratio = std::pow(T_cold / T_hot, 1.0 / std::max(1L, sweeps - 1));
        double T = T_hot;
        for (long sw = 0; sw < sweeps && E != 0; ++sw, T *= ratio) {
            for (int k = 0; k < n; ++k) {
                int j = (int)(rng() % (uint64_t)n);
                const i64 s = x[j] ? -1 : 1;  // flipping 0->1 subtracts column j from r
                const i64* c = &col[(size_t)j * m];
                i64 dE = 0;
                for (int i = 0; i < m; ++i) dE += c[i] * (c[i] - 2 * s * r[i]);
                if (dE <= 0 || U(rng) < std::exp(-(double)dE / T)) {
                    x[j] ^= 1;
                    for (int i = 0; i < m; ++i) r[i] -= s * c[i];
                    E += dE;
                    if (best_E < 0 || E < best_E) {
                        best_E = E;
                        best_x = x;
                        if (E == 0) { tt = elapsed(); break; }
                    }
                }
            }
            if ((sw & 63) == 0 && elapsed() >= limit) break;
        }
    }
    std::ofstream out(argv[5]);
    for (int j = 0; j < n; ++j) out << best_x[j];
    out << "\n";
    std::printf("best_E %lld time_to_target_s %.6f total_time_s %.3f restarts %ld\n", best_E, tt, elapsed(), restarts);
    return 0;
}
