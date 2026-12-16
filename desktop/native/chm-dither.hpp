#pragma once
#include <cstddef>
#include <cstdint>
#include <string>
namespace chimera::graphics {
bool dither_rgb555_to_rgb332(const std::uint8_t* source, std::size_t source_bytes,
    std::size_t source_stride, std::uint8_t* destination, std::size_t destination_bytes,
    std::size_t destination_stride, std::size_t width, std::size_t height,
    std::string* error = nullptr) noexcept;
void rgb332_to_rgb888(std::uint8_t index, std::uint8_t& red,
    std::uint8_t& green, std::uint8_t& blue) noexcept;
}
