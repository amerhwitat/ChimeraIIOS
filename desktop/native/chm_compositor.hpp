#pragma once
#include <algorithm>
#include <cstdint>
#include <memory>
#include <stdexcept>
#include <utility>
#include <vector>

namespace chm::desktop {
struct DamageRect { int x=0, y=0, width=0, height=0; };
struct Pixel { std::uint8_t r=0,g=0,b=0,a=255; };

class Surface {
 public:
  Surface(int width,int height,Pixel clear={0,0,0,0})
      : width_(width),height_(height) {
    if(width<=0||height<=0) throw std::invalid_argument("surface dimensions must be positive");
    const auto count=static_cast<std::uint64_t>(width)*static_cast<std::uint64_t>(height);
    if(count>64u*1024u*1024u) throw std::length_error("surface exceeds 64M pixels");
    pixels_.assign(static_cast<std::size_t>(count),pack(clear));
    damage_.push_back({0,0,width,height});
  }
  int width() const noexcept{return width_;}
  int height() const noexcept{return height_;}
  bool set_pixel(int x,int y,Pixel p) {
    if(x<0||y<0||x>=width_||y>=height_) return false;
    pixels_[index(x,y)]=pack(p); add_damage({x,y,1,1}); return true;
  }
  bool fill_rect(DamageRect r,Pixel p) {
    r=clip(r,width_,height_); if(empty(r)) return false;
    const auto value=pack(p);
    for(int y=r.y;y<r.y+r.height;++y)
      std::fill(pixels_.begin()+static_cast<std::ptrdiff_t>(index(r.x,y)),
                pixels_.begin()+static_cast<std::ptrdiff_t>(index(r.x+r.width,y)),value);
    add_damage(r); return true;
  }
  const std::vector<std::uint32_t>& pixels() const noexcept{return pixels_;}
  std::vector<DamageRect> take_damage(){auto out=std::move(damage_);damage_.clear();return out;}
  void mark_all_dirty(){add_damage({0,0,width_,height_});}
 private:
  static std::uint32_t pack(Pixel p) noexcept {
    return (static_cast<std::uint32_t>(p.a)<<24)|(static_cast<std::uint32_t>(p.r)<<16)|
           (static_cast<std::uint32_t>(p.g)<<8)|p.b;
  }
  static bool empty(DamageRect r) noexcept{return r.width<=0||r.height<=0;}
  static DamageRect clip(DamageRect r,int w,int h) noexcept {
    const long long x0=std::max<long long>(0,r.x),y0=std::max<long long>(0,r.y);
    const long long x1=std::min<long long>(w,static_cast<long long>(r.x)+r.width);
    const long long y1=std::min<long long>(h,static_cast<long long>(r.y)+r.height);
    if(x1<=x0||y1<=y0)return {};
    return {static_cast<int>(x0),static_cast<int>(y0),static_cast<int>(x1-x0),static_cast<int>(y1-y0)};
  }
  std::size_t index(int x,int y) const noexcept{return static_cast<std::size_t>(y)*width_+x;}
  void add_damage(DamageRect r) {
    r=clip(r,width_,height_); if(empty(r))return;
    for(auto &d:damage_){
      const long long ax2=static_cast<long long>(d.x)+d.width, ay2=static_cast<long long>(d.y)+d.height;
      const long long bx2=static_cast<long long>(r.x)+r.width, by2=static_cast<long long>(r.y)+r.height;
      if(r.x<=ax2&&bx2>=d.x&&r.y<=ay2&&by2>=d.y){
        const int x=std::min(d.x,r.x),y=std::min(d.y,r.y);
        d={x,y,static_cast<int>(std::max(ax2,bx2)-x),static_cast<int>(std::max(ay2,by2)-y)};
        return;
      }
    }
    damage_.push_back(r);
  }
  int width_,height_;
  std::vector<std::uint32_t> pixels_;
  std::vector<DamageRect> damage_;
};

class Compositor {
 public:
  explicit Compositor(int width,int height,std::uint32_t background=0xff20242a)
      : width_(width),height_(height),background_(background) {
    if(width<=0||height<=0)throw std::invalid_argument("invalid compositor output size");
  }
  bool attach(std::uint64_t id,std::shared_ptr<Surface> surface,int x,int y) {
    if(id==0||!surface||find(id)!=layers_.end())return false;
    layers_.push_back({id,std::move(surface),x,y,true});return true;
  }
  bool detach(std::uint64_t id) {
    auto it=find(id);if(it==layers_.end())return false;layers_.erase(it);return true;
  }
  bool move(std::uint64_t id,int x,int y) {
    auto it=find(id);if(it==layers_.end())return false;it->x=x;it->y=y;it->visible=true;return true;
  }
  bool set_visible(std::uint64_t id,bool visible) {
    auto it=find(id);if(it==layers_.end())return false;it->visible=visible;return true;
  }
  bool raise(std::uint64_t id) {
    auto it=find(id);if(it==layers_.end())return false;
    Layer l=std::move(*it);layers_.erase(it);layers_.push_back(std::move(l));return true;
  }
  bool compose(std::uint32_t* output,int pitch_pixels) {
    if(!output||pitch_pixels<width_)return false;
    for(int y=0;y<height_;++y)std::fill(output+static_cast<std::ptrdiff_t>(y)*pitch_pixels,
        output+static_cast<std::ptrdiff_t>(y)*pitch_pixels+width_,background_);
    for(const auto &layer:layers_){
      if(!layer.visible)continue;
      const auto &s=*layer.surface;const auto &pixels=s.pixels();
      const int x0=std::max(0,layer.x),y0=std::max(0,layer.y);
      const int x1=static_cast<int>(std::min<long long>(width_,static_cast<long long>(layer.x)+s.width()));
      const int y1=static_cast<int>(std::min<long long>(height_,static_cast<long long>(layer.y)+s.height()));
      if(x1<=x0||y1<=y0)continue;
      for(int y=y0;y<y1;++y)for(int x=x0;x<x1;++x){
        const int sx=x-layer.x,sy=y-layer.y;
        const auto src=pixels[static_cast<std::size_t>(sy)*s.width()+sx];
        auto &dst=output[static_cast<std::ptrdiff_t>(y)*pitch_pixels+x];
        const unsigned a=(src>>24)&255u;
        if(a==255u)dst=src&0x00ffffffu;
        else if(a!=0u){
          const unsigned inv=255u-a;
          const unsigned sr=(src>>16)&255u,sg=(src>>8)&255u,sb=src&255u;
          const unsigned dr=(dst>>16)&255u,dg=(dst>>8)&255u,db=dst&255u;
          dst=((a*sr+inv*dr+127u)/255u<<16)|((a*sg+inv*dg+127u)/255u<<8)|
              ((a*sb+inv*db+127u)/255u);
        }
      }
    }
    return true;
  }
 private:
  struct Layer{std::uint64_t id;std::shared_ptr<Surface> surface;int x,y;bool visible;};
  using Iterator=std::vector<Layer>::iterator;
  Iterator find(std::uint64_t id){return std::find_if(layers_.begin(),layers_.end(),
      [id](const Layer&l){return l.id==id;});}
  int width_,height_;std::uint32_t background_;
  std::vector<Layer> layers_;
};
} // namespace chm::desktop
