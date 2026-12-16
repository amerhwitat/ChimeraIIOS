#include "chimera/process.h"

namespace {
constexpr uint32_t MAX_SEGMENTS = 16;
constexpr uint64_t PAGE = 4096;
constexpr uint32_t PT_LOAD = 1;
constexpr uint32_t PF_W = 2;
constexpr uint32_t PF_X = 1;

struct Slot {
    chimera_process_image image{};
    uint32_t parent_pid = 0;
    int32_t exit_status = 0;
    bool used = false;
};

Slot slots[CHIMERA_PROCESS_MAX];
uint32_t next_pid = 1;
uint32_t count = 0;

static bool add_ok(uint64_t a, uint64_t b, uint64_t* out) {
    if (a > UINT64_MAX - b) return false;
    *out = a + b;
    return true;
}
static uint64_t down(uint64_t x) { return x & ~(PAGE - 1); }
static bool up(uint64_t x, uint64_t* out) {
    if (x > UINT64_MAX - (PAGE - 1)) return false;
    *out = (x + PAGE - 1) & ~(PAGE - 1);
    return true;
}
static bool in(uint64_t offset, uint64_t length, uint64_t size) {
    uint64_t end = 0;
    return add_ok(offset, length, &end) && end <= size;
}
static int32_t find_slot(uint32_t pid) {
    if (!pid) return -1;
    for (uint32_t i = 0; i < CHIMERA_PROCESS_MAX; ++i) {
        if (slots[i].used && slots[i].image.pid == pid) return static_cast<int32_t>(i);
    }
    return -1;
}
static bool terminal(chimera_process_state state) {
    return state == CHIMERA_PROCESS_EXITED || state == CHIMERA_PROCESS_FAULTED;
}
static bool valid_transition(chimera_process_state from, chimera_process_state to) {
    if (from == to) return true;
    switch (from) {
        case CHIMERA_PROCESS_ADMITTED:
            return to == CHIMERA_PROCESS_READY || to == CHIMERA_PROCESS_RUNNING ||
                   to == CHIMERA_PROCESS_FAULTED;
        case CHIMERA_PROCESS_READY:
            return to == CHIMERA_PROCESS_RUNNING || to == CHIMERA_PROCESS_FAULTED;
        case CHIMERA_PROCESS_RUNNING:
            return to == CHIMERA_PROCESS_READY || to == CHIMERA_PROCESS_BLOCKED ||
                   to == CHIMERA_PROCESS_EXITED || to == CHIMERA_PROCESS_FAULTED;
        case CHIMERA_PROCESS_BLOCKED:
            return to == CHIMERA_PROCESS_READY || to == CHIMERA_PROCESS_EXITED ||
                   to == CHIMERA_PROCESS_FAULTED;
        case CHIMERA_PROCESS_EXITED:
        case CHIMERA_PROCESS_FAULTED:
        case CHIMERA_PROCESS_EMPTY:
        default:
            return false;
    }
}
static int admit_elf(const void* image, uint64_t size, uint16_t machine, uint64_t stack,
                     chimera_process_image* out, uint32_t parent_pid) {
    if (!image || !out || stack < PAGE) return -1;
    if (!koronos_elf64_validate(image, size, machine)) return -2;
    if (parent_pid && find_slot(parent_pid) < 0) return -11;

    const auto* h = static_cast<const koronos_elf64_ehdr*>(image);
    const auto* ph = reinterpret_cast<const koronos_elf64_phdr*>(
        static_cast<const uint8_t*>(image) + h->e_phoff);
    chimera_process_image p{};
    p.entry = h->e_entry;
    p.user_stack_top = down(stack);
    uint32_t n = 0;
    uint64_t low = UINT64_MAX, high = 0;
    bool entry_executable = false;

    for (uint16_t i = 0; i < h->e_phnum; ++i) {
        const auto& s = ph[i];
        if (s.p_type != PT_LOAD) continue;
        if (s.p_memsz < s.p_filesz || !in(s.p_offset, s.p_filesz, size)) return -3;
        uint64_t end = 0;
        if (!add_ok(s.p_vaddr, s.p_memsz, &end) || s.p_memsz == 0 ||
            s.p_vaddr >= stack || end > stack) return -4;
        if (s.p_align && (s.p_align & (s.p_align - 1))) return -5;
        if (n >= MAX_SEGMENTS) return -6;
        if ((s.p_flags & (PF_W | PF_X)) == (PF_W | PF_X)) return -7;
        if ((s.p_flags & PF_X) && p.entry >= s.p_vaddr && p.entry < end) entry_executable = true;
        auto& d = p.segments[n++];
        d.file_offset = s.p_offset;
        d.virtual_address = down(s.p_vaddr);
        d.file_size = s.p_filesz;
        d.memory_size = s.p_memsz + (s.p_vaddr - d.virtual_address);
        d.flags = s.p_flags;
        d.align = s.p_align ? s.p_align : PAGE;
        if (d.virtual_address < low) low = d.virtual_address;
        uint64_t aligned_end = 0;
        if (!up(end, &aligned_end)) return -8;
        if (aligned_end > high) high = aligned_end;
    }
    if (!n || p.entry < low || p.entry >= high || !entry_executable) return -9;

    p.segment_count = n;
    p.image_low = low;
    p.image_high = high;
    for (uint32_t i = 0; i < CHIMERA_PROCESS_MAX; ++i) {
        if (!slots[i].used) {
            p.pid = next_pid++;
            if (!next_pid) next_pid = 1;
            p.state = CHIMERA_PROCESS_ADMITTED;
            slots[i] = Slot{};
            slots[i].image = p;
            slots[i].parent_pid = parent_pid;
            slots[i].used = true;
            ++count;
            *out = p;
            return static_cast<int>(p.pid);
        }
    }
    return -10;
}
} // namespace

extern "C" int chimera_process_init(void) {
    for (uint32_t i = 0; i < CHIMERA_PROCESS_MAX; ++i) slots[i] = Slot{};
    next_pid = 1;
    count = 0;
    return 0;
}
extern "C" int chimera_process_admit_elf(const void* image, uint64_t size, uint16_t machine,
                                           uint64_t stack, chimera_process_image* out) {
    return admit_elf(image, size, machine, stack, out, 0);
}
extern "C" int chimera_process_admit_child_elf(uint32_t parent_pid, const void* image,
                                                 uint64_t size, uint16_t machine, uint64_t stack,
                                                 chimera_process_image* out) {
    if (!parent_pid) return -1;
    const int32_t parent = find_slot(parent_pid);
    if (parent < 0 || terminal(static_cast<chimera_process_state>(slots[parent].image.state))) return -2;
    return admit_elf(image, size, machine, stack, out, parent_pid);
}
extern "C" int chimera_process_get(uint32_t pid, chimera_process_image* out) {
    if (!out || !pid) return -1;
    const int32_t i = find_slot(pid);
    if (i < 0) return -2;
    *out = slots[i].image;
    return 0;
}
extern "C" int chimera_process_set_state(uint32_t pid, chimera_process_state state) {
    if (!pid || state < CHIMERA_PROCESS_ADMITTED || state > CHIMERA_PROCESS_FAULTED) return -1;
    const int32_t i = find_slot(pid);
    if (i < 0) return -2;
    auto& current = slots[i].image.state;
    if (!valid_transition(static_cast<chimera_process_state>(current), state)) return -3;
    current = state;
    return 0;
}
extern "C" int chimera_process_exit(uint32_t pid, int32_t status) {
    const int32_t i = find_slot(pid);
    if (i < 0) return -1;
    auto& slot = slots[i];
    if (terminal(static_cast<chimera_process_state>(slot.image.state))) return -2;
    if (!valid_transition(static_cast<chimera_process_state>(slot.image.state), CHIMERA_PROCESS_EXITED))
        return -3;
    slot.exit_status = status;
    slot.image.state = CHIMERA_PROCESS_EXITED;
    return 0;
}
extern "C" int chimera_process_fault(uint32_t pid, int32_t reason) {
    const int32_t i = find_slot(pid);
    if (i < 0) return -1;
    auto& slot = slots[i];
    if (terminal(static_cast<chimera_process_state>(slot.image.state))) return -2;
    slot.exit_status = reason;
    slot.image.state = CHIMERA_PROCESS_FAULTED;
    return 0;
}
/* Nonblocking wait primitive: 1 means the child is still live (the caller
 * must block through a real scheduler); 0 means status was copied and the
 * terminal child slot was reaped. No scheduler blocking is implied here. */
extern "C" int chimera_process_try_wait(uint32_t parent_pid, uint32_t child_pid,
                                         int32_t* status) {
    if (!parent_pid || !child_pid || !status || parent_pid == child_pid) return -1;
    const int32_t i = find_slot(child_pid);
    if (i < 0 || slots[i].parent_pid != parent_pid) return -2;
    auto& slot = slots[i];
    if (!terminal(static_cast<chimera_process_state>(slot.image.state))) return 1;
    *status = slot.exit_status;
    slot = Slot{};
    if (count) --count;
    return 0;
}
extern "C" uint32_t chimera_process_count(void) { return count; }
