#include "chimera/installer_core.hpp"
#include <iostream>
int main(){
  chimera::installer::Installer i; auto h=i.detect_hardware();
  std::cout<<"Aurora Wayland Glass — Chimera II Setup\n";
  std::cout<<"Firmware: "<<chimera::installer::Installer::firmware_name(h.firmware)
           <<" | Architecture: "<<h.architecture<<" | CPUs: "<<h.cpu_cores<<"\n";
  std::cout<<"\nSETUP WORKFLOW (network-first)\n";
  std::cout<<"  01  Hardware discovery and compatibility report\n";
  std::cout<<"  02  Network setup — select NIC, link, DHCP/static IPv4, IPv6, DNS, route, Wi-Fi and hostname\n";
  std::cout<<"  03  Verify network and choose local ISO or HTTP/HTTPS/NFS repository (offline allowed)\n";
  std::cout<<"  04  Select installation edition: Workstation / Server / Developer / Minimal\n";
  std::cout<<"  05  Select architecture and native/compatibility profile\n";
  std::cout<<"  06  Select target disk and review existing partitions (read-only)\n";
  std::cout<<"  07  Guided/manual partitioning, filesystem and optional encryption\n";
  std::cout<<"  08  Select drivers/firmware, desktop, services and package groups\n";
  std::cout<<"  09  Create users, hostname, timezone, security and firewall policy\n";
  std::cout<<"  10  Select bootloader and Secure Boot policy\n";
  std::cout<<"  11  Review complete transaction and confirm each destructive disk operation\n";
  std::cout<<"  12  Install, verify checksums/filesystems/drivers/network/boot entries, then reboot\n";
  std::cout<<"\nNo disk is modified by this workflow preview. GUI widgets and privileged\n";
  std::cout<<"storage/network backends must be available before claiming graphical installation.\n";
  return 0;
}
