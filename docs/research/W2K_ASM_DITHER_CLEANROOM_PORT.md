# W2K-ASM DIB dithering: clean-room Koronos userspace adaptation

## Source review

The supplied W2K-ASM.txt - Notepad.pdf includes a legacy DITH775.ASM routine.
The document describes converting 16-bit or 24-bit DIB pixels to an 8-bit
fixed-palette DIB and shows RGB555 channel extraction and 4x4 ordered-dither
offsets. The assembly depends on external lookup775, rdith775, and gdith775
tables declared in separate headers; those table contents are not included in
the inspected routine excerpt. It also depends on Windows segmented-memory,
DIB and calling-convention macros, so the original assembly cannot be compiled
as a freestanding Koronos component.

## Port scope

desktop/native/chm-dither-core.cpp is an original C++17 implementation of the
same class of operation, not a translation or copy of the Windows source. It
accepts little-endian RGB555 pixels, applies a standard 4x4 Bayer ordered
threshold, and emits RGB332 palette indices. The fixed RGB332 palette can be
expanded to RGB888 by the companion helper.

The implementation deliberately does not claim bit-for-bit parity with
DITH775.ASM: the original external lookup tables are absent, and the new
palette quantizer is independently specified. It supports arbitrary positive
image dimensions and byte strides, checks buffer lengths and arithmetic
overflow, and leaves row padding untouched.

## Integration boundary

- CMake builds and installs chm-dither as a userspace image utility.
- The desktop build script includes the executable and runs its self-test.
- Desktop image tools may call the same small conversion API.
- It is intentionally not linked into the kernel: color-space conversion is
  untrusted, variable-sized image processing and belongs in userspace. A native
  Koronos display service can consume the RGB332 output through its framebuffer
  or display-provider interface once that interface is production-accepted.

## Acceptance

chm-dither --self-test verifies black, red, green, blue, white, RGB332 palette
expansion and invalid-stride rejection. Build acceptance does not certify a
native Koronos display driver or a physical monitor path.
