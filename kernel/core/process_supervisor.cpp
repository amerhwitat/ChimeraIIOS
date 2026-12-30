#include "chimera/process_supervisor.h"
#include "chimera/process.h"

namespace {
constexpr uint32_t MAX_SUPERVISED = 16u;
struct Entry {
    uint32_t pid;
    koronos_supervisor_role role;
    int32_t exit_status;
    bool ready;
    bool exited;
};
Entry entries[MAX_SUPERVISED];
uint32_t entry_count = 0;
bool initialized = false;

int32_t find_pid(uint32_t pid) {
    for (uint32_t i = 0; i < entry_count; ++i)
        if (entries[i].pid == pid) return static_cast<int32_t>(i);
    return -1;
}
int32_t find_role(koronos_supervisor_role role) {
    for (uint32_t i = 0; i < entry_count; ++i)
        if (entries[i].role == role) return static_cast<int32_t>(i);
    return -1;
}
}

extern "C" void koronos_supervisor_init(void) {
    for (uint32_t i = 0; i < MAX_SUPERVISED; ++i) entries[i] = {};
    entry_count = 0;
    initialized = true;
}

extern "C" int koronos_supervisor_register(uint32_t pid, koronos_supervisor_role role) {
    if (!initialized || !pid || role < KORONOS_SUPERVISOR_INIT ||
        role > KORONOS_SUPERVISOR_INPUT || find_pid(pid) >= 0 ||
        find_role(role) >= 0 || entry_count >= MAX_SUPERVISED) return -1;
    chimera_process_image process{};
    if (chimera_process_get(pid, &process) != 0 ||
        process.state != CHIMERA_PROCESS_RUNNING) return -2;
    entries[entry_count++] = {pid, role, 0, false, false};
    return 0;
}

extern "C" int koronos_supervisor_mark_ready(uint32_t pid) {
    const int32_t index = find_pid(pid);
    if (!initialized || index < 0 || entries[index].exited) return -1;
    chimera_process_image process{};
    if (chimera_process_get(pid, &process) != 0 ||
        process.state != CHIMERA_PROCESS_RUNNING) return -2;
    entries[index].ready = true;
    return 0;
}

extern "C" int koronos_supervisor_note_exit(uint32_t pid, int32_t exit_status) {
    const int32_t index = find_pid(pid);
    if (!initialized || index < 0 || entries[index].exited) return -1;
    entries[index].exit_status = exit_status;
    entries[index].exited = true;
    entries[index].ready = false;
    return 0;
}

extern "C" int koronos_supervisor_can_start_desktop(void) {
    const int32_t init = find_role(KORONOS_SUPERVISOR_INIT);
    const int32_t display = find_role(KORONOS_SUPERVISOR_DISPLAY);
    const int32_t input = find_role(KORONOS_SUPERVISOR_INPUT);
    return initialized && init >= 0 && display >= 0 && input >= 0 &&
        entries[init].ready && !entries[init].exited &&
        entries[display].ready && !entries[display].exited &&
        entries[input].ready && !entries[input].exited;
}

extern "C" int koronos_supervisor_text_fallback_active(void) {
    const int32_t init = find_role(KORONOS_SUPERVISOR_INIT);
    return initialized && init >= 0 && entries[init].ready &&
        !entries[init].exited && !koronos_supervisor_can_start_desktop();
}

extern "C" koronos_supervisor_state koronos_supervisor_get_state(void) {
    if (!initialized) return KORONOS_SUPERVISOR_COLD;
    const int32_t init = find_role(KORONOS_SUPERVISOR_INIT);
    if (init < 0) return KORONOS_SUPERVISOR_COLD;
    if (entries[init].exited) return KORONOS_SUPERVISOR_INIT_FAILED;
    if (!entries[init].ready) return KORONOS_SUPERVISOR_INIT_STARTING;
    if (koronos_supervisor_can_start_desktop()) return KORONOS_SUPERVISOR_DESKTOP_READY;
    return KORONOS_SUPERVISOR_TEXT_FALLBACK;
}
