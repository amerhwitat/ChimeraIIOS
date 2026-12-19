#include "chm_namespace.hpp"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
namespace fs=std::filesystem;
int main(){
 const fs::path base=fs::temp_directory_path()/"chm-namespace-selftest",root=base/"root",outside=base/"outside";std::error_code ec;fs::remove_all(base,ec);
 fs::create_directories(root/"folder");fs::create_directories(outside);{std::ofstream(root/"alpha.txt")<<"not read";}{std::ofstream(root/"folder"/"nested.txt")<<"nested";}{std::ofstream(outside/"secret.txt")<<"outside";}
 fs::create_directory_symlink(outside,root/"escape",ec);
 try{
  chm::namespace_fs::ReadOnlyFilesystemNamespace p(root);auto first=p.enumerate("fs:/",0,1);assert(first.entries.size()==1&&first.has_more&&first.next_offset==1);
  auto again=p.enumerate("fs:/",0,1);assert(first.entries.front().id==again.entries.front().id);auto all=p.enumerate("fs:/",0,32);assert(all.entries.size()>=2);
  bool file=false,folder=false,link=false;std::string folder_id,link_id;
  for(const auto&e:all.entries){assert(e.read_only);if(e.name=="alpha.txt"){file=true;assert(e.kind=="file"&&e.size>0);}if(e.name=="folder"){folder=true;folder_id=e.id;assert(e.can_enumerate);}if(e.name=="escape"){link=true;link_id=e.id;assert(e.kind=="symlink"&&!e.can_enumerate);}}
  assert(file&&folder);if(link){bool rejected=false;try{(void)p.resolve(link_id);}catch(const std::exception&){rejected=true;}assert(rejected);}
  auto nested=p.enumerate(folder_id,0,8);assert(nested.entries.size()==1&&nested.entries[0].name=="nested.txt");
  bool traversal=false;try{(void)p.enumerate("fs:/%2E%2E",0,8);}catch(const std::exception&){traversal=true;}assert(traversal);
  bool limit=false;try{(void)p.enumerate("fs:/",0,257);}catch(const std::exception&){limit=true;}assert(limit);
 }catch(...){fs::remove_all(base,ec);throw;}
 fs::remove_all(base,ec);std::cout<<"read-only namespace tests passed\n";return 0;
}
