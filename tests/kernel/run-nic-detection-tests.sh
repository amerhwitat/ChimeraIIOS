#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/nic_detection_test.cpp" <<'CPP'
#include "chimera/device.h"
#include <cassert>
#include <cstring>
static chimera_device pci(uint16_t vendor, uint16_t device, uint8_t cls=0x02) {
    chimera_device d{};
    d.bus=1; d.vendor_id=vendor; d.device_id=device;
    d.class_code=cls; d.device_class=cls==0x02 ? CHM_DEV_NETWORK : CHM_DEV_OTHER;
    return d;
}
static void expect(uint16_t vendor,uint16_t device,chimera_nic_family family,const char *name) {
    auto d=pci(vendor,device); chimera_nic_identity nic{};
    assert(chimera_nic_identify(&d,&nic)==1);
    assert(nic.family==family);
    assert(nic.driver_state==CHM_NIC_DRIVER_INVENTORY_ONLY);
    assert(std::strcmp(nic.name,name)==0);
}
int main() {
    expect(0x15AD,0x07B0,CHM_NIC_VMWARE_VMXNET3,"VMware VMXNET3");
    expect(0x8086,0x100F,CHM_NIC_VMWARE_E1000,"Intel 82545EM / VMware E1000");
    expect(0x8086,0x100E,CHM_NIC_VMWARE_E1000,"Intel 82540EM / VMware E1000");
    expect(0x8086,0x10D3,CHM_NIC_VMWARE_E1000E,"Intel 82574L / E1000E");
    expect(0x1022,0x2000,CHM_NIC_VMWARE_PCNET,"AMD PCnet / VMware legacy NIC");
    expect(0x1AF4,0x1000,CHM_NIC_VIRTIO_NET,"VirtIO network adapter");
    expect(0x1AF4,0x1041,CHM_NIC_VIRTIO_NET,"VirtIO network adapter");
    auto non_nic=pci(0x1234,0x5678,0x03); chimera_nic_identity result{};
    assert(chimera_nic_identify(&non_nic,&result)==0);
    assert(result.family==CHM_NIC_UNKNOWN);
    auto unknown=pci(0x1234,0x5678); 
    assert(chimera_nic_identify(&unknown,&result)==1);
    assert(result.family==CHM_NIC_GENERIC_PCI_ETHERNET);
    assert(result.driver_state==CHM_NIC_DRIVER_UNSUPPORTED);
}
CPP
"${CXX:-g++}" -std=c++20 -Wall -Wextra -Werror -I"$ROOT/kernel/include" \
  "$ROOT/kernel/core/device.cpp" "$TMP/nic_detection_test.cpp" -o "$TMP/nic_detection_test"
"$TMP/nic_detection_test"
echo "NIC identity tests passed (VMware VMXNET3/E1000/E1000E/PCnet and VirtIO IDs)."
