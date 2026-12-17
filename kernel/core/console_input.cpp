#include "chimera/console_input.h"
#include "chimera/address_space.h"

namespace {

constexpr uint32_t CAP = KORONOS_CONSOLE_INPUT_CAPACITY;

/* Single producer (IRQ4) / single consumer (syscall) ring. head is written
 * only by the producer, tail only by the consumer. Volatile keeps the
 * compiler from caching either index across the STI/HLT wait. */
volatile uint8_t ring[CAP];
volatile uint32_t head = 0;
volatile uint32_t tail = 0;
volatile uint32_t dropped = 0;
volatile uint8_t keyboard_shift = 0;
volatile uint8_t keyboard_caps = 0;
volatile uint8_t keyboard_extended = 0;

inline void out8(uint16_t port, uint8_t value) {
    __asm__ volatile("outb %0, %1" : : "a"(value), "Nd"(port));
}

inline uint8_t in8(uint16_t port) {
    uint8_t value;
    __asm__ volatile("inb %1, %0" : "=a"(value) : "Nd"(port));
    return value;
}


static char translate_set1(uint8_t code, bool shifted) {
    if (code >= 0x10 && code <= 0x19) {
        static const char normal[]="qwertyuiop";
        static const char upper[] ="QWERTYUIOP";
        return shifted ? upper[code-0x10] : normal[code-0x10];
    }
    if (code >= 0x1E && code <= 0x26) {
        static const char normal[]="asdfghjkl";
        static const char upper[] ="ASDFGHJKL";
        return shifted ? upper[code-0x1E] : normal[code-0x1E];
    }
    if (code >= 0x2C && code <= 0x32) {
        static const char normal[]="zxcvbnm";
        static const char upper[] ="ZXCVBNM";
        return shifted ? upper[code-0x2C] : normal[code-0x2C];
    }
    switch(code) {
        case 0x02:return shifted?'!':'1'; case 0x03:return shifted?'@':'2';
        case 0x04:return shifted?'#':'3'; case 0x05:return shifted?'
    koronos_console_write_bytes(&byte, 1u);
}

} // namespace

extern "C" void koronos_console_input_push(uint8_t byte) {
    const uint32_t h = head;
    const uint32_t next = (h + 1u) % CAP;
    if (next == tail) {
        ++dropped;
        return;
    }
    ring[h] = byte;
    head = next;
}

extern "C" int koronos_console_input_pop(void) {
    const uint32_t t = tail;
    if (t == head) return -1;
    const uint8_t value = ring[t];
    tail = (t + 1u) % CAP;
    return static_cast<int>(value);
}

extern "C" uint32_t koronos_console_input_available(void) {
    return (head + CAP - tail) % CAP;
}

extern "C" uint32_t koronos_console_input_dropped(void) {
    return dropped;
}

extern "C" int koronos_console_input_get(void) {
    for (;;) {
        const int value = koronos_console_input_pop();
        if (value >= 0) return value;
        /* Blocking wait: a halted CPU consumes no host time, and IRQ4 wakes
         * it. IF is restored to the user's flags by the IRETQ epilogue. */
        __asm__ volatile("sti; hlt; cli" ::: "memory");
    }
}

extern "C" void koronos_console_input_irq(void) {
    /* Drain the UART FIFO. The loop is bounded so a stuck line-status bit
     * cannot livelock the interrupt path. */
    for (uint32_t guard = 0; guard < 64u; ++guard) {
        const uint8_t lsr = in8(0x3FDu);
        if ((lsr & 0x01u) == 0u) break;
        koronos_console_input_push(in8(0x3F8u));
    }
    out8(0x20u, 0x20u); // EOI: master PIC
}

extern "C" void koronos_console_start(void) {
    /* IER bit 0: received-data-available interrupt. */
    out8(0x3F9u, 0x01u);
    /* MCR: DTR | RTS | OUT2 (OUT2 gates the IRQ line on a 16550). */
    out8(0x3FCu, 0x0Bu);
    /* Discard any byte that arrived before the ring was live. */
    for (uint32_t guard = 0; guard < 64u; ++guard) {
        if ((in8(0x3FDu) & 0x01u) == 0u) break;
        (void)in8(0x3F8u);
    }
    /* Unmask IRQ0 (tick), IRQ1 (PS/2 keyboard) and IRQ4 (COM1 RX). */
    out8(0x21u, 0xECu);
    out8(0xA1u, 0xFFu);
}

extern "C" void koronos_console_stop(void) {
    out8(0x3F9u, 0x00u);
    out8(0x21u, 0xFFu);
    out8(0xA1u, 0xFFu);
}

extern "C" int64_t koronos_console_read_user(uint64_t address, uint64_t length) {
    if (length == 0u) return 0;
    if (length > 4096u) return -22;
    uint64_t root = 0;
    __asm__ volatile("mov %%cr3, %0" : "=r"(root));
    if (koronos_address_space_validate_user_range(root, address, length, 1u) != 0)
        return -14;
    uint8_t *dst = reinterpret_cast<uint8_t *>(static_cast<uintptr_t>(address));
    uint64_t used = 0;
    while (used < length) {
        const int value = koronos_console_input_get();
        if (value < 0) break;
        const uint8_t byte = static_cast<uint8_t>(value);
        /* Line discipline: CR or LF terminates the read. Translate CR to LF so
         * the caller always sees a newline-free line plus a consistent echo. */
        if (byte == '\r' || byte == '\n') {
            echo_byte('\r');
            echo_byte('\n');
            break;
        }
        /* Backspace / DEL removes the last pending character. */
        if (byte == 0x7Fu || byte == 0x08u) {
            if (used > 0u) {
                --used;
                echo_byte('\b');
                echo_byte(' ');
                echo_byte('\b');
            }
            continue;
        }
        if (byte < 0x20u) continue; /* ignore other control bytes */
        dst[used++] = byte;
        echo_byte(byte);
    }
    return static_cast<int64_t>(used);
}
:'4';
        case 0x06:return shifted?'%':'5'; case 0x07:return shifted?'^':'6';
        case 0x08:return shifted?'&':'7'; case 0x09:return shifted?'*':'8';
        case 0x0A:return shifted?'(':'9'; case 0x0B:return shifted?')':'0';
        case 0x0C:return shifted?'_':'-'; case 0x0D:return shifted?'+':'=';
        case 0x1A:return shifted?'{':'['; case 0x1B:return shifted?'}':']';
        case 0x27:return shifted?':':';'; case 0x28:return shifted?'"':'\\'';
        case 0x29:return shifted?'~':'`'; case 0x2B:return shifted?'|':'\\';
        case 0x33:return shifted?'<':','; case 0x34:return shifted?'>':'.';
        case 0x35:return shifted?'?':'/'; case 0x39:return ' ';
        case 0x0F:return '\\t'; case 0x1C:return '\\n'; case 0x0E:return '\\b';
        default:return 0;
    }
}

void echo_byte(uint8_t byte) {
    koronos_console_write_bytes(&byte, 1u);
}

} // namespace

extern "C" void koronos_console_input_push(uint8_t byte) {
    const uint32_t h = head;
    const uint32_t next = (h + 1u) % CAP;
    if (next == tail) {
        ++dropped;
        return;
    }
    ring[h] = byte;
    head = next;
}

extern "C" int koronos_console_input_pop(void) {
    const uint32_t t = tail;
    if (t == head) return -1;
    const uint8_t value = ring[t];
    tail = (t + 1u) % CAP;
    return static_cast<int>(value);
}

extern "C" uint32_t koronos_console_input_available(void) {
    return (head + CAP - tail) % CAP;
}

extern "C" uint32_t koronos_console_input_dropped(void) {
    return dropped;
}

extern "C" int koronos_console_input_get(void) {
    for (;;) {
        const int value = koronos_console_input_pop();
        if (value >= 0) return value;
        /* Blocking wait: a halted CPU consumes no host time, and IRQ4 wakes
         * it. IF is restored to the user's flags by the IRETQ epilogue. */
        __asm__ volatile("sti; hlt; cli" ::: "memory");
    }
}

extern "C" void koronos_console_input_irq(void) {
    /* Drain the UART FIFO. The loop is bounded so a stuck line-status bit
     * cannot livelock the interrupt path. */
    for (uint32_t guard = 0; guard < 64u; ++guard) {
        const uint8_t lsr = in8(0x3FDu);
        if ((lsr & 0x01u) == 0u) break;
        koronos_console_input_push(in8(0x3F8u));
    }
    out8(0x20u, 0x20u); // EOI: master PIC
}

extern "C" void koronos_console_start(void) {
    /* IER bit 0: received-data-available interrupt. */
    out8(0x3F9u, 0x01u);
    /* MCR: DTR | RTS | OUT2 (OUT2 gates the IRQ line on a 16550). */
    out8(0x3FCu, 0x0Bu);
    /* Discard any byte that arrived before the ring was live. */
    for (uint32_t guard = 0; guard < 64u; ++guard) {
        if ((in8(0x3FDu) & 0x01u) == 0u) break;
        (void)in8(0x3F8u);
    }
    /* Unmask IRQ0 (tick) and IRQ4 (COM1 RX); keep every other line masked. */
    out8(0x21u, 0xEEu);
    out8(0xA1u, 0xFFu);
}

extern "C" void koronos_console_stop(void) {
    out8(0x3F9u, 0x00u);
    out8(0x21u, 0xFFu);
    out8(0xA1u, 0xFFu);
}

extern "C" int64_t koronos_console_read_user(uint64_t address, uint64_t length) {
    if (length == 0u) return 0;
    if (length > 4096u) return -22;
    uint64_t root = 0;
    __asm__ volatile("mov %%cr3, %0" : "=r"(root));
    if (koronos_address_space_validate_user_range(root, address, length, 1u) != 0)
        return -14;
    uint8_t *dst = reinterpret_cast<uint8_t *>(static_cast<uintptr_t>(address));
    uint64_t used = 0;
    while (used < length) {
        const int value = koronos_console_input_get();
        if (value < 0) break;
        const uint8_t byte = static_cast<uint8_t>(value);
        /* Line discipline: CR or LF terminates the read. Translate CR to LF so
         * the caller always sees a newline-free line plus a consistent echo. */
        if (byte == '\r' || byte == '\n') {
            echo_byte('\r');
            echo_byte('\n');
            break;
        }
        /* Backspace / DEL removes the last pending character. */
        if (byte == 0x7Fu || byte == 0x08u) {
            if (used > 0u) {
                --used;
                echo_byte('\b');
                echo_byte(' ');
                echo_byte('\b');
            }
            continue;
        }
        if (byte < 0x20u) continue; /* ignore other control bytes */
        dst[used++] = byte;
        echo_byte(byte);
    }
    return static_cast<int64_t>(used);
}

extern "C" void koronos_keyboard_input_irq(void) {
    /* PS/2 set-1 make/break codes. Extended navigation keys are ignored by
       this first text-console backend; ordinary typing reaches the stdin ring. */
    const uint8_t code = in8(0x60u);
    if (code == 0xE0u || code == 0xE1u) {
        keyboard_extended = 1u;
    } else if (keyboard_extended) {
        keyboard_extended = 0u;
    } else if (code == 0x2Au || code == 0x36u) {
        keyboard_shift = 1u;
    } else if (code == 0xAAu || code == 0xB6u) {
        keyboard_shift = 0u;
    } else if (code == 0x3Au) {
        keyboard_caps ^= 1u;
    } else if ((code & 0x80u) == 0u) {
        const bool upper = (keyboard_shift != 0u) ^ (keyboard_caps != 0u);
        char ch = translate_set1(code, upper);
        if (ch) koronos_console_input_push((uint8_t)ch);
    }
    out8(0x20u, 0x20u); // EOI: master PIC IRQ1
}
