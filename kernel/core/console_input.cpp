#include "chimera/console_input.h"
#include "chimera/address_space.h"

namespace {
constexpr uint32_t CAP=KORONOS_CONSOLE_INPUT_CAPACITY;
uint8_t ring[CAP];
uint32_t head=0,tail=0,dropped=0;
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

volatile uint8_t keyboard_ready=0;
inline void pause_io(){__asm__ volatile("pause");}
bool ps2_wait_input_empty(){
    for(uint32_t n=0;n<100000u;++n){if((in8(0x64u)&0x02u)==0u)return true;pause_io();}
    return false;
}
bool ps2_wait_output_full(){
    for(uint32_t n=0;n<100000u;++n){if((in8(0x64u)&0x01u)!=0u)return true;pause_io();}
    return false;
}
bool ps2_command(uint8_t value){
    if(!ps2_wait_input_empty())return false;
    out8(0x64u,value);
    return true;
}
bool ps2_data(uint8_t value){
    if(!ps2_wait_input_empty())return false;
    out8(0x60u,value);
    return true;
}
bool ps2_read(uint8_t *value){
    if(!value||!ps2_wait_output_full())return false;
    *value=in8(0x60u);
    return true;
}
bool ps2_device_byte(uint8_t value){
    for(uint32_t attempt=0;attempt<3u;++attempt){
        if(!ps2_data(value))return false;
        uint8_t response=0;
        if(!ps2_read(&response))return false;
        if(response==0xFAu)return true;
        if(response!=0xFEu)return false;
    }
    return false;
}
bool ps2_keyboard_init(){
    if(!ps2_command(0xADu))return false; /* disable first PS/2 port */
    for(uint32_t n=0;n<64u&&(in8(0x64u)&1u);++n)(void)in8(0x60u);
    if(!ps2_command(0x20u))return false; /* read controller configuration */
    uint8_t config=0;
    if(!ps2_read(&config))return false;
    config=(uint8_t)((config|0x41u)&~0x10u); /* IRQ1 + translation, port enabled */
    if(!ps2_command(0x60u)||!ps2_data(config))return false;
    if(!ps2_command(0xAEu))return false; /* enable first PS/2 port */
    if(!ps2_device_byte(0xF5u))return false; /* disable scanning during setup */
    /* Keep the keyboard in its default Set-2 mode. The controller's
     * translation bit (config bit 6 above) converts Set-2 traffic to the
     * Set-1 byte stream consumed by translate_set1(). Forcing Set 1 here
     * would double-apply translation on common 8042-compatible controllers. */
    if(!ps2_device_byte(0xF4u))return false; /* enable scanning */
    return true;
}
}
/* Single-producer (IRQ) / single-consumer (syscall) ring. Publish the
 * byte before head with release semantics; consumer acquires head before
 * reading the slot and publishes tail only after consuming it. Volatile
 * alone does not provide the C++ inter-context ordering contract. */
extern "C" void koronos_console_input_push(uint8_t byte){
    const uint32_t h=__atomic_load_n(&head,__ATOMIC_RELAXED);
    const uint32_t next=(h+1u)%CAP;
    const uint32_t t=__atomic_load_n(&tail,__ATOMIC_ACQUIRE);
    if(next==t){__atomic_fetch_add(&dropped,1u,__ATOMIC_RELAXED);return;}
    ring[h]=byte;
    __atomic_store_n(&head,next,__ATOMIC_RELEASE);
}
extern "C" int koronos_console_input_pop(void){
    const uint32_t t=__atomic_load_n(&tail,__ATOMIC_RELAXED);
    const uint32_t h=__atomic_load_n(&head,__ATOMIC_ACQUIRE);
    if(t==h)return -1;
    const uint8_t value=ring[t];
    __atomic_store_n(&tail,(t+1u)%CAP,__ATOMIC_RELEASE);
    return (int)value;
}
extern "C" uint32_t koronos_console_input_available(void){
    const uint32_t h=__atomic_load_n(&head,__ATOMIC_ACQUIRE);
    const uint32_t t=__atomic_load_n(&tail,__ATOMIC_ACQUIRE);
    return (h+CAP-t)%CAP;
}
extern "C" uint32_t koronos_console_input_dropped(void){
    return __atomic_load_n(&dropped,__ATOMIC_RELAXED);
}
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
    keyboard_ready=ps2_keyboard_init()?1u:0u;
    out8(0x3F9u,0x01u);out8(0x3FCu,0x0Bu);
    for(uint32_t guard=0;guard<64u;++guard){if((in8(0x3FDu)&1u)==0u)break;(void)in8(0x3F8u);}
    /* IRQ0 PIT and IRQ4 COM1 are always enabled; expose IRQ1 only after the
     * controller and device acknowledge Set-1 scanning successfully. */
    out8(0x21u,keyboard_ready?0xECu:0xEEu);out8(0xA1u,0xFFu);
}
extern "C" uint32_t koronos_keyboard_input_ready(void){return keyboard_ready;}
extern "C" void koronos_console_stop(void){
    (void)ps2_command(0xADu);
    keyboard_ready=0;
    out8(0x3F9u,0);out8(0x21u,0xFFu);out8(0xA1u,0xFFu);
}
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
