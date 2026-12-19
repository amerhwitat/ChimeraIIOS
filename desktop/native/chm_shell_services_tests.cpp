#include "chm_shell_services.hpp"
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
namespace fs=std::filesystem;
static void check(bool b,const char*x,int n){if(!b){std::cerr<<"failed "<<x<<" line "<<n<<'\n';std::exit(1);}}
#define CHECK(x) check(static_cast<bool>(x),#x,__LINE__)
int main(){
 chm::shell::ChangeBroker b(2);auto a=b.publish("A","created","fs:/a");b.publish("B","deleted","fs:/b");b.publish("A","changed","fs:/c");b.publish("A","renamed","fs:/d");auto ev=b.poll("A",a,2);CHECK(ev.size()==2&&ev[0].kind=="changed");CHECK(b.poll("B",0,2).size()==1&&b.poll("C",0,2).empty());
 chm::shell::TaskbarHoverActivator h(500);h.enter(1000);CHECK(!h.should_activate(1499)&&h.should_activate(1500));h.leave();CHECK(!h.should_activate(2000));
 using chm::shell::DropAction;chm::shell::DropRequest d;d.same_session=d.source_exists=d.target_is_directory=d.target_is_desktop=true;CHECK(chm::shell::evaluate_drop(d)==DropAction::CreateSessionShortcut);d.source_is_symlink=true;CHECK(chm::shell::evaluate_drop(d)==DropAction::Reject);d.source_is_symlink=false;d.same_session=false;CHECK(chm::shell::evaluate_drop(d)==DropAction::Reject);
 auto m=chm::shell::choose_display_mode({{1920,1080},{800,600},{640,480}});CHECK(m.width==800&&m.height==600);m=chm::shell::choose_display_mode({{1024,768},{640,480}});CHECK(m.width==640&&m.height==480);
 auto base=fs::temp_directory_path()/"chm-query-selftest";std::error_code ec;fs::remove_all(base,ec);fs::create_directories(base/"folder");{std::ofstream(base/"alpha-note.txt")<<"x";}{std::ofstream(base/"folder"/"nested-note.txt")<<"x";}chm::namespace_fs::ReadOnlyFilesystemNamespace ns(base);chm::shell::FilesystemQueryProvider q(ns);auto hits=q.search("NOTE",10,8);CHECK(hits.size()==2);fs::remove_all(base,ec);std::cout<<"shell service tests passed\n";
}