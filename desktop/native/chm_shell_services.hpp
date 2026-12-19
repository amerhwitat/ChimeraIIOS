#pragma once
#include "chm_namespace.hpp"
#include <algorithm>
#include <cctype>
#include <cstdint>
#include <deque>
#include <map>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
namespace chm::shell {
struct ChangeEvent { std::uint64_t sequence=0; std::string session,kind,item_id; };
class ChangeBroker {
 public:
  explicit ChangeBroker(std::size_t capacity=256):capacity_(capacity){if(!capacity_)throw std::invalid_argument("event capacity must be positive");}
  std::uint64_t publish(const std::string&s,const std::string&k,const std::string&id){if(s.empty()||k.empty()||id.empty())throw std::invalid_argument("invalid change event");auto&q=queues_[s];auto n=++sequence_;q.push_back({n,s,k,id});while(q.size()>capacity_)q.pop_front();return n;}
  std::vector<ChangeEvent> poll(const std::string&s,std::uint64_t after,std::size_t limit=64)const{if(s.empty()||!limit||limit>capacity_)throw std::invalid_argument("invalid event poll");std::vector<ChangeEvent>o;auto i=queues_.find(s);if(i==queues_.end())return o;for(const auto&e:i->second)if(e.sequence>after){o.push_back(e);if(o.size()==limit)break;}return o;}
 private:std::size_t capacity_;std::uint64_t sequence_=0;std::map<std::string,std::deque<ChangeEvent>>queues_;
};
struct SearchHit { namespace_fs::Entry entry; unsigned depth=0; };
class QueryProvider { public:virtual ~QueryProvider()=default;virtual std::vector<SearchHit> search(const std::string&,std::size_t=100,unsigned=12)const=0; };
class FilesystemQueryProvider final:public QueryProvider {
 public:explicit FilesystemQueryProvider(const namespace_fs::ReadOnlyFilesystemNamespace&f):fs_(f){}
  std::vector<SearchHit> search(const std::string&q,std::size_t limit=100,unsigned depth=12)const override{
   if(q.empty()||!limit||limit>1000||depth>32)throw std::invalid_argument("invalid search bounds");
   std::string needle=q;std::transform(needle.begin(),needle.end(),needle.begin(),[](unsigned char c){return static_cast<char>(std::tolower(c));});
   std::deque<std::pair<std::string,unsigned>>todo{{"fs:/",0}};std::vector<SearchHit>hits;
   while(!todo.empty()&&hits.size()<limit){auto cur=std::move(todo.front());todo.pop_front();std::size_t offset=0;bool more=true;
    while(more&&hits.size()<limit){auto page=fs_.enumerate(cur.first,offset,256);offset=page.next_offset;more=page.has_more;for(const auto&e:page.entries){std::string name=e.name;std::transform(name.begin(),name.end(),name.begin(),[](unsigned char c){return static_cast<char>(std::tolower(c));});if(name.find(needle)!=std::string::npos)hits.push_back({e,cur.second});if(e.can_enumerate&&cur.second<depth)todo.emplace_back(e.id,cur.second+1);if(hits.size()>=limit)break;}}
   }return hits;
  }
 private:const namespace_fs::ReadOnlyFilesystemNamespace&fs_;
};
enum class DropAction{Reject,CreateSessionShortcut,Move};
struct DropRequest{bool same_session=false,source_is_symlink=false,source_exists=false,target_is_desktop=false,target_is_directory=false,source_writable=false,target_writable=false,shortcut_allowed=true;};
inline DropAction evaluate_drop(const DropRequest&r){if(!r.same_session||!r.source_exists||r.source_is_symlink||!r.target_is_directory)return DropAction::Reject;if(r.target_is_desktop&&r.shortcut_allowed)return DropAction::CreateSessionShortcut;if(r.source_writable&&r.target_writable)return DropAction::Move;return DropAction::Reject;}
class TaskbarHoverActivator{public:explicit TaskbarHoverActivator(std::uint64_t d=500):delay_(d){}void enter(std::uint64_t n)noexcept{entered_=n;active_=true;}void leave()noexcept{active_=false;}bool should_activate(std::uint64_t n)const noexcept{return active_&&n>=entered_&&n-entered_>=delay_;}private:std::uint64_t delay_,entered_=0;bool active_=false;};
struct DisplayMode{unsigned width=0,height=0;};
inline DisplayMode choose_display_mode(const std::vector<DisplayMode>&v,DisplayMode preferred={1280,800}){if(v.empty())return{800,600};auto p=std::find_if(v.begin(),v.end(),[&](const DisplayMode&m){return m.width==preferred.width&&m.height==preferred.height;});if(p!=v.end())return*p;auto f=std::find_if(v.begin(),v.end(),[](const DisplayMode&m){return m.width==800&&m.height==600;});if(f!=v.end())return*f;return*std::min_element(v.begin(),v.end(),[](const DisplayMode&a,const DisplayMode&b){return static_cast<std::uint64_t>(a.width)*a.height<static_cast<std::uint64_t>(b.width)*b.height;});}
}