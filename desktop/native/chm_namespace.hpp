#pragma once
// Read-only, host-portable filesystem namespace. File contents are never opened.
// IDs are opaque, root-relative paths; symlinks are listed but never followed.
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <stdexcept>
#include <string>
#include <system_error>
#include <vector>
namespace chm::namespace_fs {
namespace fs = std::filesystem;
struct Entry { std::string id,name,kind; std::uintmax_t size=0; bool can_enumerate=false; bool read_only=true; };
struct Page { std::vector<Entry> entries; std::size_t next_offset=0; bool has_more=false; };
class ReadOnlyFilesystemNamespace {
 public:
  explicit ReadOnlyFilesystemNamespace(const fs::path& root) {
    std::error_code ec; root_=fs::canonical(root,ec);
    if(ec || !fs::is_directory(root_)) throw std::runtime_error("namespace root must be an existing directory");
  }
  const fs::path& root() const noexcept { return root_; }
  Page enumerate(const std::string& parent_id="fs:/",std::size_t offset=0,std::size_t limit=64) const {
    if(limit==0 || limit>256) throw std::invalid_argument("page limit must be between 1 and 256");
    const fs::path parent=checked_path(decode_id(parent_id)); std::error_code ec;
    if(!fs::is_directory(parent,ec)||ec) throw std::runtime_error("namespace item is not an accessible directory");
    std::vector<Entry> all;
    fs::directory_iterator it(parent,fs::directory_options::skip_permission_denied,ec),end;
    if(ec) throw std::runtime_error("directory enumeration failed");
    for(;it!=end;it.increment(ec)) {
      if(ec){ec.clear();continue;}
      const fs::directory_entry& item=*it; const fs::file_status status=item.symlink_status(ec);
      if(ec){ec.clear();continue;}
      const fs::path relative=item.path().lexically_relative(root_);
      if(relative.empty()||relative.is_absolute()) continue;
      Entry e; e.id=encode_id(relative.generic_string()); e.name=item.path().filename().string();
      if(fs::is_symlink(status)){e.kind="symlink";e.can_enumerate=false;}
      else if(fs::is_directory(status)){e.kind="directory";e.can_enumerate=true;}
      else if(fs::is_regular_file(status)){e.kind="file";e.size=item.file_size(ec);if(ec){e.size=0;ec.clear();}}
      else e.kind="other";
      all.push_back(std::move(e));
    }
    std::sort(all.begin(),all.end(),[](const Entry&a,const Entry&b){return a.name!=b.name?a.name<b.name:a.id<b.id;});
    Page page; if(offset>=all.size()){page.next_offset=all.size();return page;}
    const std::size_t finish=std::min(all.size(),offset+limit);
    page.entries.assign(all.begin()+static_cast<std::ptrdiff_t>(offset),all.begin()+static_cast<std::ptrdiff_t>(finish));
    page.next_offset=finish;page.has_more=finish<all.size();return page;
  }
  Entry resolve(const std::string& item_id) const {
    const fs::path path=checked_path(decode_id(item_id));std::error_code ec;const auto status=fs::symlink_status(path,ec);
    if(ec||fs::is_symlink(status)) throw std::runtime_error("symlink or inaccessible item cannot be resolved");
    Entry e;e.id=encode_id(path.lexically_relative(root_).generic_string());e.name=path==root_?root_.filename().string():path.filename().string();
    if(fs::is_directory(status)){e.kind="directory";e.can_enumerate=true;}
    else if(fs::is_regular_file(status)){e.kind="file";e.size=fs::file_size(path,ec);if(ec)e.size=0;}
    else { e.kind = "other"; }
    return e;
  }
 private:
  fs::path root_;
  static bool unreserved(unsigned char c){return(c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='-'||c=='_'||c=='.'||c=='~'||c=='/';}
  static std::string encode_id(const std::string& rel){static const char hex[]="0123456789ABCDEF";std::string out="fs:/";for(unsigned char c:rel){if(unreserved(c))out.push_back(static_cast<char>(c));else{out.push_back('%');out.push_back(hex[c>>4]);out.push_back(hex[c&15]);}}return out;}
  static int hex_value(char c){if(c>='0'&&c<='9')return c-'0';if(c>='a'&&c<='f')return c-'a'+10;if(c>='A'&&c<='F')return c-'A'+10;return -1;}
  static std::string decode_id(const std::string&id){
    if(id.rfind("fs:/",0)!=0)throw std::invalid_argument("namespace ID has an unsupported provider prefix");
    std::string decoded;const std::string encoded=id.substr(4);
    for(std::size_t i=0;i<encoded.size();++i){if(encoded[i]!='%'){decoded.push_back(encoded[i]);continue;}if(i+2>=encoded.size())throw std::invalid_argument("malformed namespace ID");int hi=hex_value(encoded[i+1]),lo=hex_value(encoded[i+2]);if(hi<0||lo<0)throw std::invalid_argument("malformed namespace ID");decoded.push_back(static_cast<char>((hi<<4)|lo));i+=2;}
    fs::path rel=fs::u8path(decoded);if(rel.is_absolute())throw std::invalid_argument("absolute namespace path rejected");for(const auto&part:rel)if(part==".."||part==".")throw std::invalid_argument("path traversal rejected");return decoded;
  }
  fs::path checked_path(const std::string& text)const{
    fs::path rel=fs::u8path(text);if(rel.is_absolute())throw std::invalid_argument("absolute namespace path rejected");fs::path current=root_;
    for(const auto&part:rel){if(part==".."||part==".")throw std::invalid_argument("path traversal rejected");current/=part;std::error_code ec;auto st=fs::symlink_status(current,ec);if(ec||fs::is_symlink(st))throw std::runtime_error("symlink or inaccessible path component rejected");}
    std::error_code ec;fs::path canonical=fs::canonical(current,ec);if(ec)throw std::runtime_error("namespace item does not exist");fs::path within=canonical.lexically_relative(root_);
    if(canonical!=root_&&(within.empty()||*within.begin()=="..")) {
      throw std::runtime_error("namespace path escaped configured root");
    }
    return canonical;
  }
};
} // namespace chm::namespace_fs
