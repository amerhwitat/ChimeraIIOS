# VoiceConnect wallet integration boundary

This OS repository vendors the same non-custodial transaction-review model used by VoiceConnect-P2P. It is a shared source/API foundation, not a production wallet, blockchain node, signing service, or exchange.

- Watch-only public-address exploration must be separated from signing capability.
- All wallet signing stays with a user-approved external wallet/hardware signer or a separately reviewed platform secure-storage bridge.
- No private keys, seed phrases, RPC credentials, hosted-wallet accounts, or third-party server credentials may be copied into this OS repository.
- Transaction previews must bind network/chain ID, asset contract or mint, sender, recipient, exact decimal amount, fee, total debit, nonce/UTXO, quote expiry, simulation and warnings.
- A user must approve the exact immutable transaction digest; edits invalidate approval.
- Wallet code is built as an independent C++17 module. It is not yet connected to the OS UI, wallet providers, production RPC, signing, broadcast or native Koronos runtime.

Source provenance: copied from VoiceConnect-P2P `src/wallet/transaction_review.*`, with matching tests from `tests/wallet_review_test.cpp`. Keep the VoiceConnect upstream source synchronized and preserve its test coverage.
