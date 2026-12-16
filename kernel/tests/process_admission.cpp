#include <cassert>
#include <cstdint>
#include <cstring>
#include "chimera/process.h"

static void make_elf(uint8_t* b,bool wx){
  std::memset(b,0,4096);
  auto* h=(koronos_elf64_ehdr*)b;
  h->e_ident[0]=0x7f; h->e_ident[1]='E'; h->e_ident[2]='L'; h->e_ident[3]='F';
  h->e_ident[4]=2; h->e_ident[5]=1; h->e_type=KORONOS_ET_DYN; h->e_machine=KORONOS_EM_X86_64;
  h->e_version=1; h->e_entry=0x400100; h->e_ehsize=sizeof(*h); h->e_phoff=sizeof(*h);
  h->e_phentsize=sizeof(koronos_elf64_phdr); h->e_phnum=1;
  auto* p=(koronos_elf64_phdr*)(b+h->e_phoff);
  p->p_type=1; p->p_flags=wx?3:5; p->p_offset=0x1000; p->p_vaddr=0x400000;
  p->p_filesz=16; p->p_memsz=0x2000; p->p_align=4096;
  std::memset(b+0x1000,0x90,16);
}
int main(){
  uint8_t image[8192]{};
  chimera_process_init();
  make_elf(image,false);
  chimera_process_image p{};
  assert(chimera_process_admit_elf(image,sizeof(image),KORONOS_EM_X86_64,0x800000,&p)>0);
  assert(p.segment_count==1 && p.entry==0x400100 && p.image_low==0x400000);
  uint32_t pid=p.pid;
  assert(chimera_process_set_state(pid,CHIMERA_PROCESS_READY)==0);
  chimera_process_image q{};
  assert(chimera_process_get(pid,&q)==0 && q.state==CHIMERA_PROCESS_READY);
  assert(chimera_process_set_state(pid,CHIMERA_PROCESS_EXITED)==-3);
  assert(chimera_process_set_state(pid,CHIMERA_PROCESS_RUNNING)==0);
  assert(chimera_process_set_state(pid,CHIMERA_PROCESS_BLOCKED)==0);
  assert(chimera_process_set_state(pid,CHIMERA_PROCESS_READY)==0);
  assert(chimera_process_set_state(pid,CHIMERA_PROCESS_RUNNING)==0);
  assert(chimera_process_set_state(pid,CHIMERA_PROCESS_EXITED)==0);
  assert(chimera_process_set_state(pid,CHIMERA_PROCESS_READY)==-3);
  assert(chimera_process_get(pid,&q)==0 && q.state==CHIMERA_PROCESS_EXITED);

  /* Parent/child bookkeeping and nonblocking wait/reap contract. */
  chimera_process_image parent{}, child{};
  assert(chimera_process_admit_elf(image,sizeof(image),KORONOS_EM_X86_64,0x800000,&parent)>0);
  assert(chimera_process_set_state(parent.pid,CHIMERA_PROCESS_READY)==0);
  assert(chimera_process_set_state(parent.pid,CHIMERA_PROCESS_RUNNING)==0);
  assert(chimera_process_admit_child_elf(parent.pid,image,sizeof(image),KORONOS_EM_X86_64,
                                         0x800000,&child)>0);
  assert(chimera_process_set_state(child.pid,CHIMERA_PROCESS_READY)==0);
  assert(chimera_process_set_state(child.pid,CHIMERA_PROCESS_RUNNING)==0);
  int32_t status=0x12345678;
  assert(chimera_process_try_wait(parent.pid,child.pid,&status)==1);
  assert(status==0x12345678);
  assert(chimera_process_exit(child.pid,23)==0);
  assert(chimera_process_try_wait(parent.pid,child.pid,&status)==0);
  assert(status==23);
  assert(chimera_process_get(child.pid,&q)==-2);

  chimera_process_image faulted{};
  assert(chimera_process_admit_child_elf(parent.pid,image,sizeof(image),KORONOS_EM_X86_64,
                                         0x800000,&faulted)>0);
  assert(chimera_process_fault(faulted.pid,-14)==0);
  assert(chimera_process_try_wait(parent.pid,faulted.pid,&status)==0);
  assert(status==-14);
  assert(chimera_process_count()==2);

  make_elf(image,true);
  assert(chimera_process_admit_elf(image,sizeof(image),KORONOS_EM_X86_64,0x800000,&q)<0);
  return 0;
}
