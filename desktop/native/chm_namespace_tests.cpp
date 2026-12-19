#include "chm_namespace.hpp"
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
namespace fs=std::filesystem;
static void require(bool ok,const char* expression,int line){if(!ok){std::cerr<<"check failed at line "<<line<<": "<<expression<<'\n';std::exit(1);}}
#define CHECK(expression) require(static_cast<bool>(expression),#expression,__LINE__)
int main(){
 const fs::path base=fs::temp_directory_path()/"chm-namespace-selftest",root=base/"root",outside=base/"outside";std::error_code ec;fs::remove_all(base,ec);
 fs::create_directories(root/"folder");fs::create_directories(outside);{std::ofstream(root/"alpha.txt")<<"not read";}{std::ofstream(root/"folder"/"nested.txt")<<"nested";}{std::ofstream(outside/"secret.txt")<<"outside";}
 fs::create_directory_symlink(outside,root/"escape",ec);
 try{
  chm::namespace_fs::ReadOnlyFilesystemNamespace p(root);auto first=p.enumerate("fs:/",0,1);CHECK(first.entries.size()==1&&first.has_more&&first.next_offset==1);
  auto again=p.enumerate("fs:/",0,1);CHECK(first.entries.front().id==again.entries.front().id);auto all=p.enumerate("fs:/",0,32);CHECK(all.entries.size()>=2);
  bool file=false,folder=false,link=false;std::string folder_id,link_id;
  for(const auto&e:all.entries){CHECK(e.read_only);if(e.name=="alpha.txt"){file=true;CHECK(e.kind=="file"&&e.size>0);}if(e.name=="folder"){folder=true;folder_id=e.id;CHECK(e.can_enumerate);}if(e.name=="escape"){link=true;link_id=e.id;CHECK(e.kind=="symlink"&&!e.can_enumerate);}}
  CHECK(file&&folder);if(link){bool rejected=false;try{(void)p.resolve(link_id);}catch(const std::exception&){rejected=true;}CHECK(rejected);}
  auto nested=p.enumerate(folder_id,0,8);CHECK(nested.entries.size()==1&&nested.entries[0].name=="nested.txt");
  bool traversal=false;try{(void)p.enumerate("fs:/%2E%2E",0,8);}catch(const std::exception&){traversal=true;}CHECK(traversal);
  bool limit=false;try{(void)p.enumerate("fs:/",0,257);}catch(const std::exception&){limit=true;}CHECK(limit);
 }catch(...){fs::remove_all(base,ec);throw;}
 fs::remove_all(base,ec);std::cout<<"read-only namespace tests passed\n";return 0;
}
