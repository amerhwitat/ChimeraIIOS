#include "chm_window_manager.hpp"
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#define CHECK(x) do { if(!(x)){std::cerr<<"failed: " #x " at "<<__LINE__<<"\n";return 1;} } while(0)
int main() {
  using namespace chm::desktop;
  Session s; CHECK(s.state()==SessionState::Cold);
  s.begin(); s.ready(); CHECK(s.state()==SessionState::Running);
  s.request_stop(); s.stopped(); CHECK(s.state()==SessionState::Stopped);
  bool rejected=false; try{s.begin();}catch(const std::logic_error&){rejected=true;} CHECK(rejected);

  WindowManager wm("aurora-user-1",800,600);
  const auto a=wm.create("Files",Rect{-20,-10,900,700});
  CHECK(wm.windows().back().bounds.x==0 && wm.windows().back().bounds.y==0);
  CHECK(wm.windows().back().bounds.width==800 && wm.windows().back().bounds.height==600);
  const auto b=wm.create("Terminal",Rect{40,50,320,240});
  CHECK(wm.focused()==b);
  CHECK(wm.route_pointer_target(60,70)==b);
  CHECK(wm.capture_pointer(a)); CHECK(wm.route_pointer_target(790,590)==a);
  wm.release_pointer(a); CHECK(wm.route_pointer_target(790,590)==a);
  CHECK(wm.minimize(b)); CHECK(wm.focused()==a);
  CHECK(!wm.route_pointer_target(60,70) || wm.route_pointer_target(60,70)==a);
  CHECK(wm.restore(b)); CHECK(wm.focused()==b);
  CHECK(wm.maximize(a)); CHECK(wm.windows().back().bounds.width==800);
  CHECK(wm.close(a)); CHECK(!wm.close(a)); CHECK(wm.focused()==b);
  CHECK(!wm.focus(9999)); CHECK(!wm.capture_pointer(9999));
  rejected=false; try { WindowManager bad("",800,600); } catch(const std::invalid_argument&) {rejected=true;} CHECK(rejected);
  std::cout<<"native window/session tests passed\n";
}
