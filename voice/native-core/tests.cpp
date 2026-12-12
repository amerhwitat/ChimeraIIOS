#include <cassert>
#include <string>
#include "discovery.h"
#include "room_policy.h"

int main() {
    vc::DiscoveryCache cache;
    vc::DiscoveredPeer peer;
    peer.peer_id = "peer-a";
    peer.display_name = "مرحبا 🌐";
    peer.public_key_fingerprint = std::string(64, 'a');
    peer.last_seen_at = 100;
    peer.expires_at = 200;
    assert(cache.observePeer(peer));
    assert(cache.peers.front().trust == vc::DiscoveryTrust::Pending);
    assert(cache.approvePeer("peer-a", std::string(64, 'a')));
    assert(cache.peers.front().trust == vc::DiscoveryTrust::Approved);
    assert(cache.revokePeer("peer-a"));
    auto restored = vc::DiscoveryCache::fromJson(vc::Json::parse(cache.toJson().dump()));
    peer.last_seen_at = 150;
    peer.expires_at = 250;
    assert(restored.observePeer(peer));
    assert(restored.peers.front().trust == vc::DiscoveryTrust::Blocked);
    assert(!restored.approvePeer("peer-a", std::string(64, 'a')));

    vc::RoomPolicy room;
    assert(room.create("team", "owner", 12));
    assert(room.requestJoin("alice", 100));
    assert(room.approve("owner", "alice", 101));
    assert(room.promoteModerator("owner", "alice"));
    assert(room.invite("alice", "bob"));
    assert(room.approve("alice", "bob", 102));
    assert(room.mute("alice", "bob", 200));
    assert(!room.canPost("bob", 150));
    assert(room.canPost("bob", 200));
    assert(room.ban("owner", "bob"));
    assert(!room.requestJoin("bob", 201));
    auto restoredRoom = vc::RoomPolicy::fromJson(vc::Json::parse(room.toJson().dump()));
    assert(restoredRoom.find("alice") != nullptr);
    assert(restoredRoom.find("bob") != nullptr);
    return 0;
}
