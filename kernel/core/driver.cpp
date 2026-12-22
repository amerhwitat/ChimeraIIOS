#include "chimera/driver.h"
#include "chimera/device.h"
#include <stddef.h>

static chimera_driver_descriptor g_drivers[256];
static uint32_t g_count = 0;
static int g_last_probe_count = 0;

/* A descriptor without a probe callback is inventory metadata, not a driver.
 * Match only the transport and exact identifiers that a real implementation
 * can initialize. PCI enumeration records bus=CHM_BUS_PCI. */
static int match(const chimera_driver_descriptor *d, const chimera_device *x) {
    if (!d || !x || !d->probe) return 0;
    if (d->bus != x->bus) return 0;
    if (d->vendor_id != 0xFFFFu && d->vendor_id != x->vendor_id) return 0;
    if (d->device_id != 0xFFFFu && d->device_id != x->device_id) return 0;
    if (d->match_class && d->match_class != x->class_code) return 0;
    if (d->match_subclass && d->match_subclass != x->subclass) return 0;
    if (d->match_prog_if && d->match_prog_if != x->prog_if) return 0;
    return 1;
}

extern "C" int chimera_driver_register(const chimera_driver_descriptor *d) {
    if (!d || d->abi_version != KORONOS_DRIVER_ABI || !d->name || g_count >= 256) return -1;
    g_drivers[g_count++] = *d;
    return 0;
}

extern "C" const chimera_driver_registry *chimera_driver_registry_snapshot() {
    static chimera_driver_registry registry{0, 256, g_drivers};
    registry.count = g_count;
    return &registry;
}

/* Probe performs the hardware-specific initialization once. A failed probe
 * remains failed and does not prevent another exact-match driver from trying. */
extern "C" int chimera_driver_probe_all() {
    chimera_device_inventory inventory{};
    const int count = chimera_hardware_enumerate_devices(&inventory);
    if (count < 0) return count;
    g_last_probe_count = 0;

    for (uint32_t i = 0; i < inventory.count; ++i) {
        const chimera_device *device = &inventory.devices[i];
        for (uint32_t j = 0; j < g_count; ++j) {
            chimera_driver_descriptor *driver = &g_drivers[j];
            /* A successfully initialized device stays bound across later
               registry passes; never reset a live driver to PROBED twice. */
            if (driver->state == 2u || driver->state == 3u) {
                ++g_last_probe_count;
                continue;
            }
            if (!match(driver, device)) continue;
            if (driver->probe(device) == 0) {
                driver->state = 2; /* probed, not yet active */
                ++g_last_probe_count;
                break;
            }
            driver->state = 5; /* probe failed; never claim the device */
        }
    }
    return g_last_probe_count;
}

/* Start only devices that completed a successful probe. Do not call probe a
 * second time with a null device pointer. */
extern "C" int chimera_driver_start_all() {
    int started = 0;
    for (uint32_t i = 0; i < g_count; ++i) {
        chimera_driver_descriptor *driver = &g_drivers[i];
        if (driver->state == 2 && driver->probe) {
            driver->state = 3;
            ++started;
        }
    }
    return started;
}
