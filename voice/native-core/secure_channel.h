// Authenticated application-data envelope with a per-session replay window.
// Callers must authenticate the peer handshake and bind peer/session identity in context.
// This primitive is not yet wired into the legacy OS communication packet paths.
#pragma once
#include <cstdint>
#include <mutex>
#include <string>
#include <vector>
#include "crypto.h"
namespace vc::crypto {
class SecureChannel {
public:
 SecureChannel(const Key32& tx_key, const Key32& rx_key, std::string context);
 ~SecureChannel();
 SecureChannel(const SecureChannel&) = delete;
 SecureChannel& operator=(const SecureChannel&) = delete;
 bool ready() const;
 std::vector<uint8_t> seal(const std::vector<uint8_t>& plaintext, std::string* error=nullptr);
 bool open(const std::vector<uint8_t>& envelope, std::vector<uint8_t>& plaintext, std::string* error=nullptr);
private:
 bool seenOrTooOld(uint64_t sequence) const;
 void markReceived(uint64_t sequence);
 Key32 tx_key_{}, rx_key_{};
 std::string context_;
 uint64_t next_tx_sequence_=1, highest_rx_sequence_=0, replay_bitmap_=0;
 bool ready_=false;
 mutable std::mutex mutex_;
};
}
