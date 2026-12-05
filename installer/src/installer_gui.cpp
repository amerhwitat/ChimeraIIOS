#include "chimera/installer_core.hpp"
#include <iostream>
int main(){
  chimera::installer::Installer i; auto h=i.detect_hardware();
  std::cout<<"Aurora Wayland Glass — Chimera II Setup\n";
  std::cout<<"Background: Aurora Wayland Glass Desktop.png (Library asset)\n";
  std::cout<<"Firmware: "<<chimera::installer::Installer::firmware_name(h.firmware)<<" Architecture: "<<h.architecture<<"\n";
  std::cout<<"Setup flow (workflow preview; this target currently reports the sequence and is not yet a graphical wizard): Welcome -> NIC / Network (IPv4 DHCP default; IPv6 opt-in) -> Language/Keyboard/Accessibility -> Date/Time -> Source/Mirror -> Storage -> Encryption -> Software/Desktop -> Accounts/SSH -> Security/Firewall -> Bootloader/Secure Boot -> Drivers -> Review -> Install -> Logs/Verify -> First Boot -> Reboot\n";
  return 0;
}
