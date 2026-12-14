#include <cassert>
#include <string>
#include "discovery.h"
#include "room_policy.h"
#include "ice_checklist.h"
#include "crypto.h"
#include <vector>

int main() {
    vc::Settings secureDefaults;
    assert(!secureDefaults.allow_legacy_plaintext);
    auto restoredSettings = vc::Settings::fromJson(vc::Json::parse(secureDefaults.toJson().dump()));
    assert(!restoredSettings.allow_legacy_plaintext);
    secureDefaults.allow_legacy_plaintext = true;
    restoredSettings = vc::Settings::fromJson(vc::Json::parse(secureDefaults.toJson().dump()));
    assert(restoredSettings.allow_legacy_plaintext);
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

    vc::IceCandidate local;
    local.foundation = "local";
    local.address = "10.0.0.2";
    local.port = 43000;
    local.priority = 2130706431u;
    vc::IceCandidate remote = local;
    remote.foundation = "remote";
    remote.address = "10.0.0.3";
    remote.port = 43001;
    remote.priority = 2130706430u;
    vc::IceChecklist checklist(vc::IceRole::Controlling);
    assert(checklist.addCandidates({local}, {remote}));
    checklist.start(100);
    auto check = checklist.takeNextCheck(110);
    assert(check.has_value());
    assert(checklist.onCheckSucceeded(check->id, 120));
    assert(!checklist.connected());
    assert(checklist.nominate(check->id, 130));
    assert(checklist.connected());
    assert(checklist.expireConsent(700, 500) == 1);
    assert(!checklist.connected());

    vc::crypto::IdentityKeyPair alice;
    vc::crypto::IdentityKeyPair bob;
    std::string cryptoError;
    assert(vc::crypto::generateIdentity(alice, &cryptoError));
    assert(vc::crypto::generateIdentity(bob, &cryptoError));
    vc::crypto::EphemeralKeyPair aliceEphemeral, bobEphemeral;
    vc::crypto::HandshakeMessage aliceHello, bobHello;
    assert(vc::crypto::createHandshake(alice, bob.public_key, aliceEphemeral, aliceHello, &cryptoError));
    assert(vc::crypto::createHandshake(bob, alice.public_key, bobEphemeral, bobHello, &cryptoError));
    vc::crypto::SessionKeys aliceKeys, bobKeys;
    assert(vc::crypto::deriveSessionKeys(alice.public_key, aliceEphemeral, aliceHello, bobHello, true, aliceKeys, &cryptoError));
    assert(vc::crypto::deriveSessionKeys(bob.public_key, bobEphemeral, bobHello, aliceHello, false, bobKeys, &cryptoError));
    assert(aliceKeys.tx == bobKeys.rx && aliceKeys.rx == bobKeys.tx);
    const std::string secretMessage = "authenticated encrypted message";
    std::vector<uint8_t> plain(secretMessage.begin(), secretMessage.end());
    std::vector<uint8_t> aad{'r','o','o','m','1'};
    auto encrypted = vc::crypto::encrypt(aliceKeys.tx, plain, aad, &cryptoError);
    std::vector<uint8_t> opened;
    assert(!encrypted.empty());
    assert(vc::crypto::decrypt(bobKeys.rx, encrypted, aad, opened, &cryptoError));
    assert(std::string(opened.begin(), opened.end()) == secretMessage);
    encrypted.back() ^= 1;
    assert(!vc::crypto::decrypt(bobKeys.rx, encrypted, aad, opened, &cryptoError));
    return 0;
}
