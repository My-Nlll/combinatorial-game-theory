// Certified widths of induced posets. Input consists of the downward closure
// rows, followed by bit masks of the desired scopes (binary, high bit first).
// For each scope output a width, and optionally its chain partition.
#include <bitset>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

constexpr int capacity = 1474;
using Mask = std::bitset<capacity>;

void solve(const std::vector<Mask>& strict_down, const Mask& scope, bool emit) {
    const int n = static_cast<int>(strict_down.size());
    std::vector<int> left(n, -1), right(n, -1), back(n), queue;
    Mask free_right = scope;
    for (auto i = scope._Find_first(); i < capacity; i = scope._Find_next(i)) {
        auto j = (strict_down[i] & free_right)._Find_first();
        if (j < capacity) {
            left[i] = static_cast<int>(j);
            right[j] = static_cast<int>(i);
            free_right.reset(j);
        }
    }
    Mask antichain;
    for (;;) {
        Mask left_seen, right_unseen = scope;
        queue.clear();
        for (auto i = scope._Find_first(); i < capacity; i = scope._Find_next(i)) {
            if (left[i] < 0) {
                queue.push_back(static_cast<int>(i));
                left_seen.set(i);
            }
        }
        int end = -1;
        for (std::size_t k = 0; k < queue.size() && end < 0; ++k) {
            int i = queue[k];
            Mask next = strict_down[i] & right_unseen;
            right_unseen &= ~next;
            for (auto j = next._Find_first(); j < capacity; j = next._Find_next(j)) {
                back[j] = i;
                if (right[j] < 0) {
                    end = static_cast<int>(j);
                    break;
                }
                left_seen.set(right[j]);
                queue.push_back(right[j]);
            }
        }
        if (end < 0) {
            antichain = left_seen & right_unseen;
            break;
        }
        while (end >= 0) {
            int i = back[end];
            int previous = left[i];
            left[i] = end;
            right[end] = i;
            end = previous;
        }
    }
    // Verify both inequalities independently of augmenting-path optimality.
    Mask covered;
    std::vector<Mask> chains;
    for (auto i = scope._Find_first(); i < capacity; i = scope._Find_next(i)) {
        if (antichain.test(i) && (strict_down[i] & antichain).any())
            throw std::runtime_error("comparable antichain members");
        if (right[i] >= 0) continue;
        Mask chain;
        for (int v = static_cast<int>(i); v >= 0; v = left[v]) {
            if (covered.test(v) || !scope.test(v) ||
                (left[v] >= 0 && !strict_down[v].test(left[v])))
                throw std::runtime_error("invalid chain");
            covered.set(v);
            chain.set(v);
        }
        chains.push_back(chain);
    }
    if (covered != scope || chains.size() != antichain.count())
        throw std::runtime_error("width witnesses disagree");
    std::cout << chains.size();
    if (emit) {
        for (const auto& chain : chains) {
            std::cout << ' ';
            bool first = true;
            for (auto v = chain._Find_first(); v < capacity; v = chain._Find_next(v)) {
                if (!first) std::cout << ',';
                std::cout << v;
                first = false;
            }
        }
    }
    std::cout << '\n';
}

int main() {
    int n, scopes, emit;
    if (!(std::cin >> n >> scopes >> emit) || n < 1 || n > capacity || scopes < 0) return 1;
    std::string row;
    std::vector<Mask> strict_down(n);
    for (int i = 0; i < n; ++i) {
        if (!(std::cin >> row) || static_cast<int>(row.size()) != n) return 1;
        strict_down[i] = Mask(row);
        if (!strict_down[i].test(i)) return 1;
        strict_down[i].reset(i);
    }
    for (int i = 0; i < scopes; ++i) {
        if (!(std::cin >> row) || static_cast<int>(row.size()) != n) return 1;
        solve(strict_down, Mask(row), emit != 0);
    }
}
