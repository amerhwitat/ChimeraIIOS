#include "init_common.h"
/* Interactive, non-destructive recovery console. Repair and rollback remain
 * unavailable until a real filesystem transaction backend is acceptance-tested. */
static int eq(const char *s,int n,const char *w){int i=0;while(w[i]){if(i>=n||s[i]!=w[i])return 0;++i;}return i==n;}
__attribute__((noreturn,used)) void _start(void){
 init_int80();const long pid=init_getpid();if(pid<=0)init_exit(1);init_emit_readiness(pid);
 init_writestr("RECOVERY: interactive diagnostic terminal ready\n");
 char line[128];
 for(;;){
  init_writestr("recovery:/# ");long n=init_read(0,line,sizeof(line));
  if(n<0){init_writestr("input error\n");continue;}
  int used=(int)n;while(used>0&&line[used-1]==' ')--used;int end=0;while(end<used&&line[end]!=' ')++end;if(!used)continue;
  if(eq(line,end,"help"))init_writestr("commands: help status pid yield repair rollback boot-normal\nrepair/rollback/boot-normal are unavailable; no disk is modified\n");
  else if(eq(line,end,"status"))init_writestr("Recovery PID 1 active; diagnostic-only mode; persistent root filesystem unavailable\n");
  else if(eq(line,end,"pid"))init_writestr("pid 1\n");
  else if(eq(line,end,"yield")){init_yield();init_writestr("yield returned\n");}
  else if(eq(line,end,"repair")||eq(line,end,"rollback")||eq(line,end,"boot-normal"))init_writestr("not implemented: no verified disk repair/rollback backend\n");
  else if(eq(line,end,"exit"))init_writestr("PID 1 cannot exit; recovery shell remains active\n");
  else init_writestr("unknown command (try help)\n");
 }
}
