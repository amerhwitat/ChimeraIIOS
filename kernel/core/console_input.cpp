#include "chimera/console_input.h"
#include "chimera/address_space.h"

namespace {
constexpr uint32_t CAP=KORONOS_CONSOLE_INPUT_CAPACITY;
volatile uint8_t ring[CAP];
volatile uint32_t head=0,tail=0,dropped=0;
volatile uint8_t keyboard_shift=0,keyboard_caps=0,keyboard_extended=0;
inline void out8(uint16_t port,uint8_t value){__asm__ volatile("outb %0, %1"::"a"(value),"Nd"(port));}
inline uint8_t in8(uint16_t port){uint8_t v;__asm__ volatile("inb %1, %0":"=a"(v):"Nd"(port));return v;}
char translate_set1(uint8_t code,bool upper){
    if(code>=0x10&&code<=0x19){static const char lo[]="qwertyuiop",hi[]="QWERTYUIOP";return upper?hi[code-0x10]:lo[code-0x10];}
    if(code>=0x1E&&code<=0x26){static const char lo[]="asdfghjkl",hi[]="ASDFGHJKL";return upper?hi[code-0x1E]:lo[code-0x1E];}
    if(code>=0x2C&&code<=0x32){static const char lo[]="zxcvbnm",hi[]="ZXCVBNM";return upper?hi[code-0x2C]:lo[code-0x2C];}
    if(code>=0x02&&code<=0x0B){static const char digits[]="1234567890";return digits[code-0x02];}
    switch(code){case 0x39:return ' ';case 0x1C:return 10;case 0x0E:return 8;case 0x0F:return 9;default:return 0;}
}
void echo_byte(uint8_t byte){koronos_console_write_bytes(&byte,1u);}
}
extern "C" void koronos_console_input_push(uint8_t byte){
    const uint32_t h=head,next=(h+1u)%CAP;
    if(next==tail){++dropped;return;}
    ring[h]=byte;head=next;
}
extern "C" int koronos_console_input_pop(void){
    const uint32_t t=tail;if(t==head)return -1;
    const uint8_t value=ring[t];tail=(t+1u)%CAP;return (int)value;
}
extern "C" uint32_t koronos_console_input_available(void){return (head+CAP-tail)%CAP;}
extern "C" uint32_t koronos_console_input_dropped(void){return dropped;}
extern "C" int koronos_console_input_get(void){
    for(;;){int value=koronos_console_input_pop();if(value>=0)return value;
        __asm__ volatile("sti; hlt; cli":::"memory");}
}
extern "C" void koronos_console_input_irq(void){
    for(uint32_t guard=0;guard<64u;++guard){if((in8(0x3FDu)&1u)==0u)break;koronos_console_input_push(in8(0x3F8u));}
    out8(0x20u,0x20u);
}
extern "C" void koronos_keyboard_input_irq(void){
    const uint8_t code=in8(0x60u);
    if(code==0xE0u||code==0xE1u)keyboard_extended=1u;
    else if(keyboard_extended)keyboard_extended=0u;
    else if(code==0x2Au||code==0x36u)keyboard_shift=1u;
    else if(code==0xAAu||code==0xB6u)keyboard_shift=0u;
    else if(code==0x3Au)keyboard_caps^=1u;
    else if((code&0x80u)==0u){
        const bool upper=(keyboard_shift!=0u)^(keyboard_caps!=0u);
        char ch=translate_set1(code,upper);if(ch)koronos_console_input_push((uint8_t)ch);
    }
    out8(0x20u,0x20u);
}
extern "C" void koronos_console_start(void){
    out8(0x3F9u,0x01u);out8(0x3FCu,0x0Bu);
    for(uint32_t guard=0;guard<64u;++guard){if((in8(0x3FDu)&1u)==0u)break;(void)in8(0x3F8u);}
    /* IRQ0 PIT, IRQ1 PS/2 keyboard and IRQ4 COM1 RX. */
    out8(0x21u,0xECu);out8(0xA1u,0xFFu);
}
extern "C" void koronos_console_stop(void){out8(0x3F9u,0);out8(0x21u,0xFFu);out8(0xA1u,0xFFu);}
extern "C" int64_t koronos_console_read_user(uint64_t address,uint64_t length){
    if(!length)return 0;if(length>4096u)return -22;
    uint64_t root=0;__asm__ volatile("mov %%cr3,%0":"=r"(root));
    if(koronos_address_space_validate_user_range(root,address,length,1u)!=0)return -14;
    uint8_t *dst=reinterpret_cast<uint8_t*>(static_cast<uintptr_t>(address));uint64_t used=0;
    while(used<length){int value=koronos_console_input_get();if(value<0)break;uint8_t byte=(uint8_t)value;
        if(byte==10u||byte==13u){echo_byte(13u);echo_byte(10u);break;}
        if(byte==8u||byte==127u){if(used){--used;echo_byte(8u);echo_byte(' ');echo_byte(8u);}continue;}
        if(byte<0x20u&&byte!='\t')continue;dst[used++]=byte;echo_byte(byte);
    }
    return (int64_t)used;
}
