#include "secure_channel.h"
#include <cassert>
#include <string>
int main(){
 vc::crypto::Key32 ab{},ba{};for(size_t i=0;i<32;++i){ab[i]=static_cast<uint8_t>(i+1);ba[i]=static_cast<uint8_t>(255-i);}
 vc::crypto::SecureChannel a(ab,ba,"peer-a|peer-b|session"),b(ba,ab,"peer-a|peer-b|session");assert(a.ready()&&b.ready());
 std::string msg="encrypted hello";std::vector<uint8_t> p(msg.begin(),msg.end()),out;std::string err;
 auto one=a.seal(p,&err);assert(!one.empty()&&b.open(one,out,&err));assert(std::string(out.begin(),out.end())==msg);assert(!b.open(one,out,&err));
 auto two=a.seal(p,&err);assert(b.open(two,out,&err));assert(!b.open(one,out,&err));
 auto bad=a.seal(p,&err);bad.back()^=1;assert(!b.open(bad,out,&err)&&out.empty());
 vc::crypto::SecureChannel other(ba,ab,"other-session");auto bound=a.seal(p,&err);assert(!other.open(bound,out,&err));return 0;
}
