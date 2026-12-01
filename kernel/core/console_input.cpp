#include "chimera/console_input.h"
#include "chimera/address_space.h"
namespace {
constexpr uint32_t CAP=KORONOS_CONSOLE_INPUT_CAPACITY;
volatile uint8_t ring[CAP]; volatile uint32_t head=0,tail=0,dropped=0;
bool shift=false,caps=false,extended=false;
inline void out8(uint16_t p,uint8_t v){__asm__ volatile("outb %0,%1"::"a"(v),"Nd"(p));}
inline uint8_t in8(uint16_t p){uint8_t v;__asm__ volatile("inb %1,%0":"=a"(v):"Nd"(p));return v;}
void echo_byte(uint8_t b){koronos_console_write_bytes(&b,1u);}
int keyboard_poll(){
 for(uint32_t guard=0;guard<16u;++guard){
  if((in8(0x64u)&1u)==0u)return -1;
  const uint8_t c=in8(0x60u);
  if(c==0xE0u){extended=true;continue;} if(extended){extended=false;continue;}
  if(c==0x2Au||c==0x36u){shift=(c&0x80u)==0u;continue;}
  const bool released=(c&0x80u)!=0u;
  const uint8_t key=(uint8_t)(c&0x7Fu);
  if(key==0x2Au||key==0x36u){shift=!released;continue;}
  if(released)continue;
  if(key==0x3Au){caps=!caps;continue;}
  const bool upper=shift^caps; char ch=0;
  // Translate the make-code after handling modifier release state.
  c=key;
  switch(c){
   case 0x01:ch=27;break; case 0x02:ch=shift?'!':'1';break;case 0x03:ch=shift?'@':'2';break;
   case 0x04:ch=shift?'#':'3';break;case 0x05:ch=shift?'$':'4';break;case 0x06:ch=shift?'%':'5';break;
   case 0x07:ch=shift?'^':'6';break;case 0x08:ch=shift?'&':'7';break;case 0x09:ch=shift?'*':'8';break;
   case 0x0A:ch=shift?'(':'9';break;case 0x0B:ch=shift?')':'0';break;case 0x0C:ch=shift?'_':'-';break;
   case 0x0D:ch=shift?'+':'=';break;case 0x0E:ch='\b';break;case 0x0F:ch='\t';break;
   case 0x10:ch=upper?'Q':'q';break;case 0x11:ch=upper?'W':'w';break;case 0x12:ch=upper?'E':'e';break;
   case 0x13:ch=upper?'R':'r';break;case 0x14:ch=upper?'T':'t';break;case 0x15:ch=upper?'Y':'y';break;
   case 0x16:ch=upper?'U':'u';break;case 0x17:ch=upper?'I':'i';break;case 0x18:ch=upper?'O':'o';break;
   case 0x19:ch=upper?'P':'p';break;case 0x1A:ch=shift?'{':'[';break;case 0x1B:ch=shift?'}':']';break;
   case 0x1C:ch='\r';break;case 0x1E:ch=upper?'A':'a';break;case 0x1F:ch=upper?'S':'s';break;
   case 0x20:ch=upper?'D':'d';break;case 0x21:ch=upper?'F':'f';break;case 0x22:ch=upper?'G':'g';break;
   case 0x23:ch=upper?'H':'h';break;case 0x24:ch=upper?'J':'j';break;case 0x25:ch=upper?'K':'k';break;
   case 0x26:ch=upper?'L':'l';break;case 0x27:ch=shift?':':';';break;case 0x28:ch=shift?'"':'\'';break;
   case 0x29:ch=shift?'~':'`';break;case 0x2B:ch=shift?'|':'\\';break;
   case 0x2C:ch=upper?'Z':'z';break;case 0x2D:ch=upper?'X':'x';break;case 0x2E:ch=upper?'C':'c';break;
   case 0x2F:ch=upper?'V':'v';break;case 0x30:ch=upper?'B':'b';break;case 0x31:ch=upper?'N':'n';break;
   case 0x32:ch=upper?'M':'m';break;case 0x33:ch=shift?'<':',';break;case 0x34:ch=shift?'>':'.';break;
   case 0x35:ch=shift?'?':'/';break;case 0x39:ch=' ';break;default:break;
  }
  if(ch)return (unsigned char)ch;
 } return -1;
}
}
extern "C" void koronos_console_input_push(uint8_t b){uint32_t h=head,n=(h+1u)%CAP;if(n==tail){++dropped;return;}ring[h]=b;head=n;}
extern "C" int koronos_console_input_pop(void){uint32_t t=tail;if(t==head)return -1;uint8_t v=ring[t];tail=(t+1u)%CAP;return (int)v;}
extern "C" uint32_t koronos_console_input_available(void){return(head+CAP-tail)%CAP;}
extern "C" uint32_t koronos_console_input_dropped(void){return dropped;}
extern "C" int koronos_console_input_get(void){
 for(;;){int v=koronos_console_input_pop();if(v>=0)return v;v=keyboard_poll();if(v>=0)return v;
  // Poll 8042 PS/2 input; keep IRQ4 enabled for COM1 without depending on IRQ1.
  __asm__ volatile("sti; pause; cli":::"memory");
 }
}
extern "C" void koronos_console_input_irq(void){
 for(uint32_t g=0;g<64u;++g){uint8_t s=in8(0x3FDu);if(!(s&1u))break;koronos_console_input_push(in8(0x3F8u));}
 out8(0x20u,0x20u);
}
extern "C" void koronos_console_start(void){
 out8(0x3F9u,0x01u);out8(0x3FCu,0x0Bu);
 for(uint32_t g=0;g<64u;++g){if(!(in8(0x3FDu)&1u))break;(void)in8(0x3F8u);}
 // IRQ0+IRQ4 only; PS/2 is polled and no unhandled IRQ1 is unmasked.
 out8(0x21u,0xEEu);out8(0xA1u,0xFFu);
}
extern "C" void koronos_console_stop(void){out8(0x3F9u,0);out8(0x21u,0xFFu);out8(0xA1u,0xFFu);}
extern "C" int64_t koronos_console_read_user(uint64_t a,uint64_t n){
 if(!n)return 0;if(n>4096u)return -22;uint64_t root=0;__asm__ volatile("mov %%cr3,%0":"=r"(root));
 if(koronos_address_space_validate_user_range(root,a,n,1u)!=0)return -14;
 uint8_t *dst=(uint8_t*)(uintptr_t)a;uint64_t used=0;
 while(used<n){int v=koronos_console_input_get();if(v<0)break;uint8_t b=(uint8_t)v;
  if(b=='\r'||b=='\n'){echo_byte('\r');echo_byte('\n');break;}
  if(b==0x7Fu||b==0x08u){if(used){--used;echo_byte('\b');echo_byte(' ');echo_byte('\b');}continue;}
  if(b<0x20u&&b!='\t')continue;dst[used++]=b;echo_byte(b);
 }return (int64_t)used;
}
