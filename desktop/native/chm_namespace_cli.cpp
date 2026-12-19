#include "chm_namespace.hpp"
#include <iostream>
#include <string>
namespace { std::string json(const std::string&v){std::string o="\"";for(unsigned char c:v){switch(c){case'\\':o+="\\\\";break;case'\"':o+="\\\"";break;case'\n':o+="\\n";break;case'\r':o+="\\r";break;case'\t':o+="\\t";break;default:if(c<0x20)o+="?";else o.push_back(static_cast<char>(c));}}return o+"\"";} }
int main(int argc,char**argv){
 std::string root,parent="fs:/";std::size_t offset=0,limit=64;
 for(int i=1;i<argc;++i){std::string a(argv[i]);if(a=="--root"&&i+1<argc)root=argv[++i];else if(a=="--parent"&&i+1<argc)parent=argv[++i];else if(a=="--offset"&&i+1<argc)offset=std::stoull(argv[++i]);else if(a=="--limit"&&i+1<argc)limit=std::stoull(argv[++i]);else{std::cerr<<"usage: chm-namespace --root DIR [--parent fs:/ID] [--offset N] [--limit 1..256]\n";return 2;}}
 if(root.empty()){std::cerr<<"--root is required\n";return 2;}
 try{chm::namespace_fs::ReadOnlyFilesystemNamespace p(root);auto page=p.enumerate(parent,offset,limit);
 std::cout<<"{\"provider\":\"filesystem\",\"read_only\":true,\"parent\":"<<json(parent)<<",\"offset\":"<<offset<<",\"next_offset\":"<<page.next_offset<<",\"has_more\":"<<(page.has_more?"true":"false")<<",\"items\":[";
 for(std::size_t i=0;i<page.entries.size();++i){const auto&e=page.entries[i];if(i)std::cout<<',';std::cout<<"{\"id\":"<<json(e.id)<<",\"name\":"<<json(e.name)<<",\"kind\":"<<json(e.kind)<<",\"size\":"<<e.size<<",\"can_enumerate\":"<<(e.can_enumerate?"true":"false")<<",\"read_only\":true}";}
 std::cout<<"]}\n";
 }catch(const std::exception&e){std::cerr<<"namespace error: "<<e.what()<<'\n';return 1;}return 0;
}
