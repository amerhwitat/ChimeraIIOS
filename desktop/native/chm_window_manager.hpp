#pragma once
#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace chm::desktop {

enum class SessionState { Cold, Starting, Running, Stopping, Stopped, Failed };
enum class WindowState { Normal, Minimized, Maximized };
struct Rect { int x=0, y=0, width=640, height=480; };
struct Window {
  std::uint64_t id=0;
  std::string session, title;
  Rect bounds;
  WindowState state=WindowState::Normal;
  bool visible=true;
  bool focused=false;
};

class Session {
 public:
  SessionState state() const noexcept { return state_; }
  void begin() { transition(SessionState::Cold, SessionState::Starting); }
  void ready() { transition(SessionState::Starting, SessionState::Running); }
  void request_stop() { transition(SessionState::Running, SessionState::Stopping); }
  void stopped() { transition(SessionState::Stopping, SessionState::Stopped); }
  void fail() {
    if (state_==SessionState::Stopped || state_==SessionState::Failed)
      throw std::logic_error("terminal session cannot fail again");
    state_=SessionState::Failed;
  }
 private:
  void transition(SessionState from, SessionState to) {
    if (state_!=from) throw std::logic_error("invalid desktop session transition");
    state_=to;
  }
  SessionState state_=SessionState::Cold;
};

class WindowManager {
 public:
  explicit WindowManager(std::string session, int width, int height)
      : session_(std::move(session)), width_(width), height_(height) {
    if (session_.empty() || width_<=0 || height_<=0)
      throw std::invalid_argument("invalid window manager output/session");
  }

  std::uint64_t create(std::string title, Rect bounds) {
    if (title.empty()) throw std::invalid_argument("window title is empty");
    bounds=clamp(bounds);
    const auto id=next_id_++;
    windows_.push_back(Window{id,session_,std::move(title),bounds});
    focus(id);
    return id;
  }

  bool close(std::uint64_t id) {
    auto it=find(id);
    if (it==windows_.end()) return false;
    const bool had_focus=it->focused;
    if (captured_==id) captured_=0;
    windows_.erase(it);
    if (had_focus) focus_topmost();
    return true;
  }

  bool focus(std::uint64_t id) {
    auto it=find(id);
    if (it==windows_.end() || !it->visible) return false;
    for (auto &w:windows_) w.focused=false;
    it->focused=true;
    if (it+1!=windows_.end()) {
      Window selected=std::move(*it);
      windows_.erase(it);
      windows_.push_back(std::move(selected));
    }
    return true;
  }

  bool minimize(std::uint64_t id) {
    auto it=find(id);
    if (it==windows_.end()) return false;
    it->visible=false; it->focused=false; it->state=WindowState::Minimized;
    if (captured_==id) captured_=0;
    focus_topmost();
    return true;
  }

  bool restore(std::uint64_t id) {
    auto it=find(id);
    if (it==windows_.end()) return false;
    it->visible=true; it->state=WindowState::Normal;
    return focus(id);
  }

  bool maximize(std::uint64_t id) {
    auto it=find(id);
    if (it==windows_.end() || !it->visible) return false;
    it->bounds=Rect{0,0,width_,height_}; it->state=WindowState::Maximized;
    return focus(id);
  }

  bool move_resize(std::uint64_t id, Rect bounds) {
    auto it=find(id);
    if (it==windows_.end() || !it->visible) return false;
    it->bounds=clamp(bounds); it->state=WindowState::Normal;
    return true;
  }

  bool capture_pointer(std::uint64_t id) {
    auto it=find(id);
    if (it==windows_.end() || !it->visible) return false;
    captured_=id; return true;
  }
  void release_pointer(std::uint64_t id) noexcept {
    if (captured_==id) captured_=0;
  }
  std::uint64_t route_pointer_target(int x, int y) const noexcept {
    if (captured_!=0) return captured_;
    for (auto it=windows_.rbegin();it!=windows_.rend();++it) {
      const auto &r=it->bounds;
      if (it->visible && x>=r.x && y>=r.y &&
          x<r.x+r.width && y<r.y+r.height) return it->id;
    }
    return 0;
  }
  const std::vector<Window>& windows() const noexcept { return windows_; }
  std::uint64_t focused() const noexcept {
    for (const auto &w:windows_) if (w.focused) return w.id;
    return 0;
  }
  std::uint64_t captured() const noexcept { return captured_; }

 private:
  using Iterator=std::vector<Window>::iterator;
  Iterator find(std::uint64_t id) {
    return std::find_if(windows_.begin(),windows_.end(),
      [id](const Window&w){return w.id==id;});
  }
  Rect clamp(Rect r) const {
    r.width=std::clamp(r.width,64,width_);
    r.height=std::clamp(r.height,48,height_);
    r.x=std::clamp(r.x,0,width_-r.width);
    r.y=std::clamp(r.y,0,height_-r.height);
    return r;
  }
  void focus_topmost() {
    for (auto it=windows_.rbegin();it!=windows_.rend();++it) {
      if (it->visible) { focus(it->id); return; }
    }
  }
  std::string session_;
  int width_,height_;
  std::uint64_t next_id_=1,captured_=0;
  std::vector<Window> windows_;
};

} // namespace chm::desktop
