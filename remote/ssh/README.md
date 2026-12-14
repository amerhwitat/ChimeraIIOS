# SSH daemon integration contract

The SSH daemon is a separately managed, optional remote-access service. It must not be started merely because ring-3 PID 1 has been reached.

## Startup conditions

Start only after the network stack, security policy, persistent-or-ephemeral host-key store, and authentication provider report healthy. Default state is disabled and the default listener is loopback-only. Remote listening requires explicit administrator enablement, strong host keys, public-key authentication, and rate limiting.

## Security requirements

- Disable root password login and empty passwords.
- Never store private host keys in plaintext outside the protected key store.
- Do not open firewall ports or configure UPnP automatically.
- Do not claim SSH readiness until a real authenticated connection succeeds.
- Keep service logs free of passwords and private-key material.

The adjacent manifest is declarative only. It does not prove that an SSH daemon is packaged, that the native Koronos network stack supports it, or that the authentication/key-storage APIs exist.
