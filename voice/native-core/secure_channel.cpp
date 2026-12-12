#include "secure_channel.h"
#include <algorithm>
#include <limits>
#include <utility>
#include "monocypher.h"
namespace vc::crypto {
namespace {
constexpr uint8_t magic[4]={'V','C','S','E'};
constexpr uint8_t version=1;
constexpr size_t header_size=13;
void fail(std::string* e,const char* m){if(e)*e=m;}
void put64(uint8_t*p,uint64_t v){for(unsigned i=0;i<8;++i)p[i]=static_cast<uint8_t>(v>>(i*8));}
uint64_t get64(const uint8_t*p){uint64_t v=0;for(unsigned i=0;i<8;++i)v|=static_cast<uint64_t>(p[i])<<(i*8);return v;}
}
SecureChannel::SecureChannel(const Key32&tx,const Key32&rx,std::string context):tx_key_(tx),rx_key_(rx),context_(std::move(context)),ready_(!context_.empty()&&context_.size()<=1024){if(!ready_){crypto_wipe(tx_key_.data(),32);crypto_wipe(rx_key_.data(),32);}}
SecureChannel::~SecureChannel(){std::lock_guard<std::mutex>l(mutex_);crypto_wipe(tx_key_.data(),32);crypto_wipe(rx_key_.data(),32);context_.clear();ready_=false;}
bool SecureChannel::ready()const{std::lock_guard<std::mutex>l(mutex_);return ready_;}
std::vector<uint8_t> SecureChannel::seal(const std::vector<uint8_t>&plain,std::string*error){
 std::lock_guard<std::mutex>l(mutex_);
 if(!ready_||next_tx_sequence_==0||next_tx_sequence_==std::numeric_limits<uint64_t>::max()){fail(error,"secure channel unavailable or sequence exhausted");return{};}
 std::vector<uint8_t> h(header_size);std::copy(magic,magic+4,h.begin());h[4]=version;put64(h.data()+5,next_tx_sequence_);
 auto aad=h;aad.insert(aad.end(),context_.begin(),context_.end());auto cipher=encrypt(tx_key_,plain,aad,error);
 if(cipher.empty()&&!plain.empty())return{};
 std::vector<uint8_t> out;out.reserve(h.size()+cipher.size());out.insert(out.end(),h.begin(),h.end());out.insert(out.end(),cipher.begin(),cipher.end());++next_tx_sequence_;if(error)error->clear();return out;
}
bool SecureChannel::seenOrTooOld(uint64_t s)const{if(!s)return true;if(!highest_rx_sequence_||s>highest_rx_sequence_)return false;uint64_t d=highest_rx_sequence_-s;return d>=64||((replay_bitmap_>>d)&1u);}
void SecureChannel::markReceived(uint64_t s){if(!highest_rx_sequence_){highest_rx_sequence_=s;replay_bitmap_=1;}else if(s>highest_rx_sequence_){uint64_t d=s-highest_rx_sequence_;replay_bitmap_=d>=64?1:((replay_bitmap_<<d)|1u);highest_rx_sequence_=s;}else replay_bitmap_|=uint64_t{1}<<(highest_rx_sequence_-s);}
bool SecureChannel::open(const std::vector<uint8_t>&env,std::vector<uint8_t>&plain,std::string*error){
 plain.clear();std::lock_guard<std::mutex>l(mutex_);
 if(!ready_||env.size()<header_size+40||!std::equal(magic,magic+4,env.begin())||env[4]!=version){fail(error,"invalid secure envelope or unavailable channel");return false;}
 uint64_t s=get64(env.data()+5);if(seenOrTooOld(s)){fail(error,"replayed or stale secure envelope");return false;}
 std::vector<uint8_t> aad(env.begin(),env.begin()+header_size);aad.insert(aad.end(),context_.begin(),context_.end());
 std::vector<uint8_t> packet(env.begin()+header_size,env.end());if(!decrypt(rx_key_,packet,aad,plain,error))return false;markReceived(s);if(error)error->clear();return true;
}
}
