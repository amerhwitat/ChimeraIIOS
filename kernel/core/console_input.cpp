#include "chimera/console_input.h"
#include "chimera/address_space.h"

namespace {
constexpr uint32_t CAP = KORONOS_CONSOLE_INPUT_CAPACITY;
volatile uint8_t ring[CAP];
volatile uint32_t head = 0;
volatile uint32_t tail = 0;
volatile uint32_t dropped = 0;
volatile uint8_t shift_down = 0;
volatile uint8_t caps_lock = 0;

inline void out8(uint16_t port, uint8_t value) {
    __asm__ volatile("outb %0, %1" : : "a"(value), "Nd"(port));
}
inline uint8_t in8(uint16_t port) {
    uint8_t value;
    __asm__ volatile("inb %1, %0" : "=a"(value) : "Nd"(port));
    return value;
}
void echo_byte(uint8_t byte) { koronos_console_write_bytes(&byte, 1u); }
void push(uint8_t byte) {
    const uint32_t h = head;
    const uint32_t next = (h + 1u) % CAP;
    if (next == tail) { ++dropped; return; }
    ring[h] = byte;
    head = next;
}
uint8_t translate_scancode(uint8_t code) {
    static const char plain[128] = {
        0, 27, '1','2','3','4','5','6','7','8','9','0','-','=','\b','\t',
        'q','w','e','r','t','y','u','i','o','p','[',']','\n',0,'a','s',
        'd','f','g','h','j','k','l',';','\'','`',0,'\\','z','x','c','v',
        'b','n','m',',','.','/',0,'*',0,' ',0
    };
    static const char shifted[128] = {
        0, 27, '!','@','#','$','%','^','&','*','(',')','_','+','\b','\t',
        'Q','W','E','R','T','Y','U','I','O','P','{','}','\n',0,'A','S',
        'D','F','G','H','J','K','L',':','"','~',0,'|','Z','X','C','V',
        'B','N','M','<','>','?',0,'*',0,' ',0
    };
    if (code >= 128u) return 0;
    const char a = plain[code];
    const char b = shifted[code];
    if (!a) return 0;
    const bool letter = a >= 'a' && a <= 'z';
    const bool upper = letter ? ((shift_down != 0u) != (caps_lock != 0u)) : (shift_down != 0u);
    return static_cast<uint8_t>(upper ? b : a);
}
} // namespace

extern "C" void koronos_console_input_push(uint8_t byte) { push(byte); }
extern "C" int koronos_console_input_pop(void) {
    const uint32_t t = tail;
    if (t == head) return -1;
    const uint8_t value = ring[t];
    tail = (t + 1u) % CAP;
    return static_cast<int>(value);
}
extern "C" uint32_t koronos_console_input_available(void) { return (head + CAP - tail) % CAP; }
extern "C" uint32_t koronos_console_input_dropped(void) { return dropped; }
extern "C" int koronos_console_input_get(void) {
    for (;;) {
        const int value = koronos_console_input_pop();
        if (value >= 0) return value;
        __asm__ volatile("sti; hlt; cli" ::: "memory");
    }
}

/* COM1 receive (IRQ4): retain serial-console input alongside PS/2 input. */
extern "C" void koronos_console_input_irq(void) {
    for (uint32_t guard = 0; guard < 64u; ++guard) {
        const uint8_t lsr = in8(0x3FDu);
        if ((lsr & 0x01u) == 0u) break;
        push(in8(0x3F8u));
    }
    out8(0x20u, 0x20u);
}

/* AT/PS2 set-1 keyboard (IRQ1). The scheduler yield software gate is now 0xF1,
 * leaving hardware vector 0x21 free for keyboard input. */
extern "C" void koronos_keyboard_input_irq(void) {
    const uint8_t code = in8(0x60u);
    if (code == 0x2Au || code == 0x36u) shift_down = 1u;
    else if (code == 0xAAu || code == 0xB6u) shift_down = 0u;
    else if (code == 0x3Au) caps_lock = caps_lock ? 0u : 1u;
    else if ((code & 0x80u) == 0u) {
        const uint8_t byte = translate_scancode(code);
        if (byte) push(byte);
    }
    out8(0x20u, 0x20u);
}

extern "C" void koronos_console_start(void) {
    out8(0x3F9u, 0x01u);  // COM1 RX interrupt
    out8(0x3FCu, 0x0Bu);  // DTR | RTS | OUT2
    for (uint32_t guard = 0; guard < 64u; ++guard) {
        if ((in8(0x3FDu) & 0x01u) == 0u) break;
        (void)in8(0x3F8u);
    }
    /* Unmask IRQ0 timer, IRQ1 PS/2 keyboard and IRQ4 COM1 receive. */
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
        if (byte == '\r' || byte == '\n') {
            echo_byte('\r'); echo_byte('\n'); break;
        }
        if (byte == 0x7Fu || byte == 0x08u) {
            if (used > 0u) { --used; echo_byte('\b'); echo_byte(' '); echo_byte('\b'); }
            continue;
        }
        if (byte < 0x20u) continue;
        dst[used++] = byte;
        echo_byte(byte);
    }
    return static_cast<int64_t>(used);
}
