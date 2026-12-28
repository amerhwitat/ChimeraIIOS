#include "chimera/input.h"
namespace {\nstatic_assert((KORONOS_INPUT_QUEUE_CAPACITY & (KORONOS_INPUT_QUEUE_CAPACITY-1u))==0u, "input queue capacity must be a power of two");
struct QueueCell { volatile uint32_t sequence; koronos_input_event event; };
static QueueCell queue[KORONOS_INPUT_QUEUE_CAPACITY];
static volatile uint32_t enqueue_position=0,dequeue_position=0,dropped=0;
static volatile uint32_t modifiers=0;
static bool extended=false;
static uint8_t mouse_packet[3]{},mouse_index=0,mouse_buttons=0;
static bool enqueue(const koronos_input_event&e){
 uint32_t pos=__atomic_load_n(&enqueue_position,__ATOMIC_RELAXED);
 QueueCell*cell=nullptr;
 for(;;){
  cell=&queue[pos&(KORONOS_INPUT_QUEUE_CAPACITY-1u)];
  const uint32_t seq=__atomic_load_n(&cell->sequence,__ATOMIC_ACQUIRE);
  const int32_t diff=static_cast<int32_t>(seq-pos);
  if(diff==0){
   uint32_t expected=pos;
   if(__atomic_compare_exchange_n(&enqueue_position,&expected,pos+1u,false,__ATOMIC_RELAXED,__ATOMIC_RELAXED))break;
   pos=expected;
  }else if(diff<0){__atomic_add_fetch(&dropped,1u,__ATOMIC_RELAXED);return false;}
  else pos=__atomic_load_n(&enqueue_position,__ATOMIC_RELAXED);
 }
 cell->event=e;
 __atomic_store_n(&cell->sequence,pos+1u,__ATOMIC_RELEASE);
 return true;
}
static uint8_t map_modifier(uint8_t code){
 if(code==0x2a||code==0x36)return KORONOS_MOD_SHIFT;
 if(code==0x1d)return KORONOS_MOD_CTRL;
 if(code==0x38)return KORONOS_MOD_ALT;
 return 0;
}
}
extern "C" int koronos_input_init(void){
 for(uint32_t i=0;i<KORONOS_INPUT_QUEUE_CAPACITY;++i)
  __atomic_store_n(&queue[i].sequence,i,__ATOMIC_RELAXED);
 __atomic_store_n(&enqueue_position,0u,__ATOMIC_RELAXED);
 __atomic_store_n(&dequeue_position,0u,__ATOMIC_RELAXED);
 __atomic_store_n(&dropped,0u,__ATOMIC_RELAXED);
 __atomic_store_n(&modifiers,0u,__ATOMIC_RELAXED);
 extended=false;mouse_index=0;mouse_buttons=0;return 0;
}
extern "C" int koronos_input_ps2_keyboard_set1(uint8_t byte){
 if(byte==0xe0u){extended=true;return 0;}
 const bool released=(byte&0x80u)!=0;const uint8_t code=byte&0x7fu;const bool ext=extended;extended=false;
 const uint8_t mod=map_modifier(code);
 uint32_t mods=__atomic_load_n(&modifiers,__ATOMIC_RELAXED);
 if(mod){if(released)mods&=~mod;else mods|=mod;}
 if(!ext&&code==0x3au&&!released)mods^=KORONOS_MOD_CAPS;
 __atomic_store_n(&modifiers,mods,__ATOMIC_RELEASE);
 koronos_input_event e{};e.type=KORONOS_INPUT_KEY;e.code=code|(ext?0x100u:0u);
 e.pressed=released?0u:1u;e.modifiers=mods;
 return enqueue(e)?1:-1;
}
extern "C" int koronos_input_ps2_mouse_byte(uint8_t byte){
 if(mouse_index==0u&&(byte&0x08u)==0u)return 0;
 mouse_packet[mouse_index++]=byte;
 if(mouse_index<3u)return 0;
 mouse_index=0;
 const uint8_t flags=mouse_packet[0];
 if(flags&0xc0u)return 0;
 const int32_t dx=(flags&0x10u)?static_cast<int32_t>(mouse_packet[1])-256:mouse_packet[1];
 const int32_t dy=(flags&0x20u)?static_cast<int32_t>(mouse_packet[2])-256:mouse_packet[2];
 const uint8_t buttons=flags&0x07u;
 koronos_input_event e{};e.type=KORONOS_INPUT_POINTER;e.x=dx;e.y=-dy;
 e.buttons=buttons;e.pressed=static_cast<uint8_t>(buttons!=mouse_buttons);
 e.modifiers=__atomic_load_n(&modifiers,__ATOMIC_ACQUIRE);
 mouse_buttons=buttons;
 return enqueue(e)?1:-1;
}
extern "C" int koronos_input_poll(koronos_input_event*out){
 if(!out)return -1;
 uint32_t pos=__atomic_load_n(&dequeue_position,__ATOMIC_RELAXED);
 QueueCell*cell=nullptr;
 for(;;){
  cell=&queue[pos&(KORONOS_INPUT_QUEUE_CAPACITY-1u)];
  const uint32_t seq=__atomic_load_n(&cell->sequence,__ATOMIC_ACQUIRE);
  const int32_t diff=static_cast<int32_t>(seq-(pos+1u));
  if(diff==0){
   uint32_t expected=pos;
   if(__atomic_compare_exchange_n(&dequeue_position,&expected,pos+1u,false,__ATOMIC_RELAXED,__ATOMIC_RELAXED))break;
   pos=expected;
  }else if(diff<0)return 0;
  else pos=__atomic_load_n(&dequeue_position,__ATOMIC_RELAXED);
 }
 *out=cell->event;
 __atomic_store_n(&cell->sequence,pos+KORONOS_INPUT_QUEUE_CAPACITY,__ATOMIC_RELEASE);
 return 1;
}
extern "C" uint32_t koronos_input_dropped(void){return __atomic_load_n(&dropped,__ATOMIC_RELAXED);}
