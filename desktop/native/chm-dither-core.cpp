#include "chm-dither.hpp"
#include <array>
#include <limits>
namespace chimera::graphics {
namespace {
constexpr std::array<std::array<std::uint8_t, 4>, 4> kBayer4{{
    {{0, 8, 2, 10}}, {{12, 4, 14, 6}}, {{3, 11, 1, 9}}, {{15, 7, 13, 5}},
}};
bool required_bytes(std::size_t stride, std::size_t row_bytes, std::size_t height,
                    std::size_t& result) noexcept {
    if (height == 0 || stride < row_bytes) return false;
    const auto rows_before_last = height - 1;
    if (rows_before_last != 0 &&
        stride > (std::numeric_limits<std::size_t>::max() - row_bytes) / rows_before_last) return false;
    result = rows_before_last * stride + row_bytes;
    return true;
}
std::uint8_t quantize(std::uint8_t channel5, std::uint8_t levels,
                      std::uint8_t threshold) noexcept {
    const std::uint32_t scaled = static_cast<std::uint32_t>(channel5) * levels;
    std::uint32_t q = scaled / 31U;
    const std::uint32_t remainder = scaled % 31U;
    if (q < levels && remainder * 16U > threshold * 31U) ++q;
    return static_cast<std::uint8_t>(q);
}
}
bool dither_rgb555_to_rgb332(const std::uint8_t* source, std::size_t source_bytes,
    std::size_t source_stride, std::uint8_t* destination, std::size_t destination_bytes,
    std::size_t destination_stride, std::size_t width, std::size_t height,
    std::string* error) noexcept {
    const auto fail = [error](const char* message) noexcept {
        if (error) { try { *error = message; } catch (...) {} }
        return false;
    };
    if (!source || !destination) return fail("null image buffer");
    if (width == 0 || height == 0) return fail("image dimensions must be non-zero");
    if (width > std::numeric_limits<std::size_t>::max() / 2U) return fail("source row size overflow");
    const std::size_t source_row_bytes = width * 2U;
    std::size_t required_source = 0, required_destination = 0;
    if (!required_bytes(source_stride, source_row_bytes, height, required_source))
        return fail("source stride is too small or source size overflows");
    if (!required_bytes(destination_stride, width, height, required_destination))
        return fail("destination stride is too small or destination size overflows");
    if (source_bytes < required_source) return fail("source buffer is truncated");
    if (destination_bytes < required_destination) return fail("destination buffer is truncated");
    for (std::size_t y = 0; y < height; ++y) {
        const std::uint8_t* src = source + y * source_stride;
        std::uint8_t* dst = destination + y * destination_stride;
        for (std::size_t x = 0; x < width; ++x) {
            const std::uint16_t pixel = static_cast<std::uint16_t>(src[x * 2U]) |
                (static_cast<std::uint16_t>(src[x * 2U + 1U]) << 8U);
            const auto threshold = kBayer4[y & 3U][x & 3U];
            const auto r5 = static_cast<std::uint8_t>((pixel >> 10U) & 0x1fU);
            const auto g5 = static_cast<std::uint8_t>((pixel >> 5U) & 0x1fU);
            const auto b5 = static_cast<std::uint8_t>(pixel & 0x1fU);
            const auto r3 = quantize(r5, 7U, threshold);
            const auto g3 = quantize(g5, 7U, threshold);
            const auto b2 = quantize(b5, 3U, threshold);
            dst[x] = static_cast<std::uint8_t>((r3 << 5U) | (g3 << 2U) | b2);
        }
    }
    return true;
}
void rgb332_to_rgb888(std::uint8_t index, std::uint8_t& red,
    std::uint8_t& green, std::uint8_t& blue) noexcept {
    const auto r = static_cast<std::uint8_t>((index >> 5U) & 7U);
    const auto g = static_cast<std::uint8_t>((index >> 2U) & 7U);
    const auto b = static_cast<std::uint8_t>(index & 3U);
    red = static_cast<std::uint8_t>((static_cast<unsigned>(r) * 255U) / 7U);
    green = static_cast<std::uint8_t>((static_cast<unsigned>(g) * 255U) / 7U);
    blue = static_cast<std::uint8_t>((static_cast<unsigned>(b) * 255U) / 3U);
}
}
