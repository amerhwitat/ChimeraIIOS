#include "chimera/input.h"
#include <cassert>
int main(){
 koronos_input_event e{};
 assert(koronos_input_init()==0);assert(koronos_input_poll(&e)==0);
 assert(koronos_input_ps2_keyboard_set1(0x2a)==1);assert(koronos_input_poll(&e)==1);
 assert(e.type==KORONOS_INPUT_KEY&&e.code==0x2a&&e.pressed&&(e.modifiers&KORONOS_MOD_SHIFT));
 assert(koronos_input_ps2_keyboard_set1(0xaa)==1);assert(koronos_input_poll(&e)==1);assert(!e.pressed&&!(e.modifiers&KORONOS_MOD_SHIFT));
 assert(koronos_input_ps2_keyboard_set1(0xe0)==0);assert(koronos_input_ps2_keyboard_set1(0x48)==1);
 assert(koronos_input_poll(&e)==1&&e.code==0x148&&e.pressed);
 assert(koronos_input_ps2_keyboard_set1(0x3a)==1);assert(koronos_input_poll(&e)==1&&(e.modifiers&KORONOS_MOD_CAPS));
 assert(koronos_input_ps2_mouse_byte(0x08)==0);assert(koronos_input_ps2_mouse_byte(5)==0);assert(koronos_input_ps2_mouse_byte(3)==1);
 assert(koronos_input_poll(&e)==1&&e.type==KORONOS_INPUT_POINTER&&e.x==5&&e.y==-3);
 assert(koronos_input_ps2_mouse_byte(0x19)==0);assert(koronos_input_ps2_mouse_byte(0xff)==0);assert(koronos_input_ps2_mouse_byte(0x01)==1);
 assert(koronos_input_poll(&e)==1&&e.x==-1&&e.y==-1&&(e.buttons&1));
 assert(koronos_input_ps2_mouse_byte(0x48)==0);assert(koronos_input_ps2_mouse_byte(0)==0);assert(koronos_input_ps2_mouse_byte(0)==0); // overflow discarded
 for(unsigned i=0;i<300;++i)(void)koronos_input_ps2_keyboard_set1(0x1e);
 assert(koronos_input_dropped()>0);
 assert(koronos_input_init()==0&&koronos_input_dropped()==0);
 return 0;
}
