#include "chimera/input.h"
namespace {
static koronos_input_event queue[KORONOS_INPUT_QUEUE_CAPACITY];
static volatile uint32_t head=0,tail=0,dropped=0;
static uint32_t modifiers=0;
static bool extended=false,mouse_sync=false;
static uint8_t mouse_packet[3]{},mouse_index=0,mouse_buttons=0;
static bool enqueue(const koronos_input_event&e){
 const uint32_t h=__atomic_load_n(&head,__ATOMIC_RELAXED);
 const uint32_t next=(h+1u)%KORONOS_INPUT_QUEUE_CAPACITY;
 if(next==__atomic_load_n(&tail,__ATOMIC_ACQUIRE)){__atomic_add_fetch(&dropped,1u,__ATOMIC_RELAXED);return false;}
 queue[h]=e;__atomic_store_n(&head,next,__ATOMIC_RELEASE);return true;
}
static uint8_t map_modifier(uint8_t code,bool ext){
 if(code==0x2a||code==0x36)return KORONOS_MOD_SHIFT;
 if(code==0x1d)return KORONOS_MOD_CTRL;
 if(code==0x38)return KORONOS_MOD_ALT;
 (void)ext;return 0;
}
}
extern "C" int koronos_input_init(void){
 __atomic_store_n(&head,0u,__ATOMIC_RELAXED);__atomic_store_n(&tail,0u,__ATOMIC_RELAXED);
 __atomic_store_n(&dropped,0u,__ATOMIC_RELAXED);modifiers=0;extended=false;
 mouse_sync=false;mouse_index=0;mouse_buttons=0;return 0;
}
extern "C" int koronos_input_ps2_keyboard_set1(uint8_t byte){
 if(byte==0xe0u){extended=true;return 0;}
 const bool released=(byte&0x80u)!=0;const uint8_t code=byte&0x7fu;const bool ext=extended;extended=false;
 const uint8_t mod=map_modifier(code,ext);
 if(mod){if(released)modifiers&=~mod;else modifiers|=mod;}
 if(!ext&&code==0x3au&&!released)modifiers^=KORONOS_MOD_CAPS;
 koronos_input_event e{};e.type=KORONOS_INPUT_KEY;e.code=code|(ext?0x100u:0u);
 e.pressed=released?0u:1u;e.modifiers=modifiers;
 return enqueue(e)?1:-1;
}
extern "C" int koronos_input_ps2_mouse_byte(uint8_t byte){
 if(mouse_index==0u&&(byte&0x08u)==0u)return 0;
 mouse_packet[mouse_index++]=byte;
 if(mouse_index<3u)return 0;
 mouse_index=0;
 const uint8_t flags=mouse_packet[0];
 if(flags&0xc0u)return 0; // Ignore packets with X/Y overflow.
 const int32_t dx=(flags&0x10u)?static_cast<int32_t>(mouse_packet[1])-256:mouse_packet[1];
 const int32_t dy=(flags&0x20u)?static_cast<int32_t>(mouse_packet[2])-256:mouse_packet[2];
 const uint8_t buttons=flags&0x07u;
 koronos_input_event e{};e.type=KORONOS_INPUT_POINTER;e.x=dx;e.y=-dy;
 e.buttons=buttons;e.pressed=static_cast<uint8_t>(buttons!=mouse_buttons);e.modifiers=modifiers;
 mouse_buttons=buttons;
 return enqueue(e)?1:-1;
}
extern "C" int koronos_input_poll(koronos_input_event*out){
 if(!out)return -1;
 const uint32_t t=__atomic_load_n(&tail,__ATOMIC_RELAXED);
 if(t==__atomic_load_n(&head,__ATOMIC_ACQUIRE))return 0;
 *out=queue[t];__atomic_store_n(&tail,(t+1u)%KORONOS_INPUT_QUEUE_CAPACITY,__ATOMIC_RELEASE);return 1;
}
extern "C" uint32_t koronos_input_dropped(void){return __atomic_load_n(&dropped,__ATOMIC_RELAXED);}
