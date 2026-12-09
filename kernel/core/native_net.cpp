#include "chimera/native_net.h"
#include "chimera/multiboot_modules.h"

/* Native Koronos NIC driver and network client.
 *
 * Hardware paths implemented here:
 *   - Intel 82540EM/82545EM/82574 (E1000 family): PCI memory BAR, MMIO reset,
 *     bus-master enable, RX/TX descriptor rings, link and MAC reporting.
 *   - Legacy virtio-net PCI: RX/TX virtqueues, MAC and link from device config.
 *
 * Above the NIC, a small Ethernet/ARP/IPv4/UDP stack provides a DHCP client and
 * a DNS A-record query. The acceptance gate uses QEMU's user-mode network so
 * TX, RX, DHCP and DNS are exercised end to end inside the kernel.
 *
 * Everything here is freestanding: no allocation, no libc, no Linux syscalls. */

namespace {

constexpr uint32_t MAX_FRAME = 2048u;
constexpr uint32_t E1000_RX_COUNT = 8u;
constexpr uint32_t E1000_TX_COUNT = 8u;
constexpr uint32_t VIRTIO_QUEUE_SIZE = 8u;

/* ---------------------------------------------------------------- port I/O */
static inline void out8_(uint16_t port, uint8_t value) {
    __asm__ volatile("outb %0, %1" : : "a"(value), "Nd"(port));
}
static inline void out16_(uint16_t port, uint16_t value) {
    __asm__ volatile("outw %0, %1" : : "a"(value), "Nd"(port));
}
static inline void out32_(uint16_t port, uint32_t value) {
    __asm__ volatile("outl %0, %1" : : "a"(value), "Nd"(port));
}
static inline uint8_t in8_(uint16_t port) {
    uint8_t value = 0;
    __asm__ volatile("inb %1, %0" : "=a"(value) : "Nd"(port));
    return value;
}
static inline uint16_t in16_(uint16_t port) {
    uint16_t value = 0;
    __asm__ volatile("inw %1, %0" : "=a"(value) : "Nd"(port));
    return value;
}
static inline uint32_t in32_(uint16_t port) {
    uint32_t value = 0;
    __asm__ volatile("inl %1, %0" : "=a"(value) : "Nd"(port));
    return value;
}
static inline void fence_() { __asm__ volatile("mfence" ::: "memory"); }
static inline void pause_() { __asm__ volatile("pause" ::: "memory"); }

/* ----------------------------------------------------------------- logging */
static char log_line_[224];
static uint32_t log_len_;

static void log_char_(char c) {
    /* Debug console (QEMU -debugcon) plus COM1 so VMware/CI serial captures
     * carry the same evidence as QEMU. */
    out8_(0xE9, static_cast<uint8_t>(c));
    for (uint32_t spins = 0; spins < 100000u; ++spins) {
        if (in8_(0x3FDu) & 0x20u) break;
    }
    out8_(0x3F8, static_cast<uint8_t>(c));
}
static void log_text_(const char *text) {
    while (text && *text) log_char_(*text++);
}
static void line_begin_(const char *prefix) {
    log_len_ = 0;
    while (prefix && *prefix && log_len_ + 1u < sizeof(log_line_))
        log_line_[log_len_++] = *prefix++;
}
static void line_add_(const char *text) {
    while (text && *text && log_len_ + 1u < sizeof(log_line_))
        log_line_[log_len_++] = *text++;
}
static void line_u32_(uint32_t value) {
    char digits[10];
    uint32_t n = 0;
    if (value == 0) digits[n++] = '0';
    while (value && n < sizeof(digits)) {
        digits[n++] = static_cast<char>('0' + (value % 10u));
        value /= 10u;
    }
    while (n && log_len_ + 1u < sizeof(log_line_)) log_line_[log_len_++] = digits[--n];
}
static void line_hex8_(uint8_t value) {
    const char *hex = "0123456789abcdef";
    if (log_len_ + 2u >= sizeof(log_line_)) return;
    log_line_[log_len_++] = hex[(value >> 4) & 0xFu];
    log_line_[log_len_++] = hex[value & 0xFu];
}
static void line_mac_(const uint8_t *mac) {
    for (uint32_t i = 0; i < KORONOS_NET_MAC_LEN; ++i) {
        if (i) line_add_(":");
        line_hex8_(mac[i]);
    }
}
static void line_ip_(const uint8_t *ip) {
    for (uint32_t i = 0; i < 4u; ++i) {
        if (i) line_add_(".");
        line_u32_(ip[i]);
    }
}
static void line_end_() {
    if (log_len_ + 1u >= sizeof(log_line_)) log_len_ = sizeof(log_line_) - 2u;
    log_line_[log_len_++] = '\n';
    log_line_[log_len_] = 0;
    log_text_(log_line_);
}

/* -------------------------------------------------------------- memory ops */
static void memory_set_(uint8_t *target, uint8_t value, uint32_t count) {
    for (uint32_t i = 0; i < count; ++i) target[i] = value;
}
static void memory_copy_(uint8_t *target, const uint8_t *source, uint32_t count) {
    for (uint32_t i = 0; i < count; ++i) target[i] = source[i];
}
static bool memory_equal_(const uint8_t *left, const uint8_t *right, uint32_t count) {
    for (uint32_t i = 0; i < count; ++i) if (left[i] != right[i]) return false;
    return true;
}
static uint32_t string_length_(const char *text) {
    uint32_t n = 0;
    while (text && text[n]) ++n;
    return n;
}
static bool has_token_(const char *text, const char *token) {
    if (!text || !token) return false;
    const uint32_t length = string_length_(token);
    for (uint32_t i = 0; text[i]; ++i) {
        uint32_t j = 0;
        while (j < length && text[i + j] == token[j]) ++j;
        if (j == length) return true;
    }
    return false;
}
static uint16_t read_be16_(const uint8_t *p) {
    return static_cast<uint16_t>((static_cast<uint16_t>(p[0]) << 8) | p[1]);
}
static uint32_t read_be32_(const uint8_t *p) {
    return (static_cast<uint32_t>(p[0]) << 24) | (static_cast<uint32_t>(p[1]) << 16) |
           (static_cast<uint32_t>(p[2]) << 8) | p[3];
}
static void write_be16_(uint8_t *p, uint16_t value) {
    p[0] = static_cast<uint8_t>(value >> 8);
    p[1] = static_cast<uint8_t>(value);
}
static void write_be32_(uint8_t *p, uint32_t value) {
    p[0] = static_cast<uint8_t>(value >> 24);
    p[1] = static_cast<uint8_t>(value >> 16);
    p[2] = static_cast<uint8_t>(value >> 8);
    p[3] = static_cast<uint8_t>(value);
}

/* ------------------------------------------------------------------- state */
static struct koronos_net_info g_info;
static struct koronos_net_config g_config;
static int g_init_state = 0;
static uint32_t g_tx_packets = 0;
static uint32_t g_rx_packets = 0;
static uint32_t g_tx_errors = 0;
static uint32_t g_rx_errors = 0;

static uint32_t g_dhcp_xid = 0x4B4F4E49u;
static uint32_t pci_read_(uint8_t bus, uint8_t device, uint8_t function, uint8_t offset) {
    const uint32_t address = 0x80000000u | (static_cast<uint32_t>(bus) << 16) |
                             (static_cast<uint32_t>(device) << 11) |
                             (static_cast<uint32_t>(function) << 8) | (offset & 0xFCu);
    out32_(0xCF8u, address);
    return in32_(0xCFCu);
}
static void pci_write_(uint8_t bus, uint8_t device, uint8_t function, uint8_t offset, uint32_t value) {
    const uint32_t address = 0x80000000u | (static_cast<uint32_t>(bus) << 16) |
                             (static_cast<uint32_t>(device) << 11) |
                             (static_cast<uint32_t>(function) << 8) | (offset & 0xFCu);
    out32_(0xCF8u, address);
    out32_(0xCFCu, value);
}
static bool pci_enable_mem_busmaster_(uint8_t bus, uint8_t device, uint8_t function) {
    const uint32_t command = pci_read_(bus, device, function, 0x04u);
    pci_write_(bus, device, function, 0x04u, command | 0x2u | 0x4u);
    return true;
}
static bool pci_memory_bar_(uint8_t bus, uint8_t device, uint8_t function,
                            uint8_t offset, uint32_t *address) {
    const uint32_t bar = pci_read_(bus, device, function, offset);
    if (bar & 1u) return false;
    uint64_t base = bar & 0xFFFFFFF0u;
    if (((bar >> 1u) & 3u) == 2u) {
        const uint32_t high = pci_read_(bus, device, function,
                                        static_cast<uint8_t>(offset + 4u));
        base |= static_cast<uint64_t>(high) << 32;
    }
    if (base == 0 || base >= 0x100000000ull) return false;
    *address = static_cast<uint32_t>(base);
    return true;
}

/* --------------------------------------------------------------- E1000 NIC */
constexpr uint16_t INTEL_VENDOR = 0x8086u;
constexpr uint16_t E1000_82540 = 0x100Eu;
constexpr uint16_t E1000_82545 = 0x100Fu;
constexpr uint16_t E1000_82574 = 0x10D3u;

constexpr uint32_t E1000_CTRL = 0x00000u;
constexpr uint32_t E1000_STATUS = 0x00008u;
constexpr uint32_t E1000_ICR = 0x000C0u;
constexpr uint32_t E1000_IMC = 0x000D8u;
constexpr uint32_t E1000_RCTL = 0x00100u;
constexpr uint32_t E1000_TCTL = 0x00400u;
constexpr uint32_t E1000_TIPG = 0x00410u;
constexpr uint32_t E1000_RDBAL = 0x02800u;
constexpr uint32_t E1000_RDBAH = 0x02804u;
constexpr uint32_t E1000_RDLEN = 0x02808u;
constexpr uint32_t E1000_RDH = 0x02810u;
constexpr uint32_t E1000_RDT = 0x02818u;
constexpr uint32_t E1000_TDBAL = 0x03800u;
constexpr uint32_t E1000_TDBAH = 0x03804u;
constexpr uint32_t E1000_TDLEN = 0x03808u;
constexpr uint32_t E1000_TDH = 0x03810u;
constexpr uint32_t E1000_TDT = 0x03818u;
constexpr uint32_t E1000_MTA = 0x05200u;
constexpr uint32_t E1000_RAL = 0x05400u;
constexpr uint32_t E1000_RAH = 0x05404u;

constexpr uint32_t E1000_CTRL_RST = 1u << 26;
constexpr uint32_t E1000_CTRL_SLU = 1u << 6;
constexpr uint32_t E1000_CTRL_ASDE = 1u << 5;
constexpr uint32_t E1000_STATUS_LU = 1u << 1;

constexpr uint32_t E1000_RCTL_EN = 1u << 1;
constexpr uint32_t E1000_RCTL_BAM = 1u << 15;
constexpr uint32_t E1000_RCTL_SECRC = 1u << 26;
constexpr uint32_t E1000_TCTL_EN = 1u << 1;
constexpr uint32_t E1000_TCTL_PSP = 1u << 3;

constexpr uint8_t E1000_TXD_CMD_EOP = 0x01u;
constexpr uint8_t E1000_TXD_CMD_IFCS = 0x02u;
constexpr uint8_t E1000_TXD_CMD_RS = 0x08u;
constexpr uint8_t E1000_TXD_STAT_DD = 0x01u;
constexpr uint8_t E1000_RXD_STAT_DD = 0x01u;

struct E1000RxDesc {
    uint64_t address;
    uint16_t length;
    uint16_t checksum;
    uint8_t status;
    uint8_t errors;
    uint16_t special;
};
struct E1000TxDesc {
    uint64_t address;
    uint16_t length;
    uint8_t cso;
    uint8_t command;
    uint8_t status;
    uint8_t css;
    uint16_t special;
};

alignas(16) static E1000RxDesc e1000_rx_ring_[E1000_RX_COUNT];
alignas(16) static E1000TxDesc e1000_tx_ring_[E1000_TX_COUNT];
alignas(16) static uint8_t e1000_rx_buffers_[E1000_RX_COUNT][MAX_FRAME];
alignas(16) static uint8_t e1000_tx_buffer_[MAX_FRAME];
static volatile uint8_t *e1000_mmio_ = nullptr;
static uint32_t e1000_rx_tail_ = 0;
static uint32_t e1000_tx_tail_ = 0;
static bool e1000_ready_ = false;

static uint32_t e1000_read_(uint32_t reg) {
    return *reinterpret_cast<volatile uint32_t *>(e1000_mmio_ + reg);
}
static void e1000_write_(uint32_t reg, uint32_t value) {
    *reinterpret_cast<volatile uint32_t *>(e1000_mmio_ + reg) = value;
}
static uint64_t phys_(const void *pointer) {
    return static_cast<uint64_t>(reinterpret_cast<uintptr_t>(pointer));
}

static bool e1000_reset_and_link_() {
    e1000_write_(E1000_IMC, 0xFFFFFFFFu);
    (void)e1000_read_(E1000_ICR);
    e1000_write_(E1000_CTRL, e1000_read_(E1000_CTRL) | E1000_CTRL_RST);
    uint32_t spins = 0;
    while ((e1000_read_(E1000_CTRL) & E1000_CTRL_RST) && spins++ < 20000000u) pause_();
    if (e1000_read_(E1000_CTRL) & E1000_CTRL_RST) return false;

    e1000_write_(E1000_IMC, 0xFFFFFFFFu);
    (void)e1000_read_(E1000_ICR);
    e1000_write_(E1000_CTRL, e1000_read_(E1000_CTRL) | E1000_CTRL_SLU | E1000_CTRL_ASDE);

    for (uint32_t i = 0; i < 128u; ++i) e1000_write_(E1000_MTA + i * 4u, 0u);
    return true;
}

static bool e1000_wait_link_() {
    for (uint32_t spins = 0; spins < 50000000u; ++spins) {
        if (e1000_read_(E1000_STATUS) & E1000_STATUS_LU) return true;
        pause_();
    }
    return false;
}

static bool e1000_read_mac_(uint8_t mac[6]) {
    const uint32_t low = e1000_read_(E1000_RAL);
    const uint32_t high = e1000_read_(E1000_RAH);
    mac[0] = static_cast<uint8_t>(low);
    mac[1] = static_cast<uint8_t>(low >> 8);
    mac[2] = static_cast<uint8_t>(low >> 16);
    mac[3] = static_cast<uint8_t>(low >> 24);
    mac[4] = static_cast<uint8_t>(high);
    mac[5] = static_cast<uint8_t>(high >> 8);
    bool any = false, all_ff = true;
    for (uint32_t i = 0; i < 6u; ++i) {
        if (mac[i]) any = true;
        if (mac[i] != 0xFFu) all_ff = false;
    }
    return any && !all_ff;
}

static bool e1000_setup_rx_() {
    memory_set_(reinterpret_cast<uint8_t *>(e1000_rx_ring_), 0, sizeof(e1000_rx_ring_));
    for (uint32_t i = 0; i < E1000_RX_COUNT; ++i) {
        e1000_rx_ring_[i].address = phys_(e1000_rx_buffers_[i]);
        e1000_rx_ring_[i].status = 0;
    }
    e1000_write_(E1000_RDBAL, static_cast<uint32_t>(phys_(e1000_rx_ring_) & 0xFFFFFFFFull));
    e1000_write_(E1000_RDBAH, static_cast<uint32_t>(phys_(e1000_rx_ring_) >> 32));
    e1000_write_(E1000_RDLEN, static_cast<uint32_t>(sizeof(e1000_rx_ring_)));
    e1000_write_(E1000_RDH, 0u);
    e1000_write_(E1000_RDT, E1000_RX_COUNT - 1u);
    e1000_write_(E1000_RCTL, E1000_RCTL_EN | E1000_RCTL_BAM | E1000_RCTL_SECRC);
    e1000_rx_tail_ = 0;
    return true;
}

static bool e1000_setup_tx_() {
    memory_set_(reinterpret_cast<uint8_t *>(e1000_tx_ring_), 0, sizeof(e1000_tx_ring_));
    e1000_write_(E1000_TDBAL, static_cast<uint32_t>(phys_(e1000_tx_ring_) & 0xFFFFFFFFull));
    e1000_write_(E1000_TDBAH, static_cast<uint32_t>(phys_(e1000_tx_ring_) >> 32));
    e1000_write_(E1000_TDLEN, static_cast<uint32_t>(sizeof(e1000_tx_ring_)));
    e1000_write_(E1000_TDH, 0u);
    e1000_write_(E1000_TDT, 0u);
    e1000_write_(E1000_TCTL, E1000_TCTL_EN | E1000_TCTL_PSP | (0x10u << 4) | (0x40u << 12));
    e1000_write_(E1000_TIPG, 0x0060200Au);
    e1000_tx_tail_ = 0;
    return true;
}

static bool e1000_init_(uint8_t bus, uint8_t device, uint8_t function,
                        uint16_t device_id) {
    uint32_t bar = 0;
    if (!pci_memory_bar_(bus, device, function, 0x10u, &bar)) return false;
    pci_enable_mem_busmaster_(bus, device, function);
    e1000_mmio_ = reinterpret_cast<volatile uint8_t *>(static_cast<uintptr_t>(bar));
    if (!e1000_reset_and_link_()) {
        line_begin_("[NET ] "); line_add_("E1000 reset failed"); line_end_();
        return false;
    }

    memory_set_(reinterpret_cast<uint8_t *>(&g_info), 0, sizeof(g_info));
    g_info.driver = KORONOS_NET_DRIVER_E1000;
    g_info.implemented = 1;
    g_info.vendor_id = INTEL_VENDOR;
    g_info.device_id = device_id;
    g_info.pci_bus = bus;
    g_info.pci_device = device;
    g_info.pci_function = function;
    g_info.bar = bar;
    const char *name = "e1000";
    const char *adapter = device_id == E1000_82574 ? "Intel 82574L" :
                          device_id == E1000_82545 ? "Intel 82545EM" : "Intel 82540EM";
    uint32_t i = 0;
    while (name[i] && i + 1u < sizeof(g_info.driver_name)) { g_info.driver_name[i] = name[i]; ++i; }
    i = 0;
    while (adapter[i] && i + 1u < sizeof(g_info.adapter)) { g_info.adapter[i] = adapter[i]; ++i; }
    if (!e1000_read_mac_(g_info.mac)) return false;
    g_info.link_up = e1000_wait_link_() ? 1u : 0u;
    const uint32_t speed = (e1000_read_(E1000_STATUS) >> 6) & 3u;
    g_info.speed_mbps = speed == 0u ? 10u : speed == 1u ? 100u : 1000u;
    g_info.present = 1;

    if (!e1000_setup_rx_() || !e1000_setup_tx_()) return false;
    e1000_ready_ = true;
    return true;
}

static int e1000_send_(const uint8_t *frame, uint32_t length) {
    if (!e1000_ready_ || !frame || length == 0 || length > MAX_FRAME) {
        ++g_tx_errors;
        return -1;
    }
    E1000TxDesc *desc = &e1000_tx_ring_[e1000_tx_tail_];
    memory_copy_(e1000_tx_buffer_, frame, length);
    desc->address = phys_(e1000_tx_buffer_);
    desc->length = static_cast<uint16_t>(length);
    desc->cso = 0;
    desc->command = E1000_TXD_CMD_EOP | E1000_TXD_CMD_IFCS | E1000_TXD_CMD_RS;
    desc->status = 0;
    desc->css = 0;
    desc->special = 0;
    fence_();
    const uint32_t slot = e1000_tx_tail_;
    e1000_tx_tail_ = (e1000_tx_tail_ + 1u) % E1000_TX_COUNT;
    e1000_write_(E1000_TDT, e1000_tx_tail_);
    for (uint32_t spins = 0; spins < 50000000u; ++spins) {
        if (e1000_tx_ring_[slot].status & E1000_TXD_STAT_DD) {
            e1000_tx_ring_[slot].status = 0;
            ++g_tx_packets;
            return 0;
        }
        pause_();
    }
    ++g_tx_errors;
    return -1;
}

static int e1000_recv_(uint8_t *frame, uint32_t capacity, uint32_t *length) {
    if (!e1000_ready_ || !frame || !length) return -1;
    E1000RxDesc *desc = &e1000_rx_ring_[e1000_rx_tail_];
    if (!(desc->status & E1000_RXD_STAT_DD)) return 0;
    uint32_t frame_length = desc->length & 0xFFFFu;
    const uint8_t errors = desc->errors;
    if (errors || frame_length < 14u || frame_length > MAX_FRAME) {
        ++g_rx_errors;
        frame_length = 0;
    } else if (frame_length > capacity) {
        ++g_rx_errors;
        frame_length = 0;
    } else {
        memory_copy_(frame, e1000_rx_buffers_[e1000_rx_tail_], frame_length);
        *length = frame_length;
        ++g_rx_packets;
    }
    desc->status = 0;
    desc->length = 0;
    const uint32_t freed = e1000_rx_tail_;
    e1000_rx_tail_ = (e1000_rx_tail_ + 1u) % E1000_RX_COUNT;
    e1000_write_(E1000_RDT, freed);
    fence_();
    return frame_length ? 1 : 0;
}

/* ------------------------------------------------------------ virtio-net */
constexpr uint16_t VIRTIO_VENDOR = 0x1AF4u;
constexpr uint16_t VIRTIO_NET_LEGACY = 0x1000u;
constexpr uint32_t VIRTIO_STATUS_ACK = 1u;
constexpr uint32_t VIRTIO_STATUS_DRIVER = 2u;
constexpr uint32_t VIRTIO_STATUS_DRIVER_OK = 4u;
constexpr uint16_t VIRTIO_NET_F_MAC = 1u << 5;
constexpr uint32_t VIRTIO_NET_F_STATUS = 1u << 16;
constexpr uint16_t VIRTQ_DESC_F_WRITE = 2u;
constexpr uint32_t VIRTIO_HEADER = 10u;
constexpr uint32_t VIRTIO_MAX_QUEUE = 256u;

struct VqDesc {
    uint64_t address;
    uint32_t length;
    uint16_t flags;
    uint16_t next;
};
struct VqUsedElem {
    uint32_t id;
    uint32_t length;
};

alignas(4096) static uint8_t virtio_rx_queue_[16384];
alignas(4096) static uint8_t virtio_tx_queue_[16384];
alignas(16) static uint8_t virtio_rx_buffers_[VIRTIO_MAX_QUEUE][MAX_FRAME];
alignas(16) static uint8_t virtio_tx_buffer_[MAX_FRAME];

static uint16_t virtio_io_ = 0;
static uint16_t virtio_qsize_ = 0;
static volatile VqDesc *virtio_rx_desc_ = nullptr;
static volatile uint16_t *virtio_rx_avail_flags_ = nullptr;
static volatile uint16_t *virtio_rx_avail_idx_ = nullptr;
static volatile uint16_t *virtio_rx_avail_ring_ = nullptr;
static volatile uint16_t *virtio_rx_used_flags_ = nullptr;
static volatile uint16_t *virtio_rx_used_idx_ = nullptr;
static volatile VqUsedElem *virtio_rx_used_ring_ = nullptr;
static volatile VqDesc *virtio_tx_desc_ = nullptr;
static volatile uint16_t *virtio_tx_avail_flags_ = nullptr;
static volatile uint16_t *virtio_tx_avail_idx_ = nullptr;
static volatile uint16_t *virtio_tx_avail_ring_ = nullptr;
static volatile uint16_t *virtio_tx_used_flags_ = nullptr;
static volatile uint16_t *virtio_tx_used_idx_ = nullptr;
static volatile VqUsedElem *virtio_tx_used_ring_ = nullptr;
static uint16_t virtio_rx_seen_ = 0;
static uint16_t virtio_tx_seen_ = 0;
static uint16_t virtio_tx_avail_counter_ = 0;
static bool virtio_ready_ = false;

static uint32_t align_up_(uint32_t value, uint32_t align) {
    return (value + align - 1u) & ~(align - 1u);
}

static void virtio_layout_queue_(uint8_t *base, uint16_t qsize,
                                 volatile VqDesc **desc,
                                 volatile uint16_t **avail_flags,
                                 volatile uint16_t **avail_idx,
                                 volatile uint16_t **avail_ring,
                                 volatile uint16_t **used_flags,
                                 volatile uint16_t **used_idx,
                                 volatile VqUsedElem **used_ring) {
    *desc = reinterpret_cast<volatile VqDesc *>(base);
    uint8_t *avail = base + static_cast<uint32_t>(qsize) * sizeof(VqDesc);
    *avail_flags = reinterpret_cast<volatile uint16_t *>(avail);
    *avail_idx = reinterpret_cast<volatile uint16_t *>(avail + 2u);
    *avail_ring = reinterpret_cast<volatile uint16_t *>(avail + 4u);
    const uint32_t used_offset = align_up_(static_cast<uint32_t>(qsize) * sizeof(VqDesc) +
                                           4u + static_cast<uint32_t>(qsize) * 2u + 2u, 4096u);
    uint8_t *used = base + used_offset;
    *used_flags = reinterpret_cast<volatile uint16_t *>(used);
    *used_idx = reinterpret_cast<volatile uint16_t *>(used + 2u);
    *used_ring = reinterpret_cast<volatile VqUsedElem *>(used + 4u);
}

static bool virtio_init_(uint8_t bus, uint8_t device, uint8_t function,
                         uint16_t device_id) {
    const uint32_t bar = pci_read_(bus, device, function, 0x10u);
    if ((bar & 1u) == 0) return false;
    virtio_io_ = static_cast<uint16_t>(bar & 0xFFFCu);
    pci_enable_mem_busmaster_(bus, device, function);
    /* The legacy virtio BAR is I/O, not memory; enable I/O space too. */
    pci_write_(bus, device, function, 0x04u,
               pci_read_(bus, device, function, 0x04u) | 0x1u);

    out8_(virtio_io_ + 0x12u, 0u);
    out8_(virtio_io_ + 0x12u, static_cast<uint8_t>(VIRTIO_STATUS_ACK));
    out8_(virtio_io_ + 0x12u, static_cast<uint8_t>(VIRTIO_STATUS_ACK | VIRTIO_STATUS_DRIVER));

    const uint32_t host_features = in32_(virtio_io_ + 0x00u);
    const uint32_t guest_features = host_features & VIRTIO_NET_F_MAC;
    out32_(virtio_io_ + 0x04u, guest_features);

    out16_(virtio_io_ + 0x0Eu, 0u);
    const uint16_t rx_size = in16_(virtio_io_ + 0x0Cu);
    out16_(virtio_io_ + 0x0Eu, 1u);
    const uint16_t tx_size = in16_(virtio_io_ + 0x0Cu);
    if (rx_size == 0 || tx_size == 0) return false;
    virtio_qsize_ = rx_size < tx_size ? rx_size : tx_size;
    if (virtio_qsize_ > VIRTIO_MAX_QUEUE) virtio_qsize_ = VIRTIO_MAX_QUEUE;

    memory_set_(virtio_rx_queue_, 0, sizeof(virtio_rx_queue_));
    memory_set_(virtio_tx_queue_, 0, sizeof(virtio_tx_queue_));
    virtio_layout_queue_(virtio_rx_queue_, virtio_qsize_, &virtio_rx_desc_,
                         &virtio_rx_avail_flags_, &virtio_rx_avail_idx_, &virtio_rx_avail_ring_,
                         &virtio_rx_used_flags_, &virtio_rx_used_idx_, &virtio_rx_used_ring_);
    virtio_layout_queue_(virtio_tx_queue_, virtio_qsize_, &virtio_tx_desc_,
                         &virtio_tx_avail_flags_, &virtio_tx_avail_idx_, &virtio_tx_avail_ring_,
                         &virtio_tx_used_flags_, &virtio_tx_used_idx_, &virtio_tx_used_ring_);

    out16_(virtio_io_ + 0x0Eu, 0u);
    out32_(virtio_io_ + 0x08u, static_cast<uint32_t>(phys_(virtio_rx_queue_) >> 12));
    out16_(virtio_io_ + 0x0Eu, 1u);
    out32_(virtio_io_ + 0x08u, static_cast<uint32_t>(phys_(virtio_tx_queue_) >> 12));

    for (uint32_t i = 0; i < virtio_qsize_; ++i) {
        virtio_rx_desc_[i].address = phys_(virtio_rx_buffers_[i]);
        virtio_rx_desc_[i].length = MAX_FRAME;
        virtio_rx_desc_[i].flags = VIRTQ_DESC_F_WRITE;
        virtio_rx_desc_[i].next = 0;
        virtio_rx_avail_ring_[i] = static_cast<uint16_t>(i);
    }
    fence_();
    *virtio_rx_avail_idx_ = virtio_qsize_;
    virtio_rx_seen_ = 0;
    virtio_tx_seen_ = 0;
    virtio_tx_avail_counter_ = 0;
    fence_();
    out16_(virtio_io_ + 0x10u, 0u);

    out8_(virtio_io_ + 0x12u,
          static_cast<uint8_t>(VIRTIO_STATUS_ACK | VIRTIO_STATUS_DRIVER | VIRTIO_STATUS_DRIVER_OK));

    memory_set_(reinterpret_cast<uint8_t *>(&g_info), 0, sizeof(g_info));
    g_info.driver = KORONOS_NET_DRIVER_VIRTIO;
    g_info.implemented = 1;
    g_info.vendor_id = VIRTIO_VENDOR;
    g_info.device_id = device_id;
    g_info.pci_bus = bus;
    g_info.pci_device = device;
    g_info.pci_function = function;
    g_info.bar = bar;
    const char *name = "virtio-net";
    const char *adapter = "virtio-net legacy";
    uint32_t i = 0;
    while (name[i] && i + 1u < sizeof(g_info.driver_name)) { g_info.driver_name[i] = name[i]; ++i; }
    i = 0;
    while (adapter[i] && i + 1u < sizeof(g_info.adapter)) { g_info.adapter[i] = adapter[i]; ++i; }
    if (host_features & VIRTIO_NET_F_MAC) {
        for (i = 0; i < 6u; ++i) g_info.mac[i] = in8_(static_cast<uint16_t>(virtio_io_ + 0x14u + i));
    } else {
        return false;
    }
    g_info.link_up = 1;
    if ((host_features & VIRTIO_NET_F_STATUS) &&
        (in16_(static_cast<uint16_t>(virtio_io_ + 0x1Au)) & 1u)) {
        g_info.link_up = 1;
    }
    g_info.speed_mbps = 1000u;
    g_info.present = 1;
    virtio_ready_ = true;
    return true;
}

static int virtio_send_(const uint8_t *frame, uint32_t length) {
    if (!virtio_ready_ || !frame || length == 0 || length + VIRTIO_HEADER > MAX_FRAME) {
        ++g_tx_errors;
        return -1;
    }
    memory_set_(virtio_tx_buffer_, 0, VIRTIO_HEADER);
    memory_copy_(virtio_tx_buffer_ + VIRTIO_HEADER, frame, length);
    const uint32_t total = length + VIRTIO_HEADER;
    virtio_tx_desc_[0].address = phys_(virtio_tx_buffer_);
    virtio_tx_desc_[0].length = total;
    virtio_tx_desc_[0].flags = 0;
    virtio_tx_desc_[0].next = 0;
    fence_();
    const uint16_t slot = static_cast<uint16_t>(virtio_tx_avail_counter_ % virtio_qsize_);
    virtio_tx_avail_ring_[slot] = 0;
    fence_();
    ++virtio_tx_avail_counter_;
    *virtio_tx_avail_idx_ = virtio_tx_avail_counter_;
    fence_();
    out16_(virtio_io_ + 0x10u, 1u);

    for (uint32_t spins = 0; spins < 50000000u; ++spins) {
        if (*virtio_tx_used_idx_ != virtio_tx_seen_) {
            virtio_tx_seen_ = *virtio_tx_used_idx_;
            ++g_tx_packets;
            return 0;
        }
        pause_();
    }
    ++g_tx_errors;
    return -1;
}

static int virtio_recv_(uint8_t *frame, uint32_t capacity, uint32_t *length) {
    if (!virtio_ready_ || !frame || !length) return -1;
    if (*virtio_rx_used_idx_ == virtio_rx_seen_) return 0;
    const uint16_t ring_index = static_cast<uint16_t>(virtio_rx_seen_ % virtio_qsize_);
    const uint32_t elem_id = virtio_rx_used_ring_[ring_index].id;
    const uint32_t elem_length = virtio_rx_used_ring_[ring_index].length;
    ++virtio_rx_seen_;
    uint32_t payload = elem_length > VIRTIO_HEADER ? elem_length - VIRTIO_HEADER : 0;
    if (elem_id >= virtio_qsize_ || payload < 14u || payload > MAX_FRAME ||
        payload > capacity) {
        ++g_rx_errors;
        payload = 0;
    } else {
        memory_copy_(frame, virtio_rx_buffers_[elem_id] + VIRTIO_HEADER, payload);
        *length = payload;
        ++g_rx_packets;
    }
    virtio_rx_desc_[elem_id].address = phys_(virtio_rx_buffers_[elem_id]);
    virtio_rx_desc_[elem_id].length = MAX_FRAME;
    virtio_rx_desc_[elem_id].flags = VIRTQ_DESC_F_WRITE;
    fence_();
    const uint16_t slot = static_cast<uint16_t>(*virtio_rx_avail_idx_ % virtio_qsize_);
    virtio_rx_avail_ring_[slot] = static_cast<uint16_t>(elem_id);
    fence_();
    *virtio_rx_avail_idx_ = static_cast<uint16_t>(*virtio_rx_avail_idx_ + 1u);
    fence_();
    out16_(virtio_io_ + 0x10u, 0u);
    return payload ? 1 : 0;
}

/* ---------------------------------------------------------- NIC dispatcher */
static bool vmxnet3_seen_ = false;
static uint32_t vmxnet3_bus_ = 0, vmxnet3_device_ = 0, vmxnet3_function_ = 0;

static bool nic_init_() {
    const uint8_t buses = 16u;
    for (uint32_t bus = 0; bus < buses; ++bus) {
        for (uint32_t device = 0; device < 32u; ++device) {
            for (uint32_t function = 0; function < 8u; ++function) {
                const uint8_t b = static_cast<uint8_t>(bus);
                const uint8_t d = static_cast<uint8_t>(device);
                const uint8_t f = static_cast<uint8_t>(function);
                const uint32_t id = pci_read_(b, d, f, 0u);
                const uint16_t vendor = static_cast<uint16_t>(id & 0xFFFFu);
                const uint16_t product = static_cast<uint16_t>(id >> 16);
                if (vendor == 0xFFFFu) continue;
                if (vendor == INTEL_VENDOR &&
                    (product == E1000_82540 || product == E1000_82545 || product == E1000_82574)) {
                    if (e1000_init_(b, d, f, product)) return true;
                } else if (vendor == VIRTIO_VENDOR && product == VIRTIO_NET_LEGACY) {
                    if (virtio_init_(b, d, f, product)) return true;
                } else if (vendor == 0x15ADu && product == 0x07B0u) {
                    vmxnet3_seen_ = true;
                    vmxnet3_bus_ = b;
                    vmxnet3_device_ = d;
                    vmxnet3_function_ = f;
                }
            }
        }
    }
    return false;
}

static int nic_send_(const uint8_t *frame, uint32_t length) {
    if (g_info.driver == KORONOS_NET_DRIVER_E1000) return e1000_send_(frame, length);
    if (g_info.driver == KORONOS_NET_DRIVER_VIRTIO) return virtio_send_(frame, length);
    ++g_tx_errors;
    return -1;
}
static int nic_recv_(uint8_t *frame, uint32_t capacity, uint32_t *length) {
    if (g_info.driver == KORONOS_NET_DRIVER_E1000) return e1000_recv_(frame, capacity, length);
    if (g_info.driver == KORONOS_NET_DRIVER_VIRTIO) return virtio_recv_(frame, capacity, length);
    return -1;
}

/* ---------------------------------------------------------- network frames */
static uint8_t net_frame_[MAX_FRAME];
static uint8_t net_rx_[MAX_FRAME];
static uint8_t g_our_ip_[4];
static uint8_t g_netmask_[4];

static void mac_broadcast_(uint8_t *mac) {
    for (uint32_t i = 0; i < 6u; ++i) mac[i] = 0xFFu;
}
static uint16_t ip_checksum_(const uint8_t *data, uint32_t length) {
    uint32_t sum = 0;
    for (uint32_t i = 0; i + 1u < length; i += 2u) {
        sum += static_cast<uint32_t>((static_cast<uint16_t>(data[i]) << 8) | data[i + 1u]);
    }
    if (length & 1u) sum += static_cast<uint32_t>(data[length - 1u]) << 8;
    while (sum >> 16) sum = (sum & 0xFFFFu) + (sum >> 16);
    return static_cast<uint16_t>(~sum & 0xFFFFu);
}

static uint32_t build_udp_(uint8_t *frame, const uint8_t *dst_mac,
                           const uint8_t *src_ip, const uint8_t *dst_ip,
                           uint16_t source_port, uint16_t dest_port,
                           const uint8_t *payload, uint32_t payload_length) {
    const uint32_t udp_length = 8u + payload_length;
    const uint32_t ip_length = 20u + udp_length;
    const uint32_t total = 14u + ip_length;
    if (total > MAX_FRAME) return 0;

    memory_copy_(frame, dst_mac, 6u);
    memory_copy_(frame + 6u, g_info.mac, 6u);
    write_be16_(frame + 12u, 0x0800u);
    uint8_t *ip = frame + 14u;
    ip[0] = 0x45u;
    ip[1] = 0x00u;
    write_be16_(ip + 2u, static_cast<uint16_t>(ip_length));
    write_be16_(ip + 4u, static_cast<uint16_t>(g_tx_packets + 1u));
    write_be16_(ip + 6u, 0u);
    ip[8] = 64u;
    ip[9] = 17u;
    write_be16_(ip + 10u, 0u);
    memory_copy_(ip + 12u, src_ip, 4u);
    memory_copy_(ip + 16u, dst_ip, 4u);
    write_be16_(ip + 10u, ip_checksum_(ip, 20u));
    uint8_t *udp = ip + 20u;
    write_be16_(udp, source_port);
    write_be16_(udp + 2u, dest_port);
    write_be16_(udp + 4u, static_cast<uint16_t>(udp_length));
    write_be16_(udp + 6u, 0u);
    memory_copy_(udp + 8u, payload, payload_length);
    return total;
}

static int send_udp_(const uint8_t *dst_mac, const uint8_t *src_ip,
                     const uint8_t *dst_ip, uint16_t source_port,
                     uint16_t dest_port, const uint8_t *payload,
                     uint32_t payload_length) {
    const uint32_t length = build_udp_(net_frame_, dst_mac, src_ip, dst_ip,
                                       source_port, dest_port, payload, payload_length);
    if (!length) return -1;
    return nic_send_(net_frame_, length);
}

static bool parse_udp_(const uint8_t *frame, uint32_t length, uint16_t source_port,
                       uint16_t dest_port, const uint8_t **payload, uint32_t *payload_length) {
    if (length < 14u + 20u + 8u) return false;
    if (read_be16_(frame + 12u) != 0x0800u) return false;
    const uint8_t *ip = frame + 14u;
    if ((ip[0] >> 4) != 4u) return false;
    const uint32_t ihl = static_cast<uint32_t>(ip[0] & 0x0Fu) * 4u;
    if (ihl < 20u || 14u + ihl + 8u > length) return false;
    if (ip[9] != 17u) return false;
    if ((read_be16_(ip + 6u) & 0x3FFFu) != 0u) return false;
    const uint32_t ip_total = read_be16_(ip + 2u);
    if (ip_total < ihl + 8u || 14u + ip_total > length) return false;
    const uint8_t *udp = ip + ihl;
    if (read_be16_(udp) != source_port || read_be16_(udp + 2u) != dest_port) return false;
    const uint32_t udp_length = read_be16_(udp + 4u);
    if (udp_length < 8u || ihl + udp_length > ip_total) return false;
    *payload = udp + 8u;
    *payload_length = udp_length - 8u;
    return true;
}

/* --------------------------------------------------------------------- ARP */
static int arp_resolve_(const uint8_t *target_ip, uint8_t out_mac[6]) {
    uint8_t request[42];
    mac_broadcast_(request);
    memory_copy_(request + 6u, g_info.mac, 6u);
    write_be16_(request + 12u, 0x0806u);
    write_be16_(request + 14u, 1u);
    write_be16_(request + 16u, 0x0800u);
    request[18] = 6u;
    request[19] = 4u;
    write_be16_(request + 20u, 1u);
    memory_copy_(request + 22u, g_info.mac, 6u);
    memory_copy_(request + 28u, g_our_ip_, 4u);
    memory_set_(request + 32u, 0, 6u);
    memory_copy_(request + 38u, target_ip, 4u);
    if (nic_send_(request, sizeof(request)) != 0) return -1;

    for (uint32_t spins = 0; spins < 60000000u; ++spins) {
        uint32_t received = 0;
        const int got = nic_recv_(net_rx_, MAX_FRAME, &received);
        if (got > 0 && received >= 42u && read_be16_(net_rx_ + 12u) == 0x0806u &&
            read_be16_(net_rx_ + 20u) == 2u &&
            memory_equal_(net_rx_ + 28u, target_ip, 4u)) {
            memory_copy_(out_mac, net_rx_ + 22u, 6u);
            return 0;
        }
        pause_();
    }
    return -1;
}

static void ip_mask_(const uint8_t *ip, const uint8_t *mask, uint8_t out[4]) {
    for (uint32_t i = 0; i < 4u; ++i) out[i] = static_cast<uint8_t>(ip[i] & mask[i]);
}
static bool ip_same_subnet_(const uint8_t *a, const uint8_t *b) {
    uint8_t left[4], right[4];
    ip_mask_(a, g_netmask_, left);
    ip_mask_(b, g_netmask_, right);
    return memory_equal_(left, right, 4u);
}

/* -------------------------------------------------------------------- DHCP */

static uint32_t build_dhcp_(uint8_t *message, uint8_t type, uint32_t xid,
                            const uint8_t *requested_ip, const uint8_t *server_id) {
    memory_set_(message, 0, 300u);
    message[0] = 1u;      /* BOOTREQUEST */
    message[1] = 1u;      /* Ethernet */
    message[2] = 6u;      /* hardware address length */
    message[3] = 0u;
    write_be32_(message + 4u, xid);
    write_be16_(message + 8u, 0u);
    write_be16_(message + 10u, 0x8000u); /* broadcast reply requested */
    memory_copy_(message + 28u, g_info.mac, 6u);
    write_be32_(message + 236u, 0x63825363u);
    uint32_t at = 240u;
    message[at++] = 53u; message[at++] = 1u; message[at++] = type;
    message[at++] = 61u; message[at++] = 7u; message[at++] = 1u;
    memory_copy_(message + at, g_info.mac, 6u); at += 6u;
    message[at++] = 12u; message[at++] = 9u;
    const char hostname[] = "koronos-x";
    memory_copy_(message + at, reinterpret_cast<const uint8_t *>(hostname), 9u); at += 9u;
    message[at++] = 55u; message[at++] = 4u;
    message[at++] = 1u; message[at++] = 3u; message[at++] = 6u; message[at++] = 15u;
    if (requested_ip && type == 3u) {
        message[at++] = 50u; message[at++] = 4u;
        memory_copy_(message + at, requested_ip, 4u); at += 4u;
        message[at++] = 54u; message[at++] = 4u;
        memory_copy_(message + at, server_id, 4u); at += 4u;
    }
    message[at++] = 255u;
    return 300u;
}

static int dhcp_parse_(const uint8_t *message, uint32_t length, uint8_t expected,
                       uint32_t xid, struct koronos_net_config *out,
                       uint8_t server_id[4]) {
    if (length < 240u || message[0] != 2u || message[1] != 1u || message[2] != 6u)
        return 0;
    if (read_be32_(message + 4u) != xid) return 0;
    if (read_be32_(message + 236u) != 0x63825363u) return 0;
    memory_copy_(out->ip, message + 16u, 4u);
    uint32_t at = 240u;
    uint8_t type = 0;
    uint8_t subnet[4] = {255, 255, 255, 0};
    uint8_t router[4] = {0, 0, 0, 0};
    uint8_t dns[4] = {0, 0, 0, 0};
    uint32_t lease = 0;
    uint8_t server[4] = {0, 0, 0, 0};
    while (at < length) {
        const uint8_t code = message[at++];
        if (code == 0u) continue;
        if (code == 255u) break;
        if (at >= length) break;
        const uint8_t option_length = message[at++];
        if (at + option_length > length) break;
        const uint8_t *value = message + at;
        if (code == 53u && option_length >= 1u) type = value[0];
        else if (code == 1u && option_length >= 4u) memory_copy_(subnet, value, 4u);
        else if (code == 3u && option_length >= 4u) memory_copy_(router, value, 4u);
        else if (code == 6u && option_length >= 4u) memory_copy_(dns, value, 4u);
        else if (code == 51u && option_length >= 4u) lease = read_be32_(value);
        else if (code == 54u && option_length >= 4u) memory_copy_(server, value, 4u);
        at += option_length;
    }
    if (type != expected) return 0;
    memory_copy_(out->netmask, subnet, 4u);
    memory_copy_(out->gateway, router, 4u);
    memory_copy_(out->dns, dns, 4u);
    memory_copy_(out->server_id, server, 4u);
    out->lease_seconds = lease;
    memory_copy_(server_id, server, 4u);
    return 1;
}

static int wait_dhcp_(uint8_t expected, uint32_t xid, struct koronos_net_config *out,
                      uint8_t server_id[4]) {
    for (uint32_t spins = 0; spins < 90000000u; ++spins) {
        uint32_t received = 0;
        const int got = nic_recv_(net_rx_, MAX_FRAME, &received);
        if (got > 0) {
            const uint8_t *payload = nullptr;
            uint32_t payload_length = 0;
            if (parse_udp_(net_rx_, received, 67u, 68u, &payload, &payload_length) &&
                dhcp_parse_(payload, payload_length, expected, xid, out, server_id)) {
                return 0;
            }
        }
        pause_();
    }
    return -1;
}

static int dhcp_acquire_(struct koronos_net_config *out) {
    uint8_t broadcast[6];
    mac_broadcast_(broadcast);
    uint8_t zero[4] = {0, 0, 0, 0};
    uint8_t all[4] = {255, 255, 255, 255};
    uint8_t message[300];
    uint8_t server_id[4] = {0, 0, 0, 0};
    for (uint32_t attempt = 0; attempt < 4u; ++attempt) {
        const uint32_t xid = g_dhcp_xid + attempt;
        line_begin_("[NET ] "); line_add_("DHCP DISCOVER attempt="); line_u32_(attempt + 1u); line_end_();
        const uint32_t len = build_dhcp_(message, 1u, xid, nullptr, nullptr);
        if (send_udp_(broadcast, zero, all, 68u, 67u, message, len) != 0) continue;
        struct koronos_net_config offer;
        memory_set_(reinterpret_cast<uint8_t *>(&offer), 0, sizeof(offer));
        if (wait_dhcp_(2u, xid, &offer, server_id) != 0) continue;
        line_begin_("[NET ] "); line_add_("DHCP OFFER ip="); line_ip_(offer.ip);
        line_add_(" server="); line_ip_(server_id); line_end_();
        const uint32_t request_xid = xid + 1000u;
        const uint32_t request_len = build_dhcp_(message, 3u, request_xid, offer.ip, server_id);
        if (send_udp_(broadcast, zero, all, 68u, 67u, message, request_len) != 0) continue;
        if (wait_dhcp_(5u, request_xid, out, server_id) != 0) continue;
        out->valid = 1;
        out->dhcp_ok = 1;
        line_begin_("[NET ] "); line_add_("DHCP ACK ip="); line_ip_(out->ip);
        line_add_(" gw="); line_ip_(out->gateway);
        line_add_(" dns="); line_ip_(out->dns);
        line_add_(" mask="); line_ip_(out->netmask);
        line_add_(" lease="); line_u32_(out->lease_seconds); line_end_();
        line_begin_("[NET ] "); line_add_("DHCP PASS"); line_end_();
        return 0;
    }
    line_begin_("[NET ] "); line_add_("DHCP FAIL"); line_end_();
    return -1;
}

/* --------------------------------------------------------------------- DNS */
static int dns_query_(const struct koronos_net_config *config, const char *name,
                      uint8_t out[4]) {
    uint8_t query[256];
    memory_set_(query, 0, sizeof(query));
    const uint16_t id = static_cast<uint16_t>(0x4B00u + (g_rx_packets & 0xFFu));
    write_be16_(query, id);
    write_be16_(query + 2u, 0x0100u);
    write_be16_(query + 4u, 1u);
    uint32_t at = 12u;
    uint32_t label_start = 0;
    for (uint32_t i = 0;; ++i) {
        if (name[i] == '.' || name[i] == 0) {
            const uint32_t label_length = i - label_start;
            if (label_length == 0 || label_length > 63u || at + label_length + 1u >= sizeof(query))
                return -1;
            query[at++] = static_cast<uint8_t>(label_length);
            for (uint32_t j = label_start; j < i; ++j) query[at++] = static_cast<uint8_t>(name[j]);
            label_start = i + 1u;
            if (name[i] == 0) break;
        }
    }
    query[at++] = 0u; /* root label */
    write_be16_(query + at, 1u); at += 2u; /* A */
    write_be16_(query + at, 1u); at += 2u; /* IN */

    uint8_t dns_mac[6];
    const uint8_t *next_hop = ip_same_subnet_(config->ip, config->dns) ? config->dns : config->gateway;
    if (!next_hop[0] && !next_hop[1] && !next_hop[2] && !next_hop[3]) return -1;
    if (arp_resolve_(next_hop, dns_mac) != 0) {
        line_begin_("[NET ] "); line_add_("ARP FAIL next_hop="); line_ip_(next_hop); line_end_();
        return -1;
    }
    const uint16_t source_port = static_cast<uint16_t>(40000u + (id & 0x3FFu));
    line_begin_("[NET ] "); line_add_("DNS QUERY "); line_add_(name);
    line_add_(" server="); line_ip_(config->dns); line_end_();
    if (send_udp_(dns_mac, config->ip, config->dns, source_port, 53u, query, at) != 0)
        return -1;

    for (uint32_t spins = 0; spins < 90000000u; ++spins) {
        uint32_t received = 0;
        const int got = nic_recv_(net_rx_, MAX_FRAME, &received);
        if (got > 0) {
            const uint8_t *payload = nullptr;
            uint32_t payload_length = 0;
            if (!parse_udp_(net_rx_, received, 53u, source_port, &payload, &payload_length))
                continue;
            if (payload_length < 12u || read_be16_(payload) != id) continue;
            const uint16_t flags = read_be16_(payload + 2u);
            if (!(flags & 0x8000u)) continue;
            const uint8_t rcode = static_cast<uint8_t>(flags & 0x000Fu);
            const uint16_t questions = read_be16_(payload + 4u);
            const uint16_t answers = read_be16_(payload + 6u);
            uint32_t cursor = 12u;
            bool malformed = false;
            for (uint32_t q = 0; q < questions && !malformed; ++q) {
                while (cursor < payload_length) {
                    const uint8_t label = payload[cursor];
                    if (label == 0u) { ++cursor; break; }
                    if ((label & 0xC0u) == 0xC0u) {
                        if (cursor + 2u > payload_length) { malformed = true; break; }
                        cursor += 2u;
                        break;
                    }
                    cursor += 1u + label;
                }
                if (cursor + 4u > payload_length) { malformed = true; break; }
                cursor += 4u;
            }
            if (malformed || rcode != 0u) {
                line_begin_("[NET ] "); line_add_("DNS FAIL rcode="); line_u32_(rcode); line_end_();
                return -1;
            }
            for (uint32_t a = 0; a < answers; ++a) {
                if (cursor >= payload_length) break;
                if ((payload[cursor] & 0xC0u) == 0xC0u) cursor += 2u;
                else {
                    while (cursor < payload_length && payload[cursor] != 0u) {
                        const uint8_t label = payload[cursor];
                        cursor += 1u + label;
                    }
                    ++cursor;
                }
                if (cursor + 10u > payload_length) break;
                const uint16_t type = read_be16_(payload + cursor);
                const uint16_t klass = read_be16_(payload + cursor + 2u);
                const uint16_t rdlength = read_be16_(payload + cursor + 8u);
                cursor += 10u;
                if (cursor + rdlength > payload_length) break;
                if (type == 1u && klass == 1u && rdlength == 4u) {
                    memory_copy_(out, payload + cursor, 4u);
                    line_begin_("[NET ] "); line_add_("DNS PASS "); line_add_(name);
                    line_add_("="); line_ip_(out); line_end_();
                    return 0;
                }
                cursor += rdlength;
            }
            line_begin_("[NET ] "); line_add_("DNS FAIL no-a-record"); line_end_();
            return -1;
        }
        pause_();
    }
    line_begin_("[NET ] "); line_add_("DNS FAIL timeout"); line_end_();
    return -1;
}

/* ------------------------------------------------------------------ policy */
static bool gate_requested_() {
    for (uint32_t i = 0; i < chimera_multiboot_module_count(); ++i) {
        const chimera_boot_module *module = chimera_multiboot_module(i);
        if (module && has_token_(module->cmdline, "koronos-native-net-gate")) return true;
    }
    return false;
}
static const char *target_name_(uint32_t target) {
    switch (target) {
        case KORONOS_NET_TARGET_LIVE: return "live";
        case KORONOS_NET_TARGET_INSTALLER: return "installer";
        case KORONOS_NET_TARGET_RECOVERY: return "recovery";
        case KORONOS_NET_TARGET_INSTALLED: return "installed";
        default: return "unknown";
    }
}

} // namespace

/* --------------------------------------------------------------- public API */
extern "C" int koronos_native_net_init(void) {
    if (g_init_state) return g_init_state > 0 ? 0 : -1;
    g_init_state = -1;
    memory_set_(reinterpret_cast<uint8_t *>(&g_info), 0, sizeof(g_info));
    memory_set_(reinterpret_cast<uint8_t *>(&g_config), 0, sizeof(g_config));
    g_info.present = 0;
    g_info.implemented = 0;

    if (nic_init_()) {
        line_begin_("[NET ] "); line_add_("driver="); line_add_(g_info.driver_name);
        line_add_(" adapter="); line_add_(g_info.adapter); line_end_();
        line_begin_("[NET ] "); line_add_("pci="); line_u32_(g_info.pci_bus); line_add_(":");
        line_u32_(g_info.pci_device); line_add_("."); line_u32_(g_info.pci_function);
        line_add_(" id="); line_hex8_(static_cast<uint8_t>(g_info.vendor_id >> 8));
        line_hex8_(static_cast<uint8_t>(g_info.vendor_id));
        line_add_(":"); line_hex8_(static_cast<uint8_t>(g_info.device_id >> 8));
        line_hex8_(static_cast<uint8_t>(g_info.device_id)); line_end_();
        line_begin_("[NET ] "); line_add_("mac="); line_mac_(g_info.mac);
        line_add_(" link="); line_add_(g_info.link_up ? "up" : "down");
        line_add_(" speed="); line_u32_(g_info.speed_mbps); line_end_();
        g_init_state = 1;
        return 0;
    }

    if (vmxnet3_seen_) {
        line_begin_("[NET ] "); line_add_("driver=vmxnet3 recognized=1 implemented=0 pci=");
        line_u32_(vmxnet3_bus_); line_add_(":"); line_u32_(vmxnet3_device_);
        line_add_("."); line_u32_(vmxnet3_function_); line_end_();
        g_info.driver = KORONOS_NET_DRIVER_VMXNET3;
        g_info.present = 0;
        g_info.implemented = 0;
        g_init_state = 1;
        return 0;
    }

    line_begin_("[NET ] "); line_add_("NIC not found (no E1000/virtio-net legacy device)"); line_end_();
    g_init_state = 1;
    return 0;
}

extern "C" const struct koronos_net_info *koronos_native_net_info(void) {
    (void)koronos_native_net_init();
    return &g_info;
}
extern "C" const struct koronos_net_config *koronos_native_net_config(void) {
    (void)koronos_native_net_init();
    return &g_config;
}

extern "C" int koronos_native_net_policy(uint32_t target, uint32_t *dhcp_allowed,
                                         uint32_t *writes_allowed,
                                         uint32_t *requires_nic) {
    uint32_t dhcp = 0, writes = 0, required = 0;
    switch (target) {
        case KORONOS_NET_TARGET_LIVE: dhcp = 1; writes = 0; required = 0; break;
        case KORONOS_NET_TARGET_INSTALLER: dhcp = 1; writes = 1; required = 1; break;
        case KORONOS_NET_TARGET_RECOVERY: dhcp = 0; writes = 0; required = 0; break;
        case KORONOS_NET_TARGET_INSTALLED: dhcp = 1; writes = 1; required = 0; break;
        default: return -1;
    }
    if (dhcp_allowed) *dhcp_allowed = dhcp;
    if (writes_allowed) *writes_allowed = writes;
    if (requires_nic) *requires_nic = required;
    return 0;
}

extern "C" int koronos_native_net_preflight(uint32_t target, uint32_t offline,
                                            struct koronos_net_config *out) {
    (void)koronos_native_net_init();
    uint32_t dhcp = 0, writes = 0, required = 0;
    if (koronos_native_net_policy(target, &dhcp, &writes, &required) != 0) return -1;
    line_begin_("[NET ] "); line_add_("PREFLIGHT target="); line_add_(target_name_(target));
    line_add_(" nic="); line_add_(g_info.present ? "present" : "missing");
    line_add_(" offline="); line_u32_(offline ? 1u : 0u);
    line_add_(" dhcp="); line_u32_(dhcp); line_add_(" writes="); line_u32_(writes);
    line_end_();

    if (out) {
        memory_set_(reinterpret_cast<uint8_t *>(out), 0, sizeof(*out));
        out->target = target;
        out->mtu = 1500u;
        memory_copy_(out->mac, g_info.mac, 6u);
        out->link_up = g_info.link_up;
    }

    if (!g_info.present) {
        if (required && !offline) {
            line_begin_("[NET ] "); line_add_("PREFLIGHT BLOCKED target=");
            line_add_(target_name_(target)); line_add_(" reason=nic_missing"); line_end_();
            return -3;
        }
        line_begin_("[NET ] "); line_add_("PREFLIGHT DEGRADED target=");
        line_add_(target_name_(target)); line_add_(" reason=nic_missing"); line_end_();
        return 0;
    }

    if (target == KORONOS_NET_TARGET_RECOVERY) {
        line_begin_("[NET ] "); line_add_("PREFLIGHT READ-ONLY target=recovery"); line_end_();
        return 0;
    }
    if (offline) {
        line_begin_("[NET ] "); line_add_("PREFLIGHT OFFLINE target=");
        line_add_(target_name_(target)); line_end_();
        return 0;
    }

    if (dhcp) {
        struct koronos_net_config acquired;
        memory_set_(reinterpret_cast<uint8_t *>(&acquired), 0, sizeof(acquired));
        if (dhcp_acquire_(&acquired) != 0) {
            if (required) {
                line_begin_("[NET ] "); line_add_("PREFLIGHT BLOCKED target=");
                line_add_(target_name_(target)); line_add_(" reason=dhcp_failed"); line_end_();
                return -4;
            }
            line_begin_("[NET ] "); line_add_("PREFLIGHT DEGRADED target=");
            line_add_(target_name_(target)); line_add_(" reason=dhcp_failed"); line_end_();
            return 0;
        }
        acquired.target = target;
        acquired.link_up = g_info.link_up;
        acquired.mtu = 1500u;
        memory_copy_(acquired.mac, g_info.mac, 6u);
        g_config = acquired;
        memory_copy_(g_our_ip_, acquired.ip, 4u);
        memory_copy_(g_netmask_, acquired.netmask, 4u);
        if (out) *out = acquired;
    }
    return 0;
}

extern "C" int koronos_native_net_send(const uint8_t *frame, uint32_t length) {
    (void)koronos_native_net_init();
    return nic_send_(frame, length);
}
extern "C" int koronos_native_net_recv(uint8_t *frame, uint32_t capacity, uint32_t *length) {
    (void)koronos_native_net_init();
    return nic_recv_(frame, capacity, length);
}

extern "C" int koronos_native_net_dhcp(struct koronos_net_config *out) {
    (void)koronos_native_net_init();
    if (!g_info.present || !out) return -1;
    struct koronos_net_config acquired;
    memory_set_(reinterpret_cast<uint8_t *>(&acquired), 0, sizeof(acquired));
    if (dhcp_acquire_(&acquired) != 0) return -1;
    acquired.target = KORONOS_NET_TARGET_LIVE;
    acquired.link_up = g_info.link_up;
    acquired.mtu = 1500u;
    memory_copy_(acquired.mac, g_info.mac, 6u);
    *out = acquired;
    g_config = acquired;
    memory_copy_(g_our_ip_, acquired.ip, 4u);
    memory_copy_(g_netmask_, acquired.netmask, 4u);
    return 0;
}

extern "C" int koronos_native_net_dns(const struct koronos_net_config *config,
                                      const char *name, uint8_t out[4]) {
    (void)koronos_native_net_init();
    if (!g_info.present || !config || !name || !out) return -1;
    memory_copy_(g_our_ip_, config->ip, 4u);
    memory_copy_(g_netmask_, config->netmask, 4u);
    const int result = dns_query_(config, name, out);
    return result;
}

extern "C" int koronos_native_net_selftest(void) {
    (void)koronos_native_net_init();
    for (uint32_t target = 0; target < 4u; ++target) {
        uint32_t dhcp = 0, writes = 0, required = 0;
        (void)koronos_native_net_policy(target, &dhcp, &writes, &required);
        line_begin_("[NET ] "); line_add_("policy target="); line_add_(target_name_(target));
        line_add_(" dhcp="); line_u32_(dhcp); line_add_(" writes="); line_u32_(writes);
        line_add_(" require="); line_u32_(required); line_end_();
    }

    if (!gate_requested_()) {
        line_begin_("[NET ] "); line_add_("SELFTEST SKIPPED reason=no-gate"); line_end_();
        return 0;
    }
    if (!g_info.present) {
        line_begin_("[NET ] "); line_add_("SELFTEST FAIL reason=nic_missing"); line_end_();
        return -1;
    }
    line_begin_("[NET ] "); line_add_("SELFTEST START driver=");
    line_add_(g_info.driver_name); line_end_();

    struct koronos_net_config config;
    const int preflight = koronos_native_net_preflight(KORONOS_NET_TARGET_INSTALLER, 0u, &config);
    if (preflight != 0) {
        line_begin_("[NET ] "); line_add_("SELFTEST FAIL reason=preflight rc=");
        line_u32_(static_cast<uint32_t>(preflight)); line_end_();
        line_begin_("[NET ] "); line_add_("SELFTEST FAIL"); line_end_();
        return -1;
    }
    if (!config.dhcp_ok) {
        line_begin_("[NET ] "); line_add_("SELFTEST FAIL reason=dhcp"); line_end_();
        return -1;
    }
    uint8_t answer[4] = {0, 0, 0, 0};
    if (koronos_native_net_dns(&config, "example.com", answer) != 0) {
        line_begin_("[NET ] "); line_add_("SELFTEST FAIL reason=dns"); line_end_();
        return -1;
    }
    line_begin_("[NET ] "); line_add_("SELFTEST PASS tx="); line_u32_(g_tx_packets);
    line_add_(" rx="); line_u32_(g_rx_packets); line_add_(" dns="); line_ip_(answer);
    line_end_();
    return 0;
}

extern "C" uint32_t koronos_native_net_tx_packets(void) { return g_tx_packets; }
extern "C" uint32_t koronos_native_net_rx_packets(void) { return g_rx_packets; }
extern "C" uint32_t koronos_native_net_tx_errors(void) { return g_tx_errors; }
extern "C" uint32_t koronos_native_net_rx_errors(void) { return g_rx_errors; }
