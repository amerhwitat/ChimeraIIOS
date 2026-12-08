#include "chimera/installer_core.hpp"
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <thread>
#include <algorithm>
#include <cstdio>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <process.h>
#define CHIMERA_POPEN _popen
#define CHIMERA_PCLOSE _pclose
#else
#include <sys/utsname.h>
#define CHIMERA_POPEN popen
#define CHIMERA_PCLOSE pclose
#endif
namespace fs=std::filesystem;
namespace chimera::installer {
Hardware Installer::detect_hardware() const {
  Hardware h;
#ifdef _WIN32
  SYSTEM_INFO info{}; GetNativeSystemInfo(&info);
  const char* arch=std::getenv("PROCESSOR_ARCHITECTURE");
  h.architecture=arch?arch:(info.wProcessorArchitecture==PROCESSOR_ARCHITECTURE_AMD64?"x86_64":"unknown");
#else
  struct utsname u{};
  if(uname(&u)==0) h.architecture=u.machine;
#endif
  h.cpu_cores=std::max(1u,std::thread::hardware_concurrency());
  #ifndef _WIN32
  { std::ifstream f("/proc/cpuinfo"); std::string line; while(std::getline(f,line)){ if(line.rfind("vendor_id",0)==0){ auto p=line.find(":"); if(p!=std::string::npos) h.cpu_vendor=line.substr(p+2); break; } } }
#else
  if(const char* vendor=std::getenv("PROCESSOR_IDENTIFIER")) h.cpu_vendor=vendor;
#endif
  h.koronos_compatibility = !(h.architecture=="x86_64" || h.architecture=="amd64" || h.architecture=="aarch64" || h.architecture=="riscv64");
  #ifdef _WIN32
  h.network=false; h.nvme=false; h.sata=false; h.graphics=false; h.firmware=Firmware::Unknown;
#else
  h.network=fs::exists("/sys/class/net"); h.nvme=fs::exists("/sys/class/nvme");
  h.sata=fs::exists("/sys/class/ata"); h.graphics=fs::exists("/dev/dri");
  h.firmware=fs::exists("/sys/firmware/efi")?Firmware::UEFI:Firmware::BIOS;
  if(fs::exists("/sys/class/drm")) h.graphics=true;
#endif
  return h;
}
std::string Installer::firmware_name(Firmware f) {
  if(f==Firmware::BIOS) return "BIOS"; if(f==Firmware::UEFI) return "UEFI"; return "Unknown";
}
std::vector<Step> Installer::build_plan(const InstallPlan&) const {
  return {
    {"detect","Hardware / CPU detection","Detect architecture, CPU vendor, logical cores, firmware, PCI/USB/ACPI devices, storage, graphics and network capabilities"},
    {"cpucompat","Koronos CPU compatibility","Select native or conservative compatibility mode from detected CPU capabilities while preserving all detected logical cores"},
    {"driverscan","Deep driver discovery","Enumerate PCI/USB/ACPI/SMBIOS device IDs and match the staged Koronos driver registry and approved Linux/Unix driver catalog"},
    {"driverrecommend","Driver recommendation","Recommend native Koronos drivers first, then verified Linux/Windows/macOS compatibility adapters, with evidence, provenance, fallback and unresolved-device warnings"},
    {"driverpolicy","Driver trust policy","Allow only signed or cryptographically verified packages; keep proprietary/unknown binaries quarantined unless explicitly enabled"},
    {"driverdownload","Driver acquisition","Download compatible driver/firmware packages, verify hashes/signatures and quarantine untrusted artifacts"},
    {"driverinstall","Driver deployment","Install selected native Koronos modules and compatibility drivers into the target rootfs and regenerate module/firmware indexes"},
    {"locale","Language / Keyboard / Accessibility","Locale, keyboard, console, screen-reader and high-contrast options"},
    {"time","Date / Time / Timezone","Timezone, RTC policy and optional NTP synchronization"},
    {"source","Installation source","Live ISO, local repository, HTTP/HTTPS, NFS and network-share sources"},
    {"network","Network / Proxy","DHCP, static IPv4/IPv6, VLAN, bond, bridge and proxy"},
    {"software","Software Selection","Base system, development, compatibility, desktop and optional package groups"},
    {"partition","Storage layout","Guided/custom partitioning, GPT/MBR, NVMe/SATA/HDD/USB, LVM, RAID, iSCSI and multipath"},
    {"format","Filesystem / Encryption","Create/mount qfs, xfs, zfs, ext4, btrfs, ntfs, FAT and optional LUKS2"},
    {"copy","System deployment","Copy Koronos, Spit Fire/Jasper, Kore, Aurora, userland and compatibility payloads"},
    {"boot","Bootloader / Secure Boot","Install Spit Fire/Jasper/GRUB2, BIOS/UEFI fallback, Secure Boot and bootloader target"},
    {"configure","System configuration","Hostname, services, firewall, security policy, SSH, shells, desktops, drivers and compatibility profiles"},
    {"accounts","Accounts / SSH","Create administrator/user accounts, password policy and optional SSH keys/server"},
    {"toolchain","Compiler / Assembler / JIT / Runtime","Install the staged multi-language toolchain bundle, cross-toolchains, binary utilities, debuggers and runtime libraries"},
    {"sdk","Developer SDK","Install Chimera C/C++/C#/Objective-C/Java/Python SDK, source and manuals"},
    {"recovery","Recovery / Backup","Recovery partition, rescue environment, rollback plan and backup configuration"},
    {"review","Review","Summarize every selected disk, partition, package, desktop, security and boot option before commit"},
    {"verify","Verification","Check required binaries, manifests, hashes, filesystem, boot configuration and post-install boot path"},
    {"logs","Installation logs","Persist hardware, storage, network, transaction and verification logs"},
    {"finish","Finish","Flush, unmount, offer first-boot setup and reboot"}
  };
}
int Installer::run(const std::string& cmd,bool allow_failure) const {
  std::cout<<"[installer] "<<cmd<<"\n"; int rc=std::system(cmd.c_str());
  if(rc!=0&&!allow_failure) std::cerr<<"[installer] command failed: "<<rc<<"\n"; return rc;
}
static std::string capture_command(const std::string& cmd) {
  std::string out;
  FILE* pipe=CHIMERA_POPEN(cmd.c_str(),"r");
  if(!pipe) return out;
  char buf[4096];
  while(fgets(buf,sizeof(buf),pipe)) out+=buf;
  CHIMERA_PCLOSE(pipe);
  return out;
}
static bool path_contains(const fs::path& parent,const fs::path& child) {
  auto p=parent.begin(), c=child.begin();
  for(;p!=parent.end();++p,++c) if(c==child.end() || *p!=*c) return false;
  return true;
}
int Installer::copy_tree(const fs::path& src,const fs::path& dst) const {
  std::error_code ec;
  const fs::path source=fs::canonical(src,ec);
  if(ec || !fs::is_directory(source)) return 2;
  const fs::path target=fs::weakly_canonical(dst,ec);
  if(ec || target.empty()) return 2;
  // Copying into the source (or replacing an ancestor of it) can recurse into
  // newly-created output or overwrite the input tree. Reject both directions.
  if(path_contains(source,target) || path_contains(target,source)) return 2;

  // Preflight the complete source before creating output. Do not follow or
  // copy symlinks: a source tree must not redirect deployment outside its root.
  for(fs::recursive_directory_iterator it(source,ec),end;it!=end && !ec;it.increment(ec)) {
    const fs::file_status status=it->symlink_status(ec);
    if(ec) return 3;
    if(fs::is_symlink(status) || (!fs::is_directory(status) && !fs::is_regular_file(status)))
      return 3;
  }
  if(ec) return 3;

  const fs::file_status target_status=fs::symlink_status(dst,ec);
  if(!ec && fs::is_symlink(target_status)) return 4;
  ec.clear();
  fs::create_directories(dst,ec);
  if(ec) return 4;
  for(fs::recursive_directory_iterator it(source,ec),end;it!=end && !ec;it.increment(ec)) {
    const fs::file_status status=it->symlink_status(ec);
    if(ec || fs::is_symlink(status)) return 3;
    const fs::path out=dst/fs::relative(it->path(),source,ec);
    if(ec) return 4;
    if(fs::is_directory(status)) fs::create_directories(out,ec);
    else if(fs::is_regular_file(status)) {
      fs::create_directories(out.parent_path(),ec);
      if(!ec) fs::copy_file(it->path(),out,fs::copy_options::overwrite_existing,ec);
    }
    if(ec) return 4;
  }
  return ec ? 4 : 0;
}
int Installer::execute(const InstallPlan& p,bool confirmed) {
  std::cout<<"Chimera II Setup — Koronos installation transaction\n";
  for(const auto&s:build_plan(p)) std::cout<<"["<<s.id<<"] "<<s.title<<" — "<<s.detail<<"\n";
  if(p.dry_run){std::cout<<"Dry-run: no disk changes.\n";return 0;}
  if(!confirmed){std::cerr<<"Explicit destructive confirmation required.\n";return 3;}
  if(copy_tree(p.source_root,p.target_root)!=0) return 4;
  if(p.deep_driver_search){
    fs::create_directories(p.target_root/"var/lib/chimera/drivers");
    fs::create_directories(p.target_root/"lib/firmware");
    fs::create_directories(p.target_root/"usr/lib/chimera/drivers");
    fs::path manifest=p.source_root/"drivers/driver-manifest.json";
    if(fs::exists(manifest)) fs::copy_file(manifest,p.target_root/"var/lib/chimera/drivers/driver-manifest.json",fs::copy_options::overwrite_existing);
    std::ofstream log(p.target_root/"var/lib/chimera/drivers/installation-plan.txt");
    log<<"deep_driver_search="<<p.deep_driver_search<<"\\n";
    log<<"download_driver_binaries="<<p.download_driver_binaries<<"\\n";
    log<<"install_detected_drivers="<<p.install_detected_drivers<<"\\n";
    log<<"verify_driver_signatures="<<p.verify_driver_signatures<<"\\n";
    log<<"Driver binaries are installed only after device-ID matching and verification.\\n";
  }
  fs::path network_tools = p.source_root/"build/network-tools";
  if(!fs::exists(network_tools)) network_tools = p.source_root/"network-tools";
  if(fs::exists(network_tools)) { fs::remove_all(p.target_root/"opt/chimera/network-tools"); if(copy_tree(network_tools,p.target_root/"opt/chimera/network-tools")!=0) return 7; }
  fs::create_directories(p.target_root/"etc/chimera");
  if(fs::exists(p.source_root/"services/network")) copy_tree(p.source_root/"services/network",p.target_root/"usr/lib/chimera/network");
  fs::path toolchains = p.source_root/"build/toolchains";
  if(!fs::exists(toolchains)) toolchains = p.source_root/"toolchains";
  if(fs::exists(toolchains)) { fs::remove_all(p.target_root/"opt/chimera/toolchains"); if(copy_tree(toolchains,p.target_root/"opt/chimera/toolchains")!=0) return 6; }
  fs::create_directories(p.target_root/"etc/profile.d");
  { std::ofstream env(p.target_root/"etc/profile.d/chimera-toolchains.sh"); env<<"export CHIMERA_TOOLCHAIN_ROOT=/opt/chimera/toolchains\\nexport PATH=/opt/chimera/toolchains/bin:$PATH\\nexport LD_LIBRARY_PATH=/opt/chimera/toolchains/lib:/opt/chimera/toolchains/lib64:$LD_LIBRARY_PATH\\n"; }
  fs::path sdk = p.source_root/"sdk";
  if(fs::exists(sdk)) { fs::remove_all(p.target_root/"opt/chimera-sdk"); if(copy_tree(sdk,p.target_root/"opt/chimera-sdk")!=0) return 5; }
  fs::create_directories(p.target_root/"etc/chimera");
  std::ofstream f(p.target_root/"etc/chimera/install.conf");
  f<<"kernel="<<p.kernel<<"\nbootloader="<<p.bootloader<<"\nfilesystem="<<p.filesystem<<"\n";
  Hardware hw=detect_hardware();
  f<<"cpu_architecture="<<hw.architecture<<"\ncpu_vendor="<<hw.cpu_vendor<<"\ncpu_cores="<<hw.cpu_cores<<"\nkoronos_compatibility="<<(hw.koronos_compatibility?1:0)<<"\n";
  f<<"firmware="<<firmware_name(hw.firmware)<<"\n";
  f<<"driver_selection_order=native-koronos,linux-compatible,windows-compatible,macos-compatible,generic\n";
  f<<"storage_driver_required_before_install=1\n";
  f<<"foreign_driver_execution=adapter-only\n";
  fs::create_directories(p.target_root/"var/lib/chimera/drivers");
  std::ofstream rec(p.target_root/"var/lib/chimera/drivers/installer-recommendations.json");
  rec<<"{\n  \"firmware\": \""<<firmware_name(hw.firmware)<<"\",\n";
  rec<<"  \"storage\": \""<<(hw.nvme||hw.sata?"detected-native-or-catalog-match":"unresolved")<<"\",\n";
  rec<<"  \"network\": \""<<(hw.network?"detected":"unresolved")<<"\",\n";
  rec<<"  \"graphics\": \""<<(hw.graphics?"detected":"unresolved")<<"\",\n";
  rec<<"  \"policy\": \"native-first-with-verified-compatibility-adapters\"\n}\n";
  if(p.deep_driver_search){
    const std::string pci=capture_command("lspci -Dnnk 2>/dev/null");
    const std::string usb=capture_command("lsusb -nn 2>/dev/null");
    std::ofstream evidence(p.target_root/"var/lib/chimera/drivers/hardware-evidence.txt");
    evidence<<"=== PCI / driver bindings ===\n"<<pci<<"\n=== USB ===\n"<<usb<<"\n";
    if(fs::exists("/sys/class/dmi/id")){
      const char* keys[]={"sys_vendor","product_name","board_vendor","board_name","bios_vendor","bios_version"};
      for(const char* key:keys){std::ifstream in(std::string("/sys/class/dmi/id/")+key);std::string v;std::getline(in,v);evidence<<key<<"="<<v<<"\n";}
    }
  }
  std::cout<<"Payload deployed. Platform-specific partition/boot operations are selected by the backend.\n";
  return 0;
}
}
