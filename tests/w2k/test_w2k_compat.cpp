#include "w2k_compat.hpp"
#include <array>
#include <cassert>
#include <cstdint>
#include <thread>
#include <vector>

int main() {
    using namespace koronos::w2k;
    assert(rtl_ushort_byte_swap(0x1234u) == 0x3412u);
    assert(rtl_ulong_byte_swap(0x12345678u) == 0x78563412u);
    assert(rtl_ulonglong_byte_swap(0x0123456789abcdefULL) == 0xefcdab8967452301ULL);

    const std::array<unsigned char, 5> a{{1, 2, 3, 4, 5}};
    const std::array<unsigned char, 5> b{{1, 2, 9, 4, 5}};
    assert(rtl_compare_memory(a.data(), b.data(), a.size()) == 2);
    assert(rtl_compare_memory(a.data(), a.data(), a.size()) == a.size());
    assert(rtl_compare_memory(a.data(), b.data(), 0) == 0);

    std::atomic<std::int32_t> value{7};
    assert(interlocked_increment(value) == 8);
    assert(interlocked_decrement(value) == 7);
    assert(interlocked_exchange(value, 12) == 7);
    assert(interlocked_compare_exchange(value, 15, 12) == 12);
    assert(value.load() == 15);
    assert(interlocked_compare_exchange(value, 99, 12) == 15);
    assert(value.load() == 15);

    assert(rtl_find_set_bit_forward(0x28u).found);
    assert(rtl_find_set_bit_forward(0x28u).index == 3);
    assert(rtl_find_set_bit_reverse(0x28u).index == 5);
    assert(!rtl_find_set_bit_forward(0).found);
    assert(!rtl_find_set_bit_reverse(0).found);

    std::uint64_t sum = 0;
    assert(checked_add_u64(40, 2, sum) && sum == 42);
    assert(!checked_add_u64(UINT64_MAX, 1, sum));

    spin_lock lock;
    std::uint64_t protected_counter = 0;
    std::vector<std::thread> workers;
    for (int n = 0; n < 4; ++n) {
        workers.emplace_back([&] {
            for (int i = 0; i < 10000; ++i) {
                lock.lock();
                ++protected_counter;
                lock.unlock();
            }
        });
    }
    for (auto& worker : workers) worker.join();
    assert(protected_counter == 40000);
    return 0;
}
