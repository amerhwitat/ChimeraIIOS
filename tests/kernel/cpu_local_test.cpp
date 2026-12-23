#include <assert.h>
#include "chimera/cpu_local.h"

int main() {
    assert(chimera_cpu_local_init(2, 7) == 0);
    assert(chimera_cpu_local_count() == 2);
    assert(chimera_cpu_local_id_from_apic(7) == 0);
    assert(chimera_cpu_local_id_from_apic(9) == -1);
    assert(chimera_cpu_local_register_ap(1, 9) == 0);
    assert(chimera_cpu_local_register_ap(1, 10) == -3);
    assert(chimera_cpu_local_register_ap(1, 7) == -2);
    assert(chimera_cpu_local_id_from_apic(9) == 1);
    assert(chimera_cpu_local_bind(0) == 0);
    assert(chimera_cpu_local_current() == chimera_cpu_local_by_id(0));
    assert(chimera_cpu_local_bind(1) == 0);
    assert(chimera_cpu_local_current() == chimera_cpu_local_by_id(1));
    assert(chimera_cpu_local_current()->logical_id == 1);
    assert(chimera_cpu_local_current()->apic_id == 9);
    assert(chimera_cpu_local_init(0, 0) == -1);
    assert(chimera_cpu_local_init(CHIMERA_CPU_LOCAL_MAX_CPUS + 1, 0) == -1);
    return 0;
}
