#include "chm_compositor.hpp"
#include <array>
#include <iostream>
#include <memory>
#define CHECK(x) do{if(!(x)){std::cerr<<"failed: " #x " line "<<__LINE__<<"\n";return 1;}}while(0)
int main(){
 using namespace chm::desktop;
 bool rejected=false;try{Surface bad(0,4);}catch(const std::invalid_argument&){rejected=true;}CHECK(rejected);
 auto base=std::make_shared<Surface>(4,4,Pixel{255,0,0,255});
 auto overlay=std::make_shared<Surface>(2,2,Pixel{0,0,255,128});
 CHECK(!base->set_pixel(-1,0,{0,0,0,255}));
 CHECK(base->fill_rect({-2,-2,3,3},{0,255,0,255}));
 auto damage=base->take_damage();CHECK(!damage.empty());
 Compositor c(4,4,0xff000000);
 CHECK(c.attach(1,base,0,0));CHECK(c.attach(2,overlay,1,1));CHECK(!c.attach(2,overlay,0,0));
 std::array<std::uint32_t,20> out{};CHECK(!c.compose(out.data(),3));CHECK(c.compose(out.data(),5));
 CHECK(out[0]==0x0000ff00u); // clipped fill
 CHECK(out[1*5+1]==0x007f0080u || out[1*5+1]==0x007f007fu); // alpha over red
 CHECK(c.move(2,20,20));CHECK(c.compose(out.data(),5));CHECK(out[0]==0x0000ff00u);
 CHECK(c.set_visible(2,false));CHECK(c.raise(1));CHECK(c.detach(2));CHECK(!c.detach(2));
 CHECK(!c.move(999,0,0));
 auto hidden=std::make_shared<Surface>(1,1,Pixel{0,0,255,0});CHECK(c.attach(3,hidden,0,0));
 CHECK(c.compose(out.data(),5));CHECK(out[0]==0x0000ff00u);
 std::cout<<"native compositor surface tests passed\n";
}
