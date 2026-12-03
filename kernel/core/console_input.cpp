#include "chimera/console_input.h"
#include "chimera/address_space.h"

namespace {

constexpr uint32_t CAP = KORONOS_CONSOLE_INPUT_CAPACITY;

/* Interrupt-serialized keyboard (IRQ1) and UART (IRQ4) producers / one
 * syscall consumer. Interrupt gates serialize producers on this single-core
 * bootstrap path; SMP input will require an MPSC queue. */
volatile uint8_t ring[CAP];
volatile uint32_t head = 0;
volatile uint32_t tail = 0;
volatile uint32_t dropped = 0;

inline void out8(uint16_t port, uint8_t value) {
    __asm__ volatile("outb %0, %1" : : "a"(value), "Nd"(port));
}

inline uint8_t in8(uint16_t port) {
    uint8_t value;
    __asm__ volatile("inb %1, %0" : "=a"(value) : "Nd"(port));
    return value;
}

void echo_byte(uint8_t byte) {
    koronos_console_write_bytes(&byte, 1u);
}

volatile uint8_t keyboard_shift = 0;
volatile uint8_t keyboard_caps = 0;
volatile uint8_t keyboard_extended = 0;
constexpr char keymap[128] = {
    0, 27, '1','2','3','4','5','6','7','8','9','0','-','=','\b','\t',
    'q','w','e','r','t','y','u','i','o','p','[',']','\n',0,'a','s',
    'd','f','g','h','j','k','l',';','\'',' ',0,'\\','z','x','c','v',
    'b','n','m',',','.','/',0,'*',0,' '
};
constexpr char shifted_keymap[128] = {
    0, 27, '!','@','#','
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

extern "C" void koronos_keyboard_input_irq(void) {
    const uint8_t scan = in8(0x60u);
    if (scan == 0xE0u || scan == 0xE1u) keyboard_extended = 1;
    else if (keyboard_extended) keyboard_extended = 0;
    else if (scan == 0x2Au || scan == 0x36u) keyboard_shift = 1;
    else if (scan == 0xAAu || scan == 0xB6u) keyboard_shift = 0;
    else if (scan == 0x3Au) keyboard_caps ^= 1u;
    else if (!(scan & 0x80u) && scan < 128u) {
        const char base = keymap[scan];
        if (base) {
            const bool letter = base >= 'a' && base <= 'z';
            const bool upper = letter ? ((keyboard_shift != 0u) != (keyboard_caps != 0u)) : (keyboard_shift != 0u);
            const char value = upper ? shifted_keymap[scan] : base;
            if (value) koronos_console_input_push(static_cast<uint8_t>(value));
        }
    }
    out8(0x20u, 0x20u);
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
    /* Enable PS/2 port 1 and keyboard scanning; bounded waits tolerate absent controllers. */
    keyboard_wait_input_empty();
    out8(0x64u, 0xAEu);
    keyboard_wait_input_empty();
    out8(0x60u, 0xF4u);
    /* Unmask IRQ0 (tick), IRQ1 (keyboard), and IRQ4 (COM1 RX). */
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
,'%','^','&','*','(',')','_','+','\b','\t',
    'Q','W','E','R','T','Y','U','I','O','P','{','}','\n',0,'A','S',
    'D','F','G','H','J','K','L',':','"',' ',0,'|','Z','X','C','V',
    'B','N','M','<','>','?',0,'*',0,' '
};
void keyboard_wait_input_empty() {
    for (uint32_t i = 0; i < 100000u; ++i)
        if ((in8(0x64u) & 0x02u) == 0u) return;
};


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
