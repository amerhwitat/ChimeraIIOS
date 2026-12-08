#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Native Koronos network interface.
 *
 * This is the freestanding kernel-side NIC/API layer. It drives real PCI
 * adapters (Intel E1000 family and legacy virtio-net) through MMIO/IO BARs and
 * DMA descriptor rings, and exposes one configuration surface to the Live,
 * Installer, Recovery and Installed targets.
 *
 * The kernel runs its own Ethernet/ARP/IPv4/UDP/DHCP/DNS client for the
 * acceptance gate; it does not call Linux userspace tools. */

enum koronos_net_target : uint32_t {
    KORONOS_NET_TARGET_LIVE = 0,
    KORONOS_NET_TARGET_INSTALLER = 1,
    KORONOS_NET_TARGET_RECOVERY = 2,
    KORONOS_NET_TARGET_INSTALLED = 3
};

enum koronos_net_driver : uint32_t {
    KORONOS_NET_DRIVER_NONE = 0,
    KORONOS_NET_DRIVER_E1000 = 1,
    KORONOS_NET_DRIVER_VIRTIO = 2,
    KORONOS_NET_DRIVER_VMXNET3 = 3
};

#define KORONOS_NET_NAME_MAX 20u
#define KORONOS_NET_MAC_LEN 6u

struct koronos_net_info {
    uint32_t present;
    uint32_t implemented;
    uint32_t driver;          /* enum koronos_net_driver */
    uint32_t pci_bus;
    uint32_t pci_device;
    uint32_t pci_function;
    uint16_t vendor_id;
    uint16_t device_id;
    uint32_t bar;
    uint32_t link_up;
    uint32_t speed_mbps;
    uint8_t mac[KORONOS_NET_MAC_LEN];
    char driver_name[KORONOS_NET_NAME_MAX];
    char adapter[KORONOS_NET_NAME_MAX];
};

struct koronos_net_config {
    uint32_t valid;
    uint32_t target;
    uint32_t link_up;
    uint32_t mtu;
    uint8_t mac[KORONOS_NET_MAC_LEN];
    uint8_t ip[4];
    uint8_t netmask[4];
    uint8_t gateway[4];
    uint8_t dns[4];
    uint32_t lease_seconds;
    uint8_t server_id[4];
    uint32_t dhcp_ok;
    uint32_t dns_ok;
    uint8_t dns_answer[4];
};

int koronos_native_net_init(void);
const struct koronos_net_info *koronos_native_net_info(void);
const struct koronos_net_config *koronos_native_net_config(void);

/* Target policy, mirroring config/network/nic-boot-targets.json. */
int koronos_native_net_policy(uint32_t target, uint32_t *dhcp_allowed,
                              uint32_t *writes_allowed,
                              uint32_t *requires_nic);
int koronos_native_net_preflight(uint32_t target, uint32_t offline,
                                 struct koronos_net_config *out);

int koronos_native_net_send(const uint8_t *frame, uint32_t length);
int koronos_native_net_recv(uint8_t *frame, uint32_t capacity,
                            uint32_t *length);
int koronos_native_net_dhcp(struct koronos_net_config *out);
int koronos_native_net_dns(const struct koronos_net_config *config,
                           const char *name, uint8_t out[4]);

/* Boot gate used by tools/runtime/check-koronos-native-net.sh. It only runs
 * DHCP/DNS when the ISO stages a module with the "koronos-native-net-gate"
 * token, so ordinary boots never depend on an external network. */
int koronos_native_net_selftest(void);

uint32_t koronos_native_net_tx_packets(void);
uint32_t koronos_native_net_rx_packets(void);
uint32_t koronos_native_net_tx_errors(void);
uint32_t koronos_native_net_rx_errors(void);

#ifdef __cplusplus
}
#endif
