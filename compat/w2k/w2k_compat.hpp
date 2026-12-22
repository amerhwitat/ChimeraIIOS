#pragma once
// Clean-room, portable C++17 subset of NT/W2K-style RTL primitives.
// This is a semantic compatibility layer, not a binary-compatible NT kernel ABI.
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <thread>

namespace koronos::w2k {

constexpr std::uint16_t rtl_ushort_byte_swap(std::uint16_t value) noexcept {
    return static_cast<std::uint16_t>((value << 8) | (value >> 8));
}

constexpr std::uint32_t rtl_ulong_byte_swap(std::uint32_t value) noexcept {
    return ((value & 0x000000ffu) << 24) |
           ((value & 0x0000ff00u) << 8)  |
           ((value & 0x00ff0000u) >> 8)  |
           ((value & 0xff000000u) >> 24);
}

constexpr std::uint64_t rtl_ulonglong_byte_swap(std::uint64_t value) noexcept {
    return (static_cast<std::uint64_t>(rtl_ulong_byte_swap(
                static_cast<std::uint32_t>(value))) << 32) |
           rtl_ulong_byte_swap(static_cast<std::uint32_t>(value >> 32));
}

// Returns the number of equal bytes from the beginning of the two ranges,
// matching the RtlCompareMemory contract represented in the W2K corpus.
inline std::size_t rtl_compare_memory(const void* left, const void* right,
                                      std::size_t length) noexcept {
    const auto* a = static_cast<const unsigned char*>(left);
    const auto* b = static_cast<const unsigned char*>(right);
    std::size_t matched = 0;
    while (matched < length && a[matched] == b[matched]) {
        ++matched;
    }
    return matched;
}

template <typename T>
inline T interlocked_increment(std::atomic<T>& target) noexcept {
    return static_cast<T>(target.fetch_add(T{1}, std::memory_order_seq_cst) + T{1});
}

template <typename T>
inline T interlocked_decrement(std::atomic<T>& target) noexcept {
    return static_cast<T>(target.fetch_sub(T{1}, std::memory_order_seq_cst) - T{1});
}

template <typename T>
inline T interlocked_exchange(std::atomic<T>& target, T value) noexcept {
    return target.exchange(value, std::memory_order_seq_cst);
}

// Returns the prior value, whether the exchange succeeds or fails.
template <typename T>
inline T interlocked_compare_exchange(std::atomic<T>& target, T exchange,
                                      T comparand) noexcept {
    target.compare_exchange_strong(comparand, exchange,
                                   std::memory_order_seq_cst,
                                   std::memory_order_seq_cst);
    return comparand;
}

class spin_lock final {
public:
    spin_lock() noexcept = default;
    spin_lock(const spin_lock&) = delete;
    spin_lock& operator=(const spin_lock&) = delete;

    void lock() noexcept {
        unsigned spins = 0;
        while (flag_.test_and_set(std::memory_order_acquire)) {
            if (++spins >= 64) {
                spins = 0;
                std::this_thread::yield();
            }
        }
    }

    bool try_lock() noexcept {
        return !flag_.test_and_set(std::memory_order_acquire);
    }

    void unlock() noexcept {
        flag_.clear(std::memory_order_release);
    }

private:
    std::atomic_flag flag_ = ATOMIC_FLAG_INIT;
};

struct bit_scan_result {
    bool found;
    unsigned index;
};

inline bit_scan_result rtl_find_set_bit_forward(std::uint32_t value) noexcept {
    if (value == 0) return {false, 0};
    unsigned index = 0;
    while ((value & 1u) == 0u) {
        value >>= 1;
        ++index;
    }
    return {true, index};
}

inline bit_scan_result rtl_find_set_bit_reverse(std::uint32_t value) noexcept {
    if (value == 0) return {false, 0};
    unsigned index = 31;
    while ((value & 0x80000000u) == 0u) {
        value <<= 1;
        --index;
    }
    return {true, index};
}

inline bool checked_add_u64(std::uint64_t left, std::uint64_t right,
                            std::uint64_t& result) noexcept {
    if (right > std::numeric_limits<std::uint64_t>::max() - left) return false;
    result = left + right;
    return true;
}

} // namespace koronos::w2k
