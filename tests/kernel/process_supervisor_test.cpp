#include "chimera/process_supervisor.h"
#include "chimera/process.h"
#include <assert.h>
#include <stdio.h>

namespace {
chimera_process_image processes[8]{};
}
extern "C" int chimera_process_get(uint32_t pid, chimera_process_image* out) {
    if (!out || pid == 0 || pid >= 8 || processes[pid].pid != pid) return -1;
    *out = processes[pid];
    return 0;
}

int main() {
    koronos_supervisor_init();
    assert(koronos_supervisor_get_state() == KORONOS_SUPERVISOR_COLD);
    processes[1].pid = 1; processes[1].state = CHIMERA_PROCESS_RUNNING;
    assert(koronos_supervisor_register(1, KORONOS_SUPERVISOR_INIT) == 0);
    assert(koronos_supervisor_register(1, KORONOS_SUPERVISOR_DISPLAY) == -1);
    assert(koronos_supervisor_get_state() == KORONOS_SUPERVISOR_INIT_STARTING);
    assert(koronos_supervisor_can_start_desktop() == 0);
    assert(koronos_supervisor_mark_ready(1) == 0);
    assert(koronos_supervisor_get_state() == KORONOS_SUPERVISOR_TEXT_FALLBACK);
    assert(koronos_supervisor_text_fallback_active() == 1);

    processes[2].pid = 2; processes[2].state = CHIMERA_PROCESS_RUNNING;
    processes[3].pid = 3; processes[3].state = CHIMERA_PROCESS_RUNNING;
    assert(koronos_supervisor_register(2, KORONOS_SUPERVISOR_DISPLAY) == 0);
    assert(koronos_supervisor_register(3, KORONOS_SUPERVISOR_INPUT) == 0);
    assert(koronos_supervisor_mark_ready(2) == 0);
    assert(koronos_supervisor_can_start_desktop() == 0);
    assert(koronos_supervisor_mark_ready(3) == 0);
    assert(koronos_supervisor_can_start_desktop() == 1);
    assert(koronos_supervisor_get_state() == KORONOS_SUPERVISOR_DESKTOP_READY);
    assert(koronos_supervisor_text_fallback_active() == 0);

    assert(koronos_supervisor_note_exit(2, -9) == 0);
    assert(koronos_supervisor_can_start_desktop() == 0);
    assert(koronos_supervisor_get_state() == KORONOS_SUPERVISOR_TEXT_FALLBACK);
    assert(koronos_supervisor_mark_ready(2) == -1);
    assert(koronos_supervisor_note_exit(1, -10) == 0);
    assert(koronos_supervisor_get_state() == KORONOS_SUPERVISOR_INIT_FAILED);
    puts("Koronos process-supervision readiness gate: PASS");
    return 0;
}
