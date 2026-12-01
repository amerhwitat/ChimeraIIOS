#include "init_common.h"
/* Interactive installer planning console. Destructive writes remain disabled
 * until block, VFS, filesystem and persistent-reboot acceptance exist. */
static int eq(const char *s,int n,const char *w){int i=0;while(w[i]){if(i>=n||s[i]!=w[i])return 0;++i;}return i==n;}
__attribute__((noreturn,used)) void _start(void){
 init_int80();const long pid=init_getpid();if(pid<=0)init_exit(1);init_emit_readiness(pid);
 init_writestr("INSTALLER: interactive planning terminal ready\nINSTALLER: dry-run only; no disk writes are enabled\n");
 char line[128];
 for(;;){
  init_writestr("installer:/# ");long n=init_read(0,line,sizeof(line));
  if(n<0){init_writestr("input error\n");continue;}
  int used=(int)n;while(used>0&&line[used-1]==' ')--used;int end=0;while(end<used&&line[end]!=' ')++end;if(!used)continue;
  if(eq(line,end,"help"))init_writestr("commands: help status plan install disks yield pid\n");
  else if(eq(line,end,"status"))init_writestr("installer PID 1 active; dry-run; persistent target root unavailable\n");
  else if(eq(line,end,"plan"))init_writestr("plan: inspect storage -> select target -> create filesystem -> install -> verify reboot\nblocked: native block/VFS/filesystem backend is not production-ready\n");
  else if(eq(line,end,"install")||eq(line,end,"disks"))init_writestr("refused: no verified disk install backend; no storage will be modified\n");
  else if(eq(line,end,"pid"))init_writestr("pid 1\n");
  else if(eq(line,end,"yield")){init_yield();init_writestr("yield returned\n");}
  else init_writestr("unknown command (try help)\n");
 }
}
